# PipeMedic — Session Progress Log

## Checkpoint: Sprint 1 Complete ("The Patient") — Verified Live on DuckDB

**Date:** 2026-12-28  
**Active Branch:** `feat/sprint-1-the-patient`

### Done — Sprint 1 ("The Patient")
- [x] Python `3.12.16` + `uv 0.14.0` environment locked (`uv.lock`, `.venv`)
- [x] Fixed `sqlglot` compatibility pin (`>=28.0,<30.34.0`) for `datacontract-cli 1.3.1` + added `datacontract-cli[duckdb]` extra
- [x] Core package scaffold: [src/pipemedic/config.py](../src/pipemedic/config.py), [src/pipemedic/models.py](../src/pipemedic/models.py), [src/pipemedic/cli.py](../src/pipemedic/cli.py) (`pipemedic generate | load | lineage | inject`)
- [x] Deterministic synthetic ERP / CRM / Orders generator ([src/pipemedic/data_gen.py](../src/pipemedic/data_gen.py)) + DuckDB loader ([src/pipemedic/warehouse.py](../src/pipemedic/warehouse.py))
  - Seed `42`: `erp_fx_rates` (28), `erp_invoices` (162), `crm_accounts` (30), `crm_deals` (60), `orders` (180), `order_items` (370)
  - Reconciled totals: `€412,820.00` orders == `€412,820.00` invoices, `$448,943.67` revenue USD
  - Sentinel restricted PII embedded (`email`, `iban`) and logged in `baseline_metrics.json` for `C12` zero-leak assertions
- [x] **6/6 `ODCS v3.2.0` contracts** validated live with `datacontract-cli` (`FAILED_CONTRACTS=0`): `erp_fx_rates`, `erp_invoices`, `crm_accounts`, `crm_deals`, `orders`, `order_items`
- [x] **`dbt Core 1.12.8` Medallion project** (`raw` → `stg_*` → `int_*` → `fct_revenue`, `dim_accounts`, `mart_exec_kpis`) + 2 singular reconciliation tests → **`PASS=44 WARN=0 ERROR=0`**
- [x] **`OpenLineage` JSONL emitter** ([src/pipemedic/lineage.py](../src/pipemedic/lineage.py)) with `sqlglot` column-level lineage facets → emitted 11 events
- [x] **Fault Injector (`C01`–`C12`)** ([chaos/scenarios.yaml](../chaos/scenarios.yaml), [chaos/injector.py](../chaos/injector.py)) verified live (`C09` caught by `datacontract-cli`, `C11` caught by `recon_orders_vs_invoices_total`)
- [x] `ruff check`: 0 issues | `mypy --strict`: 0 issues | `pytest`: 6 passed

### Key Technical Decisions / Fixes Learned
- **ODCS `v3.2.0` strict schema details** verified directly against `odcs-3.2.0.schema.json`:
  - `enum` lives directly on the property as `[{ value: ... }]` (RFC 0033), not inside `logicalTypeOptions`.
  - DuckDB server block requires `database:` (not `path:`).
  - Owner metadata lives in `team: { name: ... }`, not `description.owner`.
- **dbt DuckDB path portability:** `profiles.yml` uses `env_var('PIPEMEDIC_DUCKDB_PATH', 'data_platform/pipemedic.duckdb')` so commands work reliably from repo root and tests can swap staging DB paths.
- **Generated CSVs** live in `data_platform/generated_raw/` (gitignored) instead of `seeds/` so `dbt build` never loads duplicate `main.*` seed tables.

### Environment Notes
- VS Code default terminal is `Command Prompt` (`cmd.exe`) and `python.defaultInterpreterPath` pointed to `Python310`; select `.venv\Scripts\python.exe` inside VS Code when running tests/linters.

### Next Step: Sprint 2 — "The Brain & Hands"
1. Commit, push `feat/sprint-1-the-patient`, open PR and merge into `main`.
2. Create branch `feat/sprint-2-agent-and-mcp`.
3. Install `agent` extra (`uv sync --extra dev --extra dbt --extra agent`).
4. Build `src/pipemedic/guardrails/` (`sqlglot` AST allowlist, immutable path lock, PII redactor, budget tracker).
5. Build `src/pipemedic/adapters/` (`DuckDBAdapter` + mock/replay & live `LLMAdapter`).
6. Build physically separated **Read-Only Investigation MCP** and **Sandbox / Action MCP** servers.
7. Build bounded `LangGraph` workflow with alert-storm dedup, `max_attempts = 2`, fail-closed `ESCALATE`, and HITL `interrupt()` + GitHub PR creation flow.
