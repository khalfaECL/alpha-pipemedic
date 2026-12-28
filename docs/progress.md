# PipeMedic — Session Progress Log

## Checkpoint: Sprint 2 Complete ("The Brain & Hands") — Verified Locally

**Date:** 2026-12-28  
**Active Branch:** `feat/sprint-2-agent-and-mcp`

### Done — Sprint 2 ("The Brain & Hands")
- [x] Installed `agent` extra (`langgraph 1.3.6`, `mcp 2.4.1` using v2 `MCPServer` API) and locked `uv.lock`
- [x] Deterministic safety guardrails under `src/pipemedic/guardrails/`:
  - [sql_guard.py](../src/pipemedic/guardrails/sql_guard.py): `sqlglot` AST allowlist (`SELECT`/`WITH`/`UNION` only; Jinja-safe preprocessing; blocks `DROP`, `DELETE`, `UPDATE`, `MERGE`, `TRUNCATE`, `EXPORT DATA`, multi-statement injections)
  - [path_guard.py](../src/pipemedic/guardrails/path_guard.py): immutable path lock (`data_platform/models/**/*.sql` only; blocks `raw/`, `contracts/`, `tests/`, `schema.yml`, `infra/`, `.github/`, traversal)
  - [pii_redactor.py](../src/pipemedic/guardrails/pii_redactor.py): loads `classification: restricted` columns from `ODCS v3.2.0` contracts, scrubs emails/IBANs, strips control chars, redacts indirect prompt-injection directives, wraps untrusted text
  - [budgets.py](../src/pipemedic/guardrails/budgets.py): fail-closed `IncidentBudget` (`max_attempts = 2`, `$0.25` cap, `90 s` timeout, `1 GB` scan cap)
- [x] Hexagonal adapters under `src/pipemedic/adapters/`:
  - [base.py](../src/pipemedic/adapters/base.py): `WarehouseAdapter` & `LLMAdapter` `Protocol`s + typed Pydantic schemas
  - [duckdb_adapter.py](../src/pipemedic/adapters/duckdb_adapter.py): PII-safe metadata/null/distinct stats, synthetic byte/EUR proxy cost check, isolated staging `dbt build`
  - [llm_adapter.py](../src/pipemedic/adapters/llm_adapter.py): `ReplayLLMAdapter` covering `C01`–`C12` deterministically at `$0.00` CI cost (recording every received prompt for zero-leak assertions)
- [x] Physically separated `mcp v2` `MCPServer` implementations under `src/pipemedic/mcp_servers/`:
  - [read_only_server.py](../src/pipemedic/mcp_servers/read_only_server.py): `get_lineage_root_cause`, `get_odcs_contract`, `get_redacted_table_stats`, `get_dbt_manifest_summary`
  - [sandbox_server.py](../src/pipemedic/mcp_servers/sandbox_server.py): `validate_sql_patch`, `estimate_query_cost`, `run_staging_dbt_build`, `prepare_pr_packet` (branch-locked to `pipemedic/<id>`, `auto_merge: False`)
- [x] Bounded `LangGraph` HITL workflow under `src/pipemedic/graph/`:
  - [state.py](../src/pipemedic/graph/state.py), [workflow.py](../src/pipemedic/graph/workflow.py): `triage_and_dedup` → `investigate` → `propose` → `verify` (bounded retry loop) → `interrupt()` → `emit_pr` / `emit_escalate`
  - `DedupRegistry` collapses alert-storm duplicates into 1 active incident
- [x] Test suite [tests/test_sprint2_agent.py](../tests/test_sprint2_agent.py) verified:
  - `ruff check`: `All checks passed!`
  - `mypy --strict`: `Success: no issues found in 22 source files`
  - `pytest -v`: **`18 passed in 6.87s`** (Sprint 1 + Sprint 2)

### Key Technical Notes
- `mcp 2.4.1` renamed `FastMCP` → `MCPServer` (`from mcp.server.mcpserver import MCPServer`); both MCP servers are built natively on the v2 API.
- Minor `langgraph 1.3` warning observed regarding `allowed_msgpack_modules` for `IncidentTrigger` inside checkpoints; harmless for dev, worth registering explicitly or storing dict payloads in Sprint 3 when moving to SQLite/Postgres persistence.

### Next Step: Sprint 3 — "The Proof"
1. Commit & push `feat/sprint-2-agent-and-mcp`, open PR & merge into `main`, then create `feat/sprint-3-evals-and-otel`.
2. Install `otel` extra (`uv sync --extra dev --extra dbt --extra agent --extra otel`).
3. Build `src/pipemedic/observability/` (`OpenTelemetry GenAI` semantic spans `gen_ai.*`, `invoke_agent`, `execute_tool` → JSONL sink / optional `Langfuse`).
4. Build `chaos/eval_runner.py` running all 12 scenarios (`C01`–`C12`) and scoring all 5 KPIs (`diagnosis %`, `staging-verified fix %`, `false-fix %`, `P95 MTTR`, `$/incident`) plus zero-PII trace assertion.
5. Add `.github/workflows/ci.yml` (lint, mypy, DuckDB dbt CI, eval regression gate).
