"""Typed LangGraph state and output packet definitions (ADR-003)."""
from __future__ import annotations

from typing import Any, Literal, TypedDict

from pipemedic.models import IncidentTrigger


class IncidentState(TypedDict, total=False):
    """Mutable typed state flowing through the bounded PipeMedic LangGraph workflow."""

    trigger: IncidentTrigger
    scenario_id: str
    dedup_key: str
    is_duplicate: bool
    root_cause_asset: str
    root_cause_column: str
    blast_radius: list[str]
    evidence: dict[str, Any]
    decision_action: Literal["AUTO-PATCH", "ESCALATE"]
    reasoning: str
    recommended_owner: str
    target_path: str
    proposed_sql: str
    guardrail_ok: bool
    guardrail_error: str
    cost_estimate: dict[str, Any]
    staging_ok: bool
    attempts_used: int
    llm_cost_usd: float
    tokens_used: int
    human_approved: bool
    outcome: Literal["PR_READY", "ESCALATED", "DEDUPED_SKIPPED"]
    pr_packet: dict[str, Any]
    escalate_packet: dict[str, Any]
