"""Deterministic OpenLineage JSONL emitter + sqlglot column-level lineage extractor (ADR-002)."""
from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import sqlglot
from sqlglot import exp

OPENLINEAGE_PRODUCER = "https://github.com/khalfaECL/alpha-pipemedic"
OPENLINEAGE_SCHEMA_URL = "https://openlineage.io/spec/2-0-2/OpenLineage.json"


def _extract_input_columns(sql: str, dialect: str = "duckdb") -> dict[str, list[str]]:
    """Extract output_col -> sorted list of referenced source column names via sqlglot AST."""
    mapping: dict[str, list[str]] = {}
    try:
        parsed = sqlglot.parse_one(sql, read=dialect)
    except sqlglot.errors.ParseError:
        return mapping
    select = parsed if isinstance(parsed, exp.Select) else parsed.find(exp.Select)
    if select is None:
        return mapping
    for proj in select.expressions:
        out_name = proj.alias_or_name
        if not out_name:
            continue
        cols = sorted({c.sql(dialect=dialect) for c in proj.find_all(exp.Column)})
        if cols:
            mapping[out_name] = cols
    return mapping


def emit_openlineage_from_dbt(
    target_dir: Path,
    output_jsonl: Path,
    namespace: str = "pipemedic.local_duckdb",
    run_id: str | None = None,
) -> tuple[str, int]:
    """Read dbt manifest.json + run_results.json and write OpenLineage JSONL events."""
    manifest_path = target_dir / "manifest.json"
    results_path = target_dir / "run_results.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing dbt manifest: {manifest_path}")

    manifest: dict[str, Any] = json.loads(manifest_path.read_text(encoding="utf-8"))
    results_by_id: dict[str, dict[str, Any]] = {}
    if results_path.exists():
        run_results: dict[str, Any] = json.loads(results_path.read_text(encoding="utf-8"))
        for r in run_results.get("results", []):
            results_by_id[str(r.get("unique_id", ""))] = r

    nodes: dict[str, Any] = manifest.get("nodes", {})
    sources: dict[str, Any] = manifest.get("sources", {})
    ol_run_id = run_id or str(uuid.uuid4())
    now_iso = datetime.now(tz=UTC).isoformat()

    output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    events: list[dict[str, Any]] = []

    for unique_id, node in sorted(nodes.items()):
        if node.get("resource_type") != "model":
            continue
        name = str(node.get("name", unique_id))
        schema_name = str(node.get("schema", "main"))
        depends = node.get("depends_on", {}).get("nodes", [])

        inputs: list[dict[str, Any]] = []
        for dep_id in depends:
            dep_node = nodes.get(dep_id) or sources.get(dep_id)
            if dep_node is None:
                continue
            dep_schema = str(dep_node.get("schema", "raw"))
            dep_name = str(dep_node.get("name", dep_id))
            inputs.append({"namespace": namespace, "name": f"{dep_schema}.{dep_name}"})

        compiled_sql = str(node.get("compiled_code") or node.get("raw_code") or "")
        col_map = _extract_input_columns(compiled_sql, dialect="duckdb")
        col_fields: dict[str, Any] = {}
        for out_col, src_cols in col_map.items():
            col_fields[out_col] = {
                "inputFields": [
                    {
                        "namespace": namespace,
                        "name": inputs[0]["name"] if inputs else "unknown",
                        "field": sc,
                    }
                    for sc in src_cols
                ]
            }

        res = results_by_id.get(unique_id, {})
        status = str(res.get("status", "success"))
        event_type = "FAIL" if status in ("error", "fail") else "COMPLETE"

        outputs: list[dict[str, Any]] = [
            {
                "namespace": namespace,
                "name": f"{schema_name}.{name}",
                "facets": {
                    "columnLineage": {
                        "_producer": OPENLINEAGE_PRODUCER,
                        "_schemaURL": OPENLINEAGE_SCHEMA_URL,
                        "fields": col_fields,
                    }
                },
            }
        ]
        event: dict[str, Any] = {
            "eventType": event_type,
            "eventTime": now_iso,
            "producer": OPENLINEAGE_PRODUCER,
            "schemaURL": OPENLINEAGE_SCHEMA_URL,
            "run": {
                "runId": f"{ol_run_id}:{name}",
                "facets": {
                    "parentRun": {
                        "run": {"runId": ol_run_id},
                        "job": {"namespace": namespace, "name": "dbt_build"},
                    }
                },
            },
            "job": {"namespace": namespace, "name": f"dbt.{name}"},
            "inputs": inputs,
            "outputs": outputs,
        }
        events.append(event)

    with output_jsonl.open("w", encoding="utf-8") as fh:
        for ev in events:
            fh.write(json.dumps(ev) + "\n")

    return ol_run_id, len(events)
