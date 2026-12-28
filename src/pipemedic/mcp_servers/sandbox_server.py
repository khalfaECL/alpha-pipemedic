"""Physically separated Sandbox / Action MCP server (ADR-003, mcp v2 MCPServer).

Enforces AST allowlist, immutable path lock, staging-only dbt builds, cost gates,
and PR-packet creation restricted to pipemedic/<incident_id> branches.
Zero production credentials, zero pushes to main, zero auto-merge.
"""
from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from pipemedic.adapters.base import BuildResult, CostEstimate, WarehouseAdapter
from pipemedic.guardrails.path_guard import validate_patch_path
from pipemedic.guardrails.sql_guard import validate_sql_patch

SANDBOX_TOOLS = frozenset(
    {
        "validate_sql_patch",
        "estimate_query_cost",
        "run_staging_dbt_build",
        "prepare_pr_packet",
    }
)


class SandboxActionService:
    """Testable service backing the Sandbox / Action MCP server."""

    def __init__(self, warehouse: WarehouseAdapter, dialect: str = "duckdb") -> None:
        self.warehouse = warehouse
        self.dialect = dialect

    def validate_sql_patch(self, target_path: str, sql: str) -> dict[str, Any]:
        """Run immutable path lock + sqlglot AST allowlist check."""
        canonical_path = validate_patch_path(target_path)
        stmt_types = validate_sql_patch(sql, dialect=self.dialect)
        return {
            "valid": True,
            "target_path": canonical_path,
            "statement_types": stmt_types,
        }

    def estimate_query_cost(self, sql: str, schema_name: str = "raw") -> dict[str, Any]:
        """Estimate scan bytes and EUR cost (proxy locally, --dry_run in BigQuery)."""
        est: CostEstimate = self.warehouse.estimate_query_cost(sql, schema_name=schema_name)
        return est.model_dump()

    def run_staging_dbt_build(self, select: str | None = None) -> dict[str, Any]:
        """Run dbt build against the isolated staging environment only."""
        res: BuildResult = self.warehouse.run_staging_dbt_build(select=select)
        return res.model_dump()

    def prepare_pr_packet(
        self,
        incident_id: str,
        target_path: str,
        proposed_sql: str,
        root_cause_summary: str,
        blast_radius: list[str],
        cost_estimate: dict[str, Any],
    ) -> dict[str, Any]:
        """Build a branch-locked PR proposal (never pushes to main, never auto-merges)."""
        canonical_path = validate_patch_path(target_path)
        validate_sql_patch(proposed_sql, dialect=self.dialect)
        safe_id = "".join(c for c in incident_id if c.isalnum() or c in "-_")
        if not safe_id:
            raise ValueError("Invalid incident_id for PR branch name.")
        return {
            "branch": f"pipemedic/{safe_id}",
            "base_branch": "main",
            "auto_merge": False,
            "target_path": canonical_path,
            "proposed_sql": proposed_sql,
            "root_cause_summary": root_cause_summary,
            "blast_radius": blast_radius,
            "cost_estimate": cost_estimate,
        }


def build_sandbox_mcp_server(service: SandboxActionService) -> MCPServer:
    """Create the mcp v2 Sandbox / Action MCP server."""
    server = MCPServer("pipemedic-sandbox")
    server.tool(name="validate_sql_patch")(service.validate_sql_patch)
    server.tool(name="estimate_query_cost")(service.estimate_query_cost)
    server.tool(name="run_staging_dbt_build")(service.run_staging_dbt_build)
    server.tool(name="prepare_pr_packet")(service.prepare_pr_packet)
    return server
