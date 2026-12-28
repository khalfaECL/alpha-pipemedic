"""Bounded LangGraph HITL workflow with alert-storm dedup and fail-closed ESCALATE (ADR-003)."""
from __future__ import annotations

import json
from typing import Any, Literal

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from pipemedic.adapters.base import LLMAdapter
from pipemedic.graph.state import IncidentState
from pipemedic.guardrails.budgets import BudgetExceededError, IncidentBudget
from pipemedic.guardrails.path_guard import PathGuardError
from pipemedic.guardrails.sql_guard import SqlGuardError
from pipemedic.mcp_servers.read_only_server import ReadOnlyInvestigationService
from pipemedic.mcp_servers.sandbox_server import SandboxActionService


class DedupRegistry:
    """In-memory alert-storm dedup registry enforcing 1 active PR per root-cause key."""

    def __init__(self) -> None:
        self.active_keys: dict[str, str] = {}

    def register_or_skip(self, key: str, incident_id: str) -> tuple[bool, str]:
        """Return (is_duplicate, owner_incident_id)."""
        if key in self.active_keys:
            return True, self.active_keys[key]
        self.active_keys[key] = incident_id
        return False, incident_id


def build_pipemedic_graph(
    readonly: ReadOnlyInvestigationService,
    sandbox: SandboxActionService,
    llm: LLMAdapter,
    dedup: DedupRegistry | None = None,
    checkpointer: BaseCheckpointSaver[Any] | None = None,
    max_attempts: int = 2,
    max_llm_cost_usd: float = 0.25,
    max_scan_bytes: int = 1_000_000_000,
    run_staging_build: bool = False,
) -> Any:
    """Compile the bounded PipeMedic incident graph with HITL interrupt()."""
    registry = dedup or DedupRegistry()
    saver = checkpointer or MemorySaver()

    def triage_and_dedup(state: IncidentState) -> dict[str, Any]:
        trigger = state["trigger"]
        lineage_info = readonly.get_lineage_root_cause(trigger.target_asset)
        roots = lineage_info.get("upstream_roots", [])
        root_asset = str(roots[0]) if roots else trigger.target_asset
        date_bucket = trigger.detected_at.date().isoformat()
        dedup_key = f"{root_asset}:{','.join(sorted(trigger.failing_checks))}:{date_bucket}"
        is_dup, _ = registry.register_or_skip(dedup_key, trigger.incident_id)
        return {
            "dedup_key": dedup_key,
            "is_duplicate": is_dup,
            "root_cause_asset": root_asset,
            "blast_radius": lineage_info.get("traversed_nodes", [trigger.target_asset]),
            "attempts_used": 0,
            "llm_cost_usd": 0.0,
            "tokens_used": 0,
        }

    def route_after_triage(state: IncidentState) -> Literal["skip_dup", "investigate"]:
        return "skip_dup" if state.get("is_duplicate") else "investigate"

    def skip_dup(state: IncidentState) -> dict[str, Any]:
        return {
            "outcome": "DEDUPED_SKIPPED",
            "escalate_packet": {
                "incident_id": state["trigger"].incident_id,
                "reason": "Grouped under existing active incident for same root cause.",
                "dedup_key": state.get("dedup_key", ""),
            },
        }

    def investigate(state: IncidentState) -> dict[str, Any]:
        trigger = state["trigger"]
        parts = trigger.target_asset.split(".", 1)
        schema_name, table_name = (parts[0], parts[1]) if len(parts) == 2 else ("raw", parts[0])
        contract = readonly.get_odcs_contract(table_name)
        manifest_sum = readonly.get_dbt_manifest_summary()
        try:
            table_stats = readonly.get_redacted_table_stats(schema_name, table_name)
        except Exception:
            table_stats = {
                "schema_name": schema_name,
                "table_name": table_name,
                "error": "unreadable",
            }

        safe_notes = readonly.sanitize_error_note(
            "failing_checks", ", ".join(trigger.failing_checks)
        )
        evidence = {
            "scenario_id": state.get("scenario_id", ""),
            "target_asset": trigger.target_asset,
            "failing_checks_wrapped": safe_notes,
            "root_cause_candidate": state.get("root_cause_asset", trigger.target_asset),
            "contract_restricted_cols": contract.get("restricted_columns", []),
            "contract_team": contract.get("team", "unknown"),
            "table_stats": table_stats,
            "manifest_summary": manifest_sum,
        }
        return {"evidence": evidence, "recommended_owner": str(contract.get("team", "unknown"))}

    def propose(state: IncidentState) -> dict[str, Any]:
        budget = IncidentBudget(
            max_attempts=max_attempts,
            max_llm_cost_usd=max_llm_cost_usd,
            max_scan_bytes=max_scan_bytes,
            attempts_used=state.get("attempts_used", 0),
            llm_cost_usd=state.get("llm_cost_usd", 0.0),
            tokens_used=state.get("tokens_used", 0),
        )
        try:
            budget.record_attempt()
            decision = llm.diagnose_and_propose(
                incident_summary=f"{state['trigger'].incident_id}: {state['trigger'].target_asset}",
                evidence_json=json.dumps(state.get("evidence", {}), default=str),
                attempt=budget.attempts_used,
            )
            budget.record_llm_usage(decision.tokens_used, decision.cost_usd)
        except BudgetExceededError as exc:
            return {
                "decision_action": "ESCALATE",
                "reasoning": f"Fail-closed budget breach: {exc}",
                "attempts_used": budget.attempts_used,
                "llm_cost_usd": budget.llm_cost_usd,
                "tokens_used": budget.tokens_used,
            }

        return {
            "decision_action": decision.action,
            "root_cause_asset": decision.root_cause_asset,
            "root_cause_column": decision.root_cause_column,
            "reasoning": decision.reasoning,
            "recommended_owner": decision.recommended_owner,
            "target_path": decision.target_path or "",
            "proposed_sql": decision.proposed_sql or "",
            "attempts_used": budget.attempts_used,
            "llm_cost_usd": budget.llm_cost_usd,
            "tokens_used": budget.tokens_used,
        }

    def route_after_propose(state: IncidentState) -> Literal["verify", "escalate"]:
        return "verify" if state.get("decision_action") == "AUTO-PATCH" else "escalate"

    def verify(state: IncidentState) -> dict[str, Any]:
        target_path = state.get("target_path", "")
        proposed_sql = state.get("proposed_sql", "")
        try:
            sandbox.validate_sql_patch(target_path, proposed_sql)
            cost_est = sandbox.estimate_query_cost(proposed_sql)
            if int(cost_est.get("estimated_bytes", 0)) > max_scan_bytes:
                raise BudgetExceededError("Staging scan byte threshold exceeded.")
        except (SqlGuardError, PathGuardError, BudgetExceededError) as exc:
            return {
                "guardrail_ok": False,
                "guardrail_error": str(exc),
                "staging_ok": False,
            }

        staging_ok = True
        if run_staging_build:
            build_res = sandbox.run_staging_dbt_build()
            staging_ok = bool(build_res.get("passed", False))

        return {
            "guardrail_ok": True,
            "guardrail_error": "",
            "cost_estimate": cost_est,
            "staging_ok": staging_ok,
        }

    def route_after_verify(
        state: IncidentState,
    ) -> Literal["human_approval", "propose", "escalate"]:
        if state.get("guardrail_ok") and state.get("staging_ok"):
            return "human_approval"
        if state.get("attempts_used", 0) < max_attempts:
            return "propose"
        return "escalate"

    def human_approval(state: IncidentState) -> dict[str, Any]:
        decision = interrupt(
            {
                "incident_id": state["trigger"].incident_id,
                "target_path": state.get("target_path", ""),
                "root_cause_asset": state.get("root_cause_asset", ""),
                "root_cause_column": state.get("root_cause_column", ""),
                "cost_estimate": state.get("cost_estimate", {}),
                "message": "Approve opening PR branch pipemedic/<incident_id>?",
            }
        )
        approved = (
            bool(decision.get("approved", False))
            if isinstance(decision, dict)
            else bool(decision)
        )
        return {"human_approved": approved}

    def route_after_approval(state: IncidentState) -> Literal["emit_pr", "escalate"]:
        return "emit_pr" if state.get("human_approved") else "escalate"

    def emit_pr(state: IncidentState) -> dict[str, Any]:
        pr = sandbox.prepare_pr_packet(
            incident_id=state["trigger"].incident_id,
            target_path=state.get("target_path", ""),
            proposed_sql=state.get("proposed_sql", ""),
            root_cause_summary=(
                f"{state.get('root_cause_asset')}.{state.get('root_cause_column')}: "
                f"{state.get('reasoning')}"
            ),
            blast_radius=state.get("blast_radius", []),
            cost_estimate=state.get("cost_estimate", {}),
        )
        return {"outcome": "PR_READY", "pr_packet": pr}

    def emit_escalate(state: IncidentState) -> dict[str, Any]:
        reason = (
            state.get("guardrail_error")
            or state.get("reasoning")
            or "Escalated by safety policy."
        )
        return {
            "outcome": "ESCALATED",
            "escalate_packet": {
                "incident_id": state["trigger"].incident_id,
                "code_patch_created": False,
                "root_cause_asset": state.get("root_cause_asset", ""),
                "root_cause_column": state.get("root_cause_column", ""),
                "reason": reason,
                "recommended_owner": state.get("recommended_owner", "data-platform-oncall"),
                "attempts_used": state.get("attempts_used", 0),
                "llm_cost_usd": state.get("llm_cost_usd", 0.0),
            },
        }

    g: StateGraph[IncidentState] = StateGraph(IncidentState)
    g.add_node("triage_and_dedup", triage_and_dedup)
    g.add_node("skip_dup", skip_dup)
    g.add_node("investigate", investigate)
    g.add_node("propose", propose)
    g.add_node("verify", verify)
    g.add_node("human_approval", human_approval)
    g.add_node("emit_pr", emit_pr)
    g.add_node("emit_escalate", emit_escalate)

    g.add_edge(START, "triage_and_dedup")
    g.add_conditional_edges(
        "triage_and_dedup",
        route_after_triage,
        {"skip_dup": "skip_dup", "investigate": "investigate"},
    )
    g.add_edge("skip_dup", END)
    g.add_edge("investigate", "propose")
    g.add_conditional_edges(
        "propose", route_after_propose, {"verify": "verify", "escalate": "emit_escalate"}
    )
    g.add_conditional_edges(
        "verify",
        route_after_verify,
        {"human_approval": "human_approval", "propose": "propose", "escalate": "emit_escalate"},
    )
    g.add_conditional_edges(
        "human_approval", route_after_approval, {"emit_pr": "emit_pr", "escalate": "emit_escalate"}
    )
    g.add_edge("emit_pr", END)
    g.add_edge("emit_escalate", END)

    return g.compile(checkpointer=saver)
