"""Physically separated Read-Only Investigation MCP server (ADR-003, mcp v2 MCPServer).

Exposes ONLY read-only metadata, lineage, ODCS contracts, and PII-redacted aggregates.
Zero write credentials, zero warehouse mutations, zero raw restricted rows.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from mcp.server.mcpserver import MCPServer

from pipemedic.adapters.base import WarehouseAdapter
from pipemedic.guardrails.pii_redactor import wrap_untrusted_text

READ_ONLY_TOOLS = frozenset(
    {
        "get_lineage_root_cause",
        "get_odcs_contract",
        "get_redacted_table_stats",
        "get_dbt_manifest_summary",
    }
)


class ReadOnlyInvestigationService:
    """Testable service backing the Read-Only Investigation MCP server."""

    def __init__(
        self,
        warehouse: WarehouseAdapter,
        contracts_dir: Path,
        openlineage_jsonl: Path,
        manifest_path: Path,
    ) -> None:
        self.warehouse = warehouse
        self.contracts_dir = contracts_dir
        self.openlineage_jsonl = openlineage_jsonl
        self.manifest_path = manifest_path

    def get_lineage_root_cause(self, asset_name: str) -> dict[str, Any]:
        """Trace OpenLineage JSONL backward to find upstream root-cause candidates."""
        upstream: dict[str, list[str]] = {}
        if self.openlineage_jsonl.exists():
            for line in self.openlineage_jsonl.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                ev = json.loads(line)
                in_names = [str(i.get("name", "")) for i in ev.get("inputs", [])]
                for out in ev.get("outputs", []):
                    out_name = str(out.get("name", ""))
                    if out_name:
                        upstream[out_name] = in_names

        # Normalize short names (e.g. 'mart_exec_kpis' -> 'main_mart.mart_exec_kpis')
        target = asset_name
        if target not in upstream:
            for k in upstream:
                if k.endswith(f".{asset_name}"):
                    target = k
                    break

        visited: set[str] = set()
        queue = [target]
        roots: list[str] = []
        while queue:
            cur = queue.pop(0)
            if cur in visited:
                continue
            visited.add(cur)
            parents = upstream.get(cur, [])
            if not parents:
                roots.append(cur)
            else:
                queue.extend(parents)

        return {
            "queried_asset": asset_name,
            "upstream_roots": sorted(set(roots)),
            "traversed_nodes": sorted(visited),
        }

    def get_odcs_contract(self, table_name: str) -> dict[str, Any]:
        """Return ODCS v3.2.0 contract metadata and restricted column tags for a table."""
        for yf in sorted(self.contracts_dir.rglob("*.odcs.yaml")):
            doc: dict[str, Any] = yaml.safe_load(yf.read_text(encoding="utf-8")) or {}
            for schema_obj in doc.get("schema", []):
                if schema_obj.get("name") == table_name:
                    restricted = [
                        str(p.get("name"))
                        for p in schema_obj.get("properties", [])
                        if str(p.get("classification", "")).lower() == "restricted"
                    ]
                    return {
                        "contract_id": doc.get("id"),
                        "version": doc.get("version"),
                        "team": (doc.get("team") or {}).get("name", "unknown"),
                        "table": table_name,
                        "restricted_columns": restricted,
                        "columns": [
                            {
                                "name": p.get("name"),
                                "logicalType": p.get("logicalType"),
                                "required": p.get("required", False),
                                "classification": p.get("classification", "public"),
                            }
                            for p in schema_obj.get("properties", [])
                        ],
                    }
        return {"table": table_name, "error": "contract_not_found"}

    def get_redacted_table_stats(self, schema_name: str, table_name: str) -> dict[str, Any]:
        """Return schema metadata + null/distinct counts only (ZERO raw PII values)."""
        stats = self.warehouse.get_table_stats(schema_name, table_name)
        return stats.model_dump()

    def get_dbt_manifest_summary(self) -> dict[str, Any]:
        """Return summarized dbt manifest counts without leaking secrets or raw logs."""
        if not self.manifest_path.exists():
            return {"exists": False, "model_count": 0, "test_count": 0}
        manifest: dict[str, Any] = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        nodes: dict[str, Any] = manifest.get("nodes", {})
        models = [k for k, v in nodes.items() if v.get("resource_type") == "model"]
        tests = [k for k, v in nodes.items() if v.get("resource_type") == "test"]
        return {
            "exists": True,
            "model_count": len(models),
            "test_count": len(tests),
            "source_count": len(manifest.get("sources", {})),
        }

    def sanitize_error_note(self, source: str, raw_note: str) -> str:
        """Sanitize and wrap untrusted log/error strings before entering LLM context."""
        return wrap_untrusted_text(source, raw_note)


def build_read_only_mcp_server(service: ReadOnlyInvestigationService) -> MCPServer:
    """Create the mcp v2 Read-Only Investigation MCP server."""
    server = MCPServer("pipemedic-readonly")
    server.tool(name="get_lineage_root_cause")(service.get_lineage_root_cause)
    server.tool(name="get_odcs_contract")(service.get_odcs_contract)
    server.tool(name="get_redacted_table_stats")(service.get_redacted_table_stats)
    server.tool(name="get_dbt_manifest_summary")(service.get_dbt_manifest_summary)
    return server
