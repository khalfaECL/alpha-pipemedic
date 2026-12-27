# PipeMedic — Session Progress Log

## Checkpoint: Sprint 0 Complete (Ready for PR Review & Merge to `main`)

**Date:** 2026-12-27  
**Active Branch:** `docs/sprint-0-foundation`

### Done
- [x] Branch workflow established (`docs/sprint-0-foundation`)
- [x] [README.md](../README.md) written (origin/vision, problem, goals, conceptual architecture, hierarchy, safety commitments, verified research foundations — zero emojis, zero prose hyphens)
- [x] [.gitignore](../.gitignore) added (Python, `uv`, `.venv`, `.env`/secrets, `*.duckdb*`, dbt artifacts, OpenLineage JSONL, Terraform, UI)
- [x] [docs/prd.md](prd.md) drafted (target persona, 5-step incident loop + JSON trigger contract, 7 non-goals, 5 KPIs with exact formulas & thresholds)
- [x] [docs/adr/001-odcs-data-contracts.md](adr/001-odcs-data-contracts.md) (`ODCS v3.2.0`, single-source-of-truth split vs. dbt `schema.yml`, immutable contracts during repair)
- [x] [docs/adr/002-dbt-core-and-openlineage.md](adr/002-dbt-core-and-openlineage.md) (`dbt Core` Apache-2.0 + `OpenLineage` hybrid column-level lineage via `sqlglot`, JSONL CI mode vs. opt-in `Marquez`, honest `SQLMesh`/`dbt Fusion` trade-off)
- [x] [docs/adr/003-human-in-the-loop-safety.md](adr/003-human-in-the-loop-safety.md) (Read-Only vs. Sandbox MCP split, PII/GDPR boundary, prompt-injection defense, `sqlglot` AST allowlist, anti-test-weakening locks, hard caps failing closed, alert-storm dedup, HITL `interrupt()` persistence)
- [x] [docs/adr/004-dual-engine-duckdb-bigquery.md](adr/004-dual-engine-duckdb-bigquery.md) (Hexagonal `WarehouseAdapter` & `LLMAdapter` `Protocol`s, dialect parity rules, honest DuckDB proxy vs. BQ `--dry_run` cost semantics)
- [x] [docs/chaos_matrix.md](chaos_matrix.md) (12 deterministic scenarios across ERP/CRM/App, alert-storm dedup `C08`, and 4 deceptive `ESCALATE` traps `C09`–`C12`)
- [x] [docs/architecture.md](architecture.md) (Runtime trust-boundary diagram + dual-engine Ports & Adapters diagram + module responsibility table)
- [x] [pyproject.toml](../pyproject.toml) (`uv` + `src/pipemedic/` layout, Python `>=3.12`, lean core deps + split optional extras, strict `ruff`/`mypy`/`pytest`)
- [x] PRD explainer videos rendered in conversation artifacts (`pipemedic_prd_explainer_v2.mp4`, 4:22 neural narration)

### Key Decisions Made
- **ODCS `v3.2.0`** owns source schemas, SLAs, and PII `classification` tags; **dbt** owns transformation tests & cross-system reconciliation invariants.
- **Column-level lineage** combines `OpenLineage` facets with deterministic `sqlglot` AST extraction over compiled dbt SQL.
- **Local CI stays 100% free:** `DuckDB` + JSONL OpenLineage + mock/replay LLM adapter; GCP billing stays **OFF** until Sprint 5.
- **Safety defaults fail closed:** `max_attempts = 2`, `$0.25` LLM hard cap, `90 s` local timeout, `1 GB` BQ staging scan cap → `ESCALATE`.

### Environment Note / Minor Blocker
- `uv` is **not yet installed** in the local Windows shell (`python 3.14.2` is present). Before Sprint 1 coding:
  1. Install `uv` (e.g. `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`),
  2. Run `uv python install 3.12 && uv sync --extra dev --extra dbt` to generate `uv.lock` cleanly (keep `Python 3.12` for maximum `dbt-core` / `langgraph` wheel compatibility).
- `docs/prd.md` remains marked Draft v0.1 until Youssef reviews and confirms wording in his own words before merging PR to `main`.

### Next Step: Sprint 1 — "The Patient"
1. Merge `docs/sprint-0-foundation` → `main` via Pull Request (GitHub Desktop).
2. Create branch `feat/sprint-1-the-patient`.
3. Scaffold `src/pipemedic/` package skeleton + `uv.lock`.
4. Build deterministic synthetic data generator (ERP, CRM, Orders with fixed seed + clean baseline snapshots + sentinel restricted PII fields for `C12`).
5. Author 6 `ODCS v3.2.0` contracts under `contracts/` + verify `datacontract-cli` parity on `DuckDB`.
6. Build `dbt Core` Medallion models (`raw` → `stg_*` → `int_*` → `fct_revenue`, `dim_accounts`, `mart_exec_kpis`) + reconciliation tests + JSONL `OpenLineage` emission.
7. Build the Fault Injector CLI covering `C01`–`C12` from [docs/chaos_matrix.md](chaos_matrix.md).
