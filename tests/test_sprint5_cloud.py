"""Sprint 5 verification: BigQueryAdapter dry_run math, Dockerfile, and Terraform IAM checks."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pipemedic.adapters.bigquery_adapter import BigQueryAdapter

REPO_ROOT = Path(__file__).resolve().parents[1]


@dataclass
class _FakeField:
    name: str
    field_type: str


@dataclass
class _FakeTable:
    num_rows: int
    schema: list[_FakeField]


@dataclass
class _FakeJob:
    total_bytes_processed: int


class _FakeBQClient:
    def get_table(self, full_name: str) -> _FakeTable:
        _ = full_name
        return _FakeTable(
            num_rows=120,
            schema=[
                _FakeField(name="account_id", field_type="STRING"),
                _FakeField(name="email", field_type="STRING"),
            ],
        )

    def query(self, sql: str, job_config: Any = None, location: str = "EU") -> _FakeJob:
        _ = (sql, job_config, location)
        # 500 MB simulated dry-run scan
        return _FakeJob(total_bytes_processed=500_000_000)


class _TestBigQueryAdapter(BigQueryAdapter):
    def _get_query_job_config(self, *, dry_run: bool) -> Any:
        return {"dry_run": dry_run, "use_query_cache": False}


def test_bigquery_adapter_stats_flags_restricted_pii() -> None:
    adapter = _TestBigQueryAdapter(
        project_id="demo-proj",
        project_dir=REPO_ROOT / "data_platform",
        contracts_dir=REPO_ROOT / "contracts",
        client=_FakeBQClient(),
    )
    stats = adapter.get_table_stats("pipemedic_raw", "crm_accounts")
    assert stats.row_count == 120
    by_name = {c.name: c for c in stats.columns}
    assert by_name["email"].is_restricted is True
    assert by_name["account_id"].is_restricted is False


def test_bigquery_adapter_dry_run_cost_calculation() -> None:
    adapter = _TestBigQueryAdapter(
        project_id="demo-proj",
        project_dir=REPO_ROOT / "data_platform",
        contracts_dir=REPO_ROOT / "contracts",
        eur_per_tb=5.80,
        client=_FakeBQClient(),
    )
    est = adapter.estimate_query_cost("SELECT 1")
    assert est.engine == "bigquery"
    assert est.is_estimated_proxy is False
    assert est.estimated_bytes == 500_000_000
    assert abs(est.estimated_eur - 0.0029) < 1e-6


def test_dockerfile_uses_non_root_user_and_port_env() -> None:
    text = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "USER pipemedic" in text
    assert "${PORT}" in text
    assert "python:3.12-slim" in text


def test_terraform_enforces_least_privilege_iam_separation() -> None:
    tf = (REPO_ROOT / "infra" / "terraform" / "main.tf").read_text(encoding="utf-8")
    assert "pipemedic-readonly" in tf
    assert "pipemedic-sandbox" in tf
    assert "pipemedic-runner" in tf
    assert "min_instance_count = 0" in tf
    # Sandbox SA may only edit staging, never mart or raw.
    assert 'google_bigquery_dataset_iam_member" "sandbox_staging_editor"' in tf
    assert "sandbox_mart_editor" not in tf
    assert "readonly_raw_editor" not in tf
    assert "roles/bigquery.admin" not in tf
