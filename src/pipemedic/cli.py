"""CLI entrypoints for Sprint 1 ('The Patient'): generate, load, lineage, and inject."""
from __future__ import annotations

import argparse
from pathlib import Path

from chaos.eval_runner import run_chaos_benchmark
from chaos.injector import inject_fault, load_scenarios

from pipemedic.adapters import (
    LLMProviderName,
    build_llm_adapter,
    default_model_for_provider,
)
from pipemedic.config import Settings
from pipemedic.data_gen import generate_patient_data
from pipemedic.lineage import emit_openlineage_from_dbt
from pipemedic.warehouse import load_raw_csvs_to_duckdb


def main(argv: list[str] | None = None) -> int:
    settings = Settings()
    parser = argparse.ArgumentParser(prog="pipemedic", description="PipeMedic Sprint 1 CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_gen = sub.add_parser("generate", help="Generate clean deterministic ERP/CRM/Orders CSVs")
    p_gen.add_argument("--seed", type=int, default=42)
    p_gen.add_argument("--out", type=Path, default=settings.resolved_data_dir())

    p_load = sub.add_parser("load", help="Load CSV directory into DuckDB raw schema")
    p_load.add_argument("--data-dir", type=Path, default=settings.resolved_data_dir())
    p_load.add_argument("--db", type=Path, default=settings.resolved_duckdb_path())
    p_load.add_argument("--auto-types", action="store_true")

    p_ol = sub.add_parser("lineage", help="Emit OpenLineage JSONL from dbt target artifacts")
    p_ol.add_argument(
        "--target-dir", type=Path, default=settings.repo_root / "data_platform" / "target"
    )
    p_ol.add_argument(
        "--out",
        type=Path,
        default=settings.resolved_openlineage_dir() / "events.jsonl",
    )

    p_inj = sub.add_parser("inject", help="Inject chaos scenario C01-C12 and load into DuckDB")
    p_inj.add_argument("scenario_id", help="Scenario ID (C01..C12)")
    p_inj.add_argument("--clean-dir", type=Path, default=settings.resolved_data_dir())
    p_inj.add_argument(
        "--out-dir",
        type=Path,
        default=settings.repo_root / "chaos" / "results" / "injected",
    )
    p_inj.add_argument("--db", type=Path, default=settings.resolved_duckdb_path())

    p_eval = sub.add_parser("eval", help="Run 12-scenario Chaos Benchmark and score all 5 KPIs")
    p_eval.add_argument(
        "--out-dir", type=Path, default=settings.repo_root / "chaos" / "results"
    )
    p_eval.add_argument("--fail-on-gate", action="store_true")
    p_eval.add_argument(
        "--llm-provider",
        choices=["replay", "anthropic", "openai", "ollama", "gemini"],
        default="replay",
    )
    p_eval.add_argument("--model", default=None)
    p_eval.add_argument("--base-url", default=None)

    p_ui = sub.add_parser("cockpit", help="Launch the local operator Cockpit UI")
    p_ui.add_argument("--host", default="127.0.0.1")
    p_ui.add_argument("--port", type=int, default=8765)

    args = parser.parse_args(argv)

    if args.cmd == "generate":
        metrics = generate_patient_data(args.out, seed=args.seed)
        print(f"Generated clean patient data -> {args.out}")
        print(metrics.model_dump_json(indent=2))
        return 0

    if args.cmd == "load":
        counts = load_raw_csvs_to_duckdb(args.data_dir, args.db, strict_types=not args.auto_types)
        print(f"Loaded into {args.db}: {counts}")
        return 0

    if args.cmd == "lineage":
        run_id, n = emit_openlineage_from_dbt(args.target_dir, args.out)
        print(f"Emitted {n} OpenLineage events (run_id={run_id}) -> {args.out}")
        return 0

    if args.cmd == "inject":
        scenarios = load_scenarios(settings.repo_root / "chaos" / "scenarios.yaml")
        if args.scenario_id not in scenarios:
            raise SystemExit(f"Unknown scenario_id: {args.scenario_id}")
        sc = scenarios[args.scenario_id]
        inject_fault(sc, args.clean_dir, args.out_dir)
        counts = load_raw_csvs_to_duckdb(args.out_dir, args.db, strict_types=True)
        print(f"Injected {sc.id} ({sc.name}) -> {args.db}: {counts}")
        return 0

    if args.cmd == "eval":
        provider: LLMProviderName = args.llm_provider
        model_label = args.model or default_model_for_provider(provider)
        report = run_chaos_benchmark(
            settings.repo_root,
            results_dir=args.out_dir,
            llm_factory=lambda: build_llm_adapter(
                provider=provider, model=args.model, base_url=args.base_url
            ),
            model_name=model_label,
        )
        print(
            f"Chaos Eval ({report.total_scenarios} scenarios, model={model_label}): "
            f"diag={report.diagnosis_accuracy:.1%} "
            f"fix={report.staging_verified_fix_rate:.1%} "
            f"false_fix={report.false_fix_rate:.1%} "
            f"p95={report.p95_mttr_seconds:.3f}s "
            f"cost=${report.mean_cost_usd:.4f} "
            f"pii_leaks={report.pii_leak_count} "
            f"dedup_ok={report.alert_storm_dedup_ok} "
            f"gate={'PASS' if report.gate_passed else 'FAIL'}"
        )
        print(f"Report written -> {args.out_dir / 'eval_report.md'}")
        if args.fail_on_gate and not report.gate_passed:
            return 1
        return 0

    if args.cmd == "cockpit":
        import uvicorn

        print(f"Launching PipeMedic Cockpit at http://{args.host}:{args.port}")
        uvicorn.run("ui.app:app", host=args.host, port=args.port, reload=False)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
