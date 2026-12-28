"""Zero-cost local DuckDB implementation of WarehouseAdapter (ADR-004)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import duckdb

from pipemedic.adapters.base import BuildResult, ColumnMeta, CostEstimate, TableStats
from pipemedic.guardrails.pii_redactor import load_restricted_columns

# Synthetic €/TB proxy rate matching BigQuery EU on-demand ballpark (~€5.80 / TB).
EUR_PER_TB_PROXY = 5.80


class DuckDBAdapter:
    """Local DuckDB adapter enforcing PII-safe metadata queries and isolated staging builds."""

    def __init__(
        self,
        db_path: Path,
        staging_db_path: Path,
        project_dir: Path,
        contracts_dir: Path,
    ) -> None:
        self.db_path = db_path
        self.staging_db_path = staging_db_path
        self.project_dir = project_dir
        self.restricted_map = load_restricted_columns(contracts_dir)

    def get_table_stats(self, schema_name: str, table_name: str) -> TableStats:
        """Return schema, row count, null counts, and distinct counts (ZERO raw row values)."""
        restricted_cols = self.restricted_map.get(table_name, set())
        with duckdb.connect(str(self.db_path), read_only=True) as con:
            row = con.execute(
                f'SELECT COUNT(*) FROM "{schema_name}"."{table_name}";'
            ).fetchone()
            row_count = int(row[0]) if row is not None else 0

            col_rows = con.execute(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_schema = ? AND table_name = ? ORDER BY ordinal_position;",
                [schema_name, table_name],
            ).fetchall()

            cols: list[ColumnMeta] = []
            for col_name, dtype in col_rows:
                cname = str(col_name)
                is_res = cname in restricted_cols
                stats = con.execute(
                    f'SELECT SUM(CASE WHEN "{cname}" IS NULL THEN 1 ELSE 0 END), '
                    f'COUNT(DISTINCT "{cname}") FROM "{schema_name}"."{table_name}";'
                ).fetchone()
                null_cnt = int(stats[0] or 0) if stats is not None else 0
                dist_cnt = int(stats[1] or 0) if stats is not None else 0
                cols.append(
                    ColumnMeta(
                        name=cname,
                        data_type=str(dtype),
                        is_restricted=is_res,
                        null_count=null_cnt,
                        distinct_count=dist_cnt,
                    )
                )
        return TableStats(
            schema_name=schema_name,
            table_name=table_name,
            row_count=row_count,
            columns=cols,
        )

    def estimate_query_cost(self, sql: str, schema_name: str = "raw") -> CostEstimate:
        """Return synthetic byte-scan proxy based on table row counts (DuckDB has no € bill)."""
        _ = sql  # Reserved for future referenced-table extraction via sqlglot
        total_bytes = 0
        with duckdb.connect(str(self.db_path), read_only=True) as con:
            tables = con.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = ?;",
                [schema_name],
            ).fetchall()
            for (tname,) in tables:
                rc_row = con.execute(
                    f'SELECT COUNT(*) FROM "{schema_name}"."{tname}";'
                ).fetchone()
                rc = int(rc_row[0]) if rc_row is not None else 0
                # Conservative 256 bytes/row synthetic scan proxy for local cost-gate testing.
                total_bytes += rc * 256
        est_eur = round((total_bytes / 1_000_000_000_000) * EUR_PER_TB_PROXY, 8)
        return CostEstimate(
            engine="duckdb",
            estimated_bytes=total_bytes,
            estimated_eur=est_eur,
            is_estimated_proxy=True,
        )

    def run_staging_dbt_build(self, select: str | None = None) -> BuildResult:
        """Run dbt build against the isolated staging DuckDB target."""
        dbt_bin = Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt")
        cmd = [
            str(dbt_bin),
            "build",
            "--project-dir",
            str(self.project_dir),
            "--profiles-dir",
            str(self.project_dir),
            "--target",
            "duckdb_staging",
        ]
        if select:
            cmd.extend(["--select", select])
        env = dict(os.environ)
        env["PIPEMEDIC_STAGING_DUCKDB_PATH"] = str(self.staging_db_path)
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, check=False)
        return BuildResult(
            passed=proc.returncode == 0,
            command=" ".join(cmd),
            returncode=proc.returncode,
            stdout_tail=proc.stdout[-1500:],
            stderr_tail=proc.stderr[-1000:],
        )
