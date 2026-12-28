"""CLI entrypoints for Sprint 1 ('The Patient'): generate, load, lineage, and inject."""
from __future__ import annotations

import argparse
from pathlib import Path

from chaos.injector import inject_fault, load_scenarios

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

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
