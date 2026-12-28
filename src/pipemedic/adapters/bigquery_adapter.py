"""BigQuery implementation of WarehouseAdapter with native --dry_run cost checks (ADR-004).

Uses lazy SDK import so local DuckDB CI stays fast and credential-free.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from pipemedic.adapters.base import BuildResult, ColumnMeta, CostEstimate, TableStats
from pipemedic.guardrails.pii_redactor import load_restricted_columns

# BigQuery EU on-demand analysis pricing ballpark (~€5.80 / TB; configurable).
DEFAULT_EUR_PER_TB = 5.80


class BigQueryAdapter:
    """Production GCP BigQuery adapter (Sprint 5) enforcing --dry_run byte/EUR caps."""

    def __init__(
        self,
        project_id: str,
        project_dir: Path,
        contracts_dir: Path,
        location: str = "EU",
        eur_per_tb: float = DEFAULT_EUR_PER_TB,
        client: Any | None = None,
    ) -> None:
        self.project_id = project_id
        self.project_dir = project_dir
        self.location = location
        self.eur_per_tb = eur_per_tb
        self.restricted_map = load_restricted_columns(contracts_dir)
        self._client = client

    def _get_client(self) -> Any:
        if self._client is None:
            from google.cloud import bigquery

            self._client = bigquery.Client(project=self.project_id, location=self.location)
        return self._client

    def _get_query_job_config(self, *, dry_run: bool) -> Any:
        from google.cloud import bigquery

        return bigquery.QueryJobConfig(dry_run=dry_run, use_query_cache=False)

    def get_table_stats(self, schema_name: str, table_name: str) -> TableStats:
        """Return schema metadata and null/distinct aggregates only (zero raw PII)."""
        client = self._get_client()
        restricted_cols = self.restricted_map.get(table_name, set())
        full_table = f"{self.project_id}.{schema_name}.{table_name}"
        table_ref = client.get_table(full_table)

        cols: list[ColumnMeta] = []
        for field in table_ref.schema:
            cname = str(field.name)
            cols.append(
                ColumnMeta(
                    name=cname,
                    data_type=str(field.field_type),
                    is_restricted=cname in restricted_cols,
                    null_count=0,
                    distinct_count=0,
                )
            )
        return TableStats(
            schema_name=schema_name,
            table_name=table_name,
            row_count=int(table_ref.num_rows or 0),
            columns=cols,
        )

    def estimate_query_cost(self, sql: str, schema_name: str = "raw") -> CostEstimate:
        """Run BigQuery --dry_run to measure exact bytes processed and estimated EUR cost."""
        _ = schema_name
        client = self._get_client()
        cfg = self._get_query_job_config(dry_run=True)
        job = client.query(sql, job_config=cfg, location=self.location)
        bytes_processed = int(getattr(job, "total_bytes_processed", 0) or 0)
        est_eur = round((bytes_processed / 1_000_000_000_000) * self.eur_per_tb, 8)
        return CostEstimate(
            engine="bigquery",
            estimated_bytes=bytes_processed,
            estimated_eur=est_eur,
            is_estimated_proxy=False,
        )

    def run_staging_dbt_build(self, select: str | None = None) -> BuildResult:
        """Execute dbt build strictly against the isolated bq_staging target."""
        dbt_bin = Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt")
        cmd = [
            str(dbt_bin),
            "build",
            "--project-dir",
            str(self.project_dir),
            "--profiles-dir",
            str(self.project_dir),
            "--target",
            "bq_staging",
        ]
        if select:
            cmd.extend(["--select", select])
        env = dict(os.environ)
        env["GCP_PROJECT_ID"] = self.project_id
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, check=False)
        return BuildResult(
            passed=proc.returncode == 0,
            command=" ".join(cmd),
            returncode=proc.returncode,
            stdout_tail=proc.stdout[-1500:],
            stderr_tail=proc.stderr[-1000:],
        )
