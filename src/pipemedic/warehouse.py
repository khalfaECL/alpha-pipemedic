"""Local DuckDB loader for generated raw CSV datasets (zero-cost CI engine)."""
from __future__ import annotations

from pathlib import Path

import duckdb

# Explicit DDL keeps clean column types while still allowing fault-injector overrides.
RAW_TABLES = [
    "erp_fx_rates",
    "erp_invoices",
    "crm_accounts",
    "crm_deals",
    "orders",
    "order_items",
]

STRICT_TYPED_DDL: dict[str, str] = {
    "erp_fx_rates": (
        "rate_date DATE, from_currency VARCHAR, to_currency VARCHAR, "
        "fx_rate DECIMAL(18, 6), source_system VARCHAR, ingested_at TIMESTAMPTZ"
    ),
    "erp_invoices": (
        "invoice_id VARCHAR, order_id VARCHAR, account_id VARCHAR, invoice_date DATE, "
        "currency VARCHAR, inv_total_eur DECIMAL(18, 2), status VARCHAR, ingested_at TIMESTAMPTZ"
    ),
    "crm_accounts": (
        "account_id VARCHAR, company_name VARCHAR, contact_name VARCHAR, email VARCHAR, "
        "iban VARCHAR, segment VARCHAR, country VARCHAR, account_notes VARCHAR, "
        "updated_at TIMESTAMPTZ"
    ),
    "crm_deals": (
        "deal_id VARCHAR, account_id VARCHAR, stage VARCHAR, deal_amount DECIMAL(18, 2), "
        "close_date DATE, updated_at TIMESTAMPTZ"
    ),
    "orders": (
        "order_id VARCHAR, account_id VARCHAR, order_ts TIMESTAMPTZ, currency VARCHAR, "
        "order_total_eur DECIMAL(18, 2), promo_code VARCHAR, status VARCHAR"
    ),
    "order_items": (
        "order_item_id VARCHAR, order_id VARCHAR, sku VARCHAR, qty INTEGER, "
        "unit_price_eur DECIMAL(18, 2), ingested_at TIMESTAMPTZ"
    ),
}


def load_raw_csvs_to_duckdb(
    data_dir: Path,
    db_path: Path,
    schema: str = "raw",
    strict_types: bool = True,
) -> dict[str, int]:
    """Load all 6 raw CSVs into DuckDB; optionally auto-detect types for drift faults."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    with duckdb.connect(str(db_path)) as con:
        con.execute("SET TimeZone = 'UTC';")
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema};")
        for tbl in RAW_TABLES:
            csv_path = (data_dir / f"{tbl}.csv").resolve().as_posix()
            con.execute(f"DROP TABLE IF EXISTS {schema}.{tbl};")
            if strict_types:
                try:
                    cols = STRICT_TYPED_DDL[tbl]
                    con.execute(f"CREATE TABLE {schema}.{tbl} ({cols});")
                    con.execute(
                        f"COPY {schema}.{tbl} FROM '{csv_path}' "
                        "(HEADER true, NULLSTR '', TIMESTAMPFORMAT '%Y-%m-%dT%H:%M:%S+00:00');"
                    )
                except duckdb.Error:
                    # Drift faults (C02, C04, C08) intentionally break strict DDL.
                    con.execute(f"DROP TABLE IF EXISTS {schema}.{tbl};")
                    con.execute(
                        f"CREATE TABLE {schema}.{tbl} AS "
                        f"SELECT * FROM read_csv_auto('{csv_path}', "
                        "header=true, all_varchar=false);"
                    )
            else:
                con.execute(
                    f"CREATE TABLE {schema}.{tbl} AS "
                    f"SELECT * FROM read_csv_auto('{csv_path}', header=true, all_varchar=false);"
                )
            row = con.execute(f"SELECT COUNT(*) FROM {schema}.{tbl};").fetchone()
            counts[tbl] = int(row[0]) if row is not None else 0
    return counts
