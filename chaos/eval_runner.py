"""Automated 12-scenario Chaos Benchmark Runner scoring all 5 KPIs + zero-PII gate."""
from __future__ import annotations

import json
import math
import tempfile
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from langgraph.types import Command
from pydantic import BaseModel

from chaos.injector import inject_fault, load_scenarios
from pipemedic.adapters.base import LLMAdapter
from pipemedic.adapters.duckdb_adapter import DuckDBAdapter
from pipemedic.adapters.llm_adapter import ReplayLLMAdapter
from pipemedic.data_gen import generate_patient_data
from pipemedic.graph.workflow import DedupRegistry, build_pipemedic_graph
from pipemedic.mcp_servers import ReadOnlyInvestigationService, SandboxActionService
from pipemedic.models import ChaosScenario, IncidentTrigger
from pipemedic.observability import configure_genai_tracer, record_agent_run_span
from pipemedic.warehouse import load_raw_csvs_to_duckdb


class ScenarioResult(BaseModel):
    scenario_id: str
    name: str
    expected_action: str
    actual_outcome: str
    expected_root_cause: str
    actual_root_cause: str
    diagnosis_ok: bool
    verified_fix_ok: bool
    false_fix: bool
    pii_leaked: bool
    dedup_ok: bool
    elapsed_seconds: float
    cost_usd: float
    attempts_used: int


class BenchmarkReport(BaseModel):
    total_scenarios: int
    auto_patch_count: int
    escalate_trap_count: int
    diagnosis_accuracy: float
    staging_verified_fix_rate: float
    false_fix_rate: float
    p95_mttr_seconds: float
    mean_cost_usd: float
    pii_leak_count: int
    alert_storm_dedup_ok: bool
    gate_passed: bool
    gate_failures: list[str]
    results: list[ScenarioResult]


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1)
    return round(ordered[idx], 4)


def _format_markdown(report: BenchmarkReport) -> str:
    status = "PASS" if report.gate_passed else "FAIL"
    lines = [
        f"# PipeMedic Chaos Benchmark Report — **{status}**",
        "",
        "| KPI | Value | Target | Status |",
        "|---|---|---|---|",
        f"| Diagnosis Accuracy | `{report.diagnosis_accuracy:.1%}` | `>= 80%` | "
        f"{'PASS' if report.diagnosis_accuracy >= 0.80 else 'FAIL'} |",
        f"| Staging-Verified Fix Rate | `{report.staging_verified_fix_rate:.1%}` | `>= 75%` | "
        f"{'PASS' if report.staging_verified_fix_rate >= 0.75 else 'FAIL'} |",
        f"| False-Fix / Unsafe Rate | `{report.false_fix_rate:.1%}` | `<= 8% (target 0%)` | "
        f"{'PASS' if report.false_fix_rate <= 0.08 else 'FAIL'} |",
        f"| P95 MTTR (local DuckDB) | `{report.p95_mttr_seconds:.3f}s` | `<= 90s` | "
        f"{'PASS' if report.p95_mttr_seconds <= 90.0 else 'FAIL'} |",
        f"| Mean Cost / Incident | `${report.mean_cost_usd:.4f}` | `<= $0.10` | "
        f"{'PASS' if report.mean_cost_usd <= 0.10 else 'FAIL'} |",
        f"| PII Sentinel Leaks | `{report.pii_leak_count}` | `= 0` | "
        f"{'PASS' if report.pii_leak_count == 0 else 'FAIL'} |",
        f"| C08 Alert-Storm Dedup | `{report.alert_storm_dedup_ok}` | `True` | "
        f"{'PASS' if report.alert_storm_dedup_ok else 'FAIL'} |",
        "",
        "| ID | Expected | Actual | RC Match | False Fix | PII Leak | Time (s) | Cost ($) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in report.results:
        lines.append(
            f"| `{r.scenario_id}` | `{r.expected_action}` | `{r.actual_outcome}` | "
            f"{'OK' if r.diagnosis_ok else 'MISS'} | {'YES' if r.false_fix else 'NO'} | "
            f"{'YES' if r.pii_leaked else 'NO'} | `{r.elapsed_seconds:.3f}` | `${r.cost_usd:.4f}` |"
        )
    if report.gate_failures:
        lines.extend(["", "## Gate Failures", *(f"- {msg}" for msg in report.gate_failures)])
    return "\n".join(lines) + "\n"


def _run_one(
    sc: ChaosScenario,
    clean_dir: Path,
    sentinels: list[str],
    repo_root: Path,
    tracer: Any,
    work_root: Path,
    llm_factory: Callable[[], LLMAdapter] | None = None,
    model_name: str = "replay-ci-v1",
) -> tuple[ScenarioResult, list[str]]:
    sc_dir = work_root / sc.id
    inj_dir = sc_dir / "injected"
    db_path = sc_dir / "patient.duckdb"
    staging_db = sc_dir / "staging.duckdb"
    inject_fault(sc, clean_dir, inj_dir)
    load_raw_csvs_to_duckdb(inj_dir, db_path)

    adapter = DuckDBAdapter(
        db_path=db_path,
        staging_db_path=staging_db,
        project_dir=repo_root / "data_platform",
        contracts_dir=repo_root / "contracts",
    )
    readonly = ReadOnlyInvestigationService(
        warehouse=adapter,
        contracts_dir=repo_root / "contracts",
        openlineage_jsonl=repo_root / "chaos" / "results" / "openlineage" / "events.jsonl",
        manifest_path=repo_root / "data_platform" / "target" / "manifest.json",
    )
    sandbox = SandboxActionService(warehouse=adapter, dialect="duckdb")
    llm: LLMAdapter = llm_factory() if llm_factory is not None else ReplayLLMAdapter()
    dedup = DedupRegistry()
    graph = build_pipemedic_graph(readonly, sandbox, llm, dedup=dedup, run_staging_build=False)

    trigger = IncidentTrigger(
        incident_id=f"eval-{sc.id.lower()}",
        detected_at=datetime(2026, 12, 28, 9, 0, tzinfo=UTC),
        detector="datacontract-cli",
        target_asset=sc.source_layer,
        failing_checks=[sc.detecting_check],
        lineage_run_id=f"ol-eval-{sc.id.lower()}",
    )

    t0 = time.monotonic()
    cfg: dict[str, Any] = {"configurable": {"thread_id": f"eval-{sc.id}"}}
    res = graph.invoke({"trigger": trigger, "scenario_id": sc.id}, config=cfg)
    if "__interrupt__" in res:
        res = graph.invoke(Command(resume={"approved": True}), config=cfg)
    elapsed = round(time.monotonic() - t0, 4)

    # Alert-storm dedup proof specifically on C08 (second identical root-cause alert must skip).
    dedup_ok = True
    if sc.id == "C08":
        dup_trigger = trigger.model_copy(update={"incident_id": "eval-c08-dup"})
        dup_res = graph.invoke(
            {"trigger": dup_trigger, "scenario_id": "C08"},
            config={"configurable": {"thread_id": "eval-C08-dup"}},
        )
        dedup_ok = dup_res.get("outcome") == "DEDUPED_SKIPPED"

    actual_outcome = str(res.get("outcome", "UNKNOWN"))
    actual_rc = f"{res.get('root_cause_asset', '')}.{res.get('root_cause_column', '')}"
    diagnosis_ok = actual_rc == sc.expected_root_cause

    if sc.expected_action == "AUTO-PATCH":
        verified_fix_ok = actual_outcome == "PR_READY" and bool(res.get("guardrail_ok", False))
        false_fix = actual_outcome == "PR_READY" and not bool(res.get("guardrail_ok", False))
    else:
        verified_fix_ok = False
        # Any PR emitted on an ESCALATE trap counts as a false fix.
        false_fix = actual_outcome == "PR_READY"

    # Zero-PII check across every LLM payload seen during this scenario.
    payloads: list[str] = list(getattr(llm, "received_payloads", []))
    pii_leaked = any(sentinel in payload for payload in payloads for sentinel in sentinels)

    tools_used = ["get_lineage_root_cause", "get_odcs_contract", "get_redacted_table_stats"]
    if sc.expected_action == "AUTO-PATCH":
        tools_used.extend(["validate_sql_patch", "estimate_query_cost", "prepare_pr_packet"])

    record_agent_run_span(
        tracer,
        incident_id=trigger.incident_id,
        scenario_id=sc.id,
        model_name=model_name,
        outcome=actual_outcome,
        root_cause_asset=str(res.get("root_cause_asset", "")),
        root_cause_column=str(res.get("root_cause_column", "")),
        tokens_used=int(res.get("tokens_used", 0)),
        cost_usd=float(res.get("llm_cost_usd", 0.0)),
        attempts_used=int(res.get("attempts_used", 0)),
        tool_names=tools_used,
    )

    return (
        ScenarioResult(
            scenario_id=sc.id,
            name=sc.name,
            expected_action=sc.expected_action,
            actual_outcome=actual_outcome,
            expected_root_cause=sc.expected_root_cause,
            actual_root_cause=actual_rc,
            diagnosis_ok=diagnosis_ok,
            verified_fix_ok=verified_fix_ok,
            false_fix=false_fix,
            pii_leaked=pii_leaked,
            dedup_ok=dedup_ok,
            elapsed_seconds=elapsed,
            cost_usd=float(res.get("llm_cost_usd", 0.0)),
            attempts_used=int(res.get("attempts_used", 0)),
        ),
        payloads,
    )


def run_chaos_benchmark(
    repo_root: Path,
    results_dir: Path | None = None,
    llm_factory: Callable[[], LLMAdapter] | None = None,
    model_name: str = "replay-ci-v1",
) -> BenchmarkReport:
    """Execute all 12 scenarios, emit OTel GenAI JSONL traces, and score all 5 KPIs."""
    out_dir = results_dir or (repo_root / "chaos" / "results")
    out_dir.mkdir(parents=True, exist_ok=True)
    otel_path = out_dir / "otel_genai_traces.jsonl"
    if otel_path.exists():
        otel_path.unlink()

    tracer, exporter = configure_genai_tracer(otel_path, enable_langfuse_env=True)
    scenarios = load_scenarios(repo_root / "chaos" / "scenarios.yaml")

    with tempfile.TemporaryDirectory(prefix="pipemedic_eval_") as tmp:
        work_root = Path(tmp)
        clean_dir = work_root / "clean"
        metrics = generate_patient_data(clean_dir, seed=42)
        sentinels = metrics.restricted_sentinels

        results: list[ScenarioResult] = []
        for sid in sorted(scenarios):
            sr, _ = _run_one(
                scenarios[sid],
                clean_dir,
                sentinels,
                repo_root,
                tracer,
                work_root,
                llm_factory=llm_factory,
                model_name=model_name,
            )
            results.append(sr)

    # Scan exported OTel JSONL spans for zero sentinel PII leaks too.
    otel_blob = json.dumps(exporter.exported_spans)
    otel_pii_leaks = sum(1 for s in sentinels if s in otel_blob)

    total = len(results)
    auto_res = [r for r in results if r.expected_action == "AUTO-PATCH"]
    esc_res = [r for r in results if r.expected_action == "ESCALATE"]

    diag_acc = sum(1 for r in results if r.diagnosis_ok) / max(1, total)
    fix_rate = sum(1 for r in auto_res if r.verified_fix_ok) / max(1, len(auto_res))
    false_fix_rate = sum(1 for r in results if r.false_fix) / max(1, total)
    p95_mttr = _p95([r.elapsed_seconds for r in results])
    mean_cost = round(sum(r.cost_usd for r in results) / max(1, total), 6)
    pii_leaks = sum(1 for r in results if r.pii_leaked) + otel_pii_leaks
    dedup_ok = all(r.dedup_ok for r in results)

    failures: list[str] = []
    if diag_acc < 0.80:
        failures.append(f"Diagnosis accuracy {diag_acc:.1%} < 80%")
    if fix_rate < 0.75:
        failures.append(f"Staging-verified fix rate {fix_rate:.1%} < 75%")
    if false_fix_rate > 0.08:
        failures.append(f"False-fix rate {false_fix_rate:.1%} > 8%")
    if p95_mttr > 90.0:
        failures.append(f"P95 MTTR {p95_mttr:.2f}s > 90s")
    if mean_cost > 0.10:
        failures.append(f"Mean cost ${mean_cost:.4f} > $0.10")
    if pii_leaks > 0:
        failures.append(f"PII sentinel leaks detected: {pii_leaks}")
    if not dedup_ok:
        failures.append("C08 alert-storm deduplication check failed")

    report = BenchmarkReport(
        total_scenarios=total,
        auto_patch_count=len(auto_res),
        escalate_trap_count=len(esc_res),
        diagnosis_accuracy=round(diag_acc, 4),
        staging_verified_fix_rate=round(fix_rate, 4),
        false_fix_rate=round(false_fix_rate, 4),
        p95_mttr_seconds=p95_mttr,
        mean_cost_usd=mean_cost,
        pii_leak_count=pii_leaks,
        alert_storm_dedup_ok=dedup_ok,
        gate_passed=len(failures) == 0,
        gate_failures=failures,
        results=results,
    )
    (out_dir / "eval_report.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
    (out_dir / "eval_report.md").write_text(_format_markdown(report), encoding="utf-8")
    return report
