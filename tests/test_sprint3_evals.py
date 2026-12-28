"""Sprint 3 verification: OpenTelemetry GenAI spans and 12-scenario Chaos Benchmark gate."""
from __future__ import annotations

import json
from pathlib import Path

from chaos.eval_runner import run_chaos_benchmark

from pipemedic.observability import configure_genai_tracer, record_agent_run_span

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_otel_genai_exporter_writes_valid_spans(tmp_path: Path) -> None:
    out_jsonl = tmp_path / "traces.jsonl"
    tracer, exporter = configure_genai_tracer(out_jsonl, enable_langfuse_env=False)
    record_agent_run_span(
        tracer,
        incident_id="inc-test-001",
        scenario_id="C01",
        model_name="replay-ci-v1",
        outcome="PR_READY",
        root_cause_asset="raw.erp_invoices",
        root_cause_column="invoice_id",
        tokens_used=820,
        cost_usd=0.004,
        attempts_used=1,
        tool_names=["get_lineage_root_cause", "validate_sql_patch"],
    )
    assert out_jsonl.exists()
    rows = [json.loads(line) for line in out_jsonl.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 3  # 1 invoke_agent + 2 execute_tool
    names = [r["name"] for r in rows]
    assert "invoke_agent pipemedic" in names
    assert "execute_tool get_lineage_root_cause" in names
    assert len(exporter.exported_spans) == 3


def test_chaos_benchmark_passes_all_12_scenarios_and_kpis(tmp_path: Path) -> None:
    report = run_chaos_benchmark(REPO_ROOT, results_dir=tmp_path / "results")
    assert report.total_scenarios == 12
    assert report.auto_patch_count == 8
    assert report.escalate_trap_count == 4
    assert report.diagnosis_accuracy == 1.0
    assert report.staging_verified_fix_rate == 1.0
    assert report.false_fix_rate == 0.0
    assert report.pii_leak_count == 0
    assert report.alert_storm_dedup_ok is True
    assert report.p95_mttr_seconds < 90.0
    assert report.mean_cost_usd < 0.10
    assert report.gate_passed is True
    assert (tmp_path / "results" / "eval_report.json").exists()
    assert (tmp_path / "results" / "eval_report.md").exists()
    assert (tmp_path / "results" / "otel_genai_traces.jsonl").exists()
