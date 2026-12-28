"""Hexagonal Ports & Adapters protocols for warehouse engines and LLM providers (ADR-004)."""
from __future__ import annotations

from typing import Literal, Protocol

from pydantic import BaseModel, Field


class ColumnMeta(BaseModel):
    name: str
    data_type: str
    is_restricted: bool = False
    null_count: int = 0
    distinct_count: int = 0


class TableStats(BaseModel):
    """PII-safe metadata & aggregates returned by WarehouseAdapter."""

    schema_name: str
    table_name: str
    row_count: int
    columns: list[ColumnMeta]


class CostEstimate(BaseModel):
    """Query scan cost estimate (synthetic proxy on DuckDB, --dry_run bytes/EUR on BigQuery)."""

    engine: Literal["duckdb", "bigquery"]
    estimated_bytes: int
    estimated_eur: float
    is_estimated_proxy: bool


class BuildResult(BaseModel):
    passed: bool
    command: str
    returncode: int
    stdout_tail: str
    stderr_tail: str


class LLMDecision(BaseModel):
    """Structured decision emitted by any LLMAdapter implementation."""

    action: Literal["AUTO-PATCH", "ESCALATE"]
    root_cause_asset: str
    root_cause_column: str
    reasoning: str
    target_path: str | None = None
    proposed_sql: str | None = None
    recommended_owner: str = "data-platform-oncall"
    tokens_used: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0.0, ge=0.0)


class WarehouseAdapter(Protocol):
    """Engine-agnostic port implemented by DuckDBAdapter (local) and BigQueryAdapter (cloud)."""

    def get_table_stats(self, schema_name: str, table_name: str) -> TableStats: ...

    def estimate_query_cost(self, sql: str, schema_name: str = "raw") -> CostEstimate: ...

    def run_staging_dbt_build(self, select: str | None = None) -> BuildResult: ...


class LLMAdapter(Protocol):
    """Pluggable LLM port supporting deterministic CI replay and live providers."""

    def diagnose_and_propose(
        self,
        incident_summary: str,
        evidence_json: str,
        attempt: int = 1,
    ) -> LLMDecision: ...
