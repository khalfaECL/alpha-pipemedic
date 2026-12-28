"""Sprint 1 verification tests: generator determinism, ODCS parity, and fault injection."""
from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path

import pytest
from chaos.injector import inject_fault, load_scenarios

from pipemedic.data_gen import SENTINEL_EMAILS, SENTINEL_IBANS, generate_patient_data
from pipemedic.lineage import _extract_input_columns
from pipemedic.warehouse import load_raw_csvs_to_duckdb

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_generator_is_deterministic_and_reconciled(tmp_path: Path) -> None:
    m1 = generate_patient_data(tmp_path / "run1", seed=42)
    m2 = generate_patient_data(tmp_path / "run2", seed=42)
    assert m1.model_dump() == m2.model_dump()
    assert Decimal(m1.total_order_eur) == Decimal(m1.total_invoice_eur)
    assert Decimal(m1.total_revenue_usd) > Decimal(m1.total_invoice_eur)
    assert all(s in m1.restricted_sentinels for s in [*SENTINEL_EMAILS, *SENTINEL_IBANS])


def test_all_12_scenarios_loaded_and_injectable(tmp_path: Path) -> None:
    clean_dir = tmp_path / "clean"
    generate_patient_data(clean_dir, seed=42)
    scenarios = load_scenarios(REPO_ROOT / "chaos" / "scenarios.yaml")
    assert len(scenarios) == 12
    escalates = [s for s in scenarios.values() if s.expected_action == "ESCALATE"]
    assert len(escalates) == 4

    for sid, sc in scenarios.items():
        out_dir = tmp_path / f"inj_{sid}"
        inject_fault(sc, clean_dir, out_dir)
        assert (out_dir / f"{sc.table}.csv").exists()


def test_c01_duplicate_replay_increases_invoice_count(tmp_path: Path) -> None:
    clean_dir = tmp_path / "clean"
    metrics = generate_patient_data(clean_dir, seed=42)
    sc = load_scenarios(REPO_ROOT / "chaos" / "scenarios.yaml")["C01"]
    out_dir = inject_fault(sc, clean_dir, tmp_path / "c01")
    with (out_dir / "erp_invoices.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) > metrics.row_counts["erp_invoices"]


def test_c09_fx_null_outage_leaves_blank_usd_rates(tmp_path: Path) -> None:
    clean_dir = tmp_path / "clean"
    generate_patient_data(clean_dir, seed=42)
    sc = load_scenarios(REPO_ROOT / "chaos" / "scenarios.yaml")["C09"]
    out_dir = inject_fault(sc, clean_dir, tmp_path / "c09")
    with (out_dir / "erp_fx_rates.csv").open(encoding="utf-8") as fh:
        nulls = [r for r in csv.DictReader(fh) if r["fx_rate"] == ""]
    assert len(nulls) == 1


def test_sqlglot_column_lineage_helper() -> None:
    sql = (
        "SELECT i.invoice_id, ROUND(i.inv_total_eur * f.fx_rate, 2) AS revenue_usd "
        "FROM a i JOIN b f ON i.d = f.d"
    )
    col_map = _extract_input_columns(sql, dialect="duckdb")
    assert "i.inv_total_eur" in col_map["revenue_usd"]
    assert "f.fx_rate" in col_map["revenue_usd"]


@pytest.mark.integration
def test_duckdb_loader_loads_all_6_tables(tmp_path: Path) -> None:
    clean_dir = tmp_path / "clean"
    metrics = generate_patient_data(clean_dir, seed=42)
    db_path = tmp_path / "test.duckdb"
    counts = load_raw_csvs_to_duckdb(clean_dir, db_path)
    assert counts == metrics.row_counts
