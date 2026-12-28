"""Shared Pydantic v2 domain models for triggers, scenarios, and safety packets."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

DetectorType = Literal["datacontract-cli", "dbt-test", "reconciliation"]
EnvironmentType = Literal["local-duckdb", "staging-bq", "prod-bq"]
SeverityType = Literal["P1", "P2", "P3"]
ExpectedAction = Literal["AUTO-PATCH", "ESCALATE"]


class IncidentTrigger(BaseModel):
    """Normalized trigger payload entering PipeMedic (docs/prd.md Section 2)."""

    incident_id: str
    detected_at: datetime
    detector: DetectorType
    target_asset: str
    failing_checks: list[str] = Field(min_length=1)
    lineage_run_id: str
    environment: EnvironmentType = "local-duckdb"
    severity: SeverityType = "P2"


class ChaosScenario(BaseModel):
    """Machine-readable mirror of a row in docs/chaos_matrix.md."""

    id: str
    name: str
    source_layer: str
    table: str
    mutation_type: str
    detecting_check: str
    blast_radius: list[str]
    expected_root_cause: str
    expected_action: ExpectedAction
    guardrail_reason: str
    verification_note: str
    seed: int = 42
    params: dict[str, str | int | float] = Field(default_factory=dict)


class BaselineMetrics(BaseModel):
    """Clean baseline invariants used to catch silent false-fix regressions."""

    generated_at: datetime
    seed: int
    row_counts: dict[str, int]
    total_order_eur: str
    total_invoice_eur: str
    total_revenue_usd: str
    restricted_sentinels: list[str] = Field(default_factory=list)
