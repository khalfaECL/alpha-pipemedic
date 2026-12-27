# ADR 004: Dual-Engine Ports & Adapters (`DuckDB` ↔ `BigQuery` + Pluggable LLM)

- **Status:** Accepted
- **Date:** 2026-12-27
- **Deciders:** Youssef Khalfa

## Context

GCP billing is currently **OFF** during development, and local/CI execution must remain **100% free, fast, and deterministic** on Windows. At the same time, Sprint 5 deploys PipeMedic to Google Cloud (`BigQuery`, `Cloud Run`, `Pub/Sub`, `Secret Manager`).

Writing SQL or agent code directly against `BigQuery` SDK types breaks zero-cost local CI; writing exclusively for `DuckDB` creates painful surprises during cloud deployment due to SQL dialect and billing-model differences.

## Decision

Apply a **Ports & Adapters (Hexagonal)** architecture inside `src/pipemedic/adapters/`:

1. **Warehouse Port (`WarehouseAdapter` `Protocol`):**
   - Defines minimal engine-agnostic operations: `get_table_schema()`, `get_column_stats()`, `estimate_query_cost()`, and `run_dbt_staging()`.
   - Two concrete implementations: `DuckDBAdapter` (local file/in-memory, zero cost) and `BigQueryAdapter` (cloud staging dataset, `--dry_run` cost estimation).
2. **LLM Provider Port (`LLMAdapter` `Protocol`):**
   - Structured output enforced via `pydantic` v2 schemas; every call logs prompt/completion tokens and estimated `$` cost.
   - Includes a **deterministic replay / mock adapter** so unit tests and GitHub Actions CI run reproducibly with zero API cost or flakiness. Live API providers swap via config/env var only.
3. **SQL Dialect Parity Rules (enforced across all `data_platform/models/`):**
   - Prefer portable ANSI SQL and dbt cross-database macros over engine-specific syntax.
   - Explicit compatibility rules tested via `sqlglot` transpilation (`duckdb` ↔ `bigquery`):
     - **Casting:** Use a dbt macro wrapping `TRY_CAST` (`DuckDB`) / `SAFE_CAST` (`BigQuery`).
     - **Timestamps:** Store normalized **UTC** timestamps everywhere; never rely on implicit session timezones.
     - **Decimals & FX math:** Use explicit `DECIMAL(18, 6)` / `NUMERIC` (never `FLOAT`/`DOUBLE`) for currency rates and monetary sums so rounding matches across engines.
     - **Date truncation:** Explicitly specify week start if using `DATE_TRUNC` (`DuckDB` Monday vs. `BigQuery` Sunday default).
     - **Metadata:** Abstract `INFORMATION_SCHEMA` queries inside the adapter; never expose raw engine queries inside the agent graph.
4. **Honest Cost-Gate Semantics:**
   - **`BigQueryAdapter`:** Executes native `--dry_run` to retrieve `total_bytes_processed` and converts bytes to estimated `€` using configurable on-demand pricing.
   - **`DuckDBAdapter`:** DuckDB does not bill per scanned byte, so `estimate_query_cost()` returns a deterministic **synthetic byte/row-count proxy** derived from referenced table sizes (`EXPLAIN` / metadata), clearly flagged `is_estimated_proxy = true` so cost-gate logic is still exercised locally.

## Alternatives Considered

- **BigQuery Sandbox / free tier for all dev:** Requires cloud credentials on every dev/CI run, slower feedback loop, risk of accidental billing once enabled, and fragile internet dependency.
- **DuckDB only (skip BigQuery):** Zero cloud cost forever, but fails to demonstrate real GCP deployment, IAM least privilege, `--dry_run` FinOps checks, and `Terraform` IaC.
- **Raw SQL strings with manual `if engine == "bq"` branches:** Leaks dialect logic across models and turns every agent patch into a fragile multi-dialect fork.

## Consequences

- **Positive:** Zero-cost local dev and fast CI; clean swap to `BigQuery` in Sprint 5; deterministic mock LLM mode enables regression testing on every PR; eliminates vendor lock-in.
- **Negative / Risk:** Slight upfront abstraction cost and disciplined SQL macro usage. A subtle rounding or null-ordering difference (`NULLS FIRST` vs `NULLS LAST`) can still slip through — mitigated by running identical reconciliation assertions on both engines during Sprint 5 validation.

## Revisit Triggers

- Revisit if a second cloud warehouse (e.g., Snowflake) is added post-MVP.
- Revisit DuckDB proxy cost formula if Sprint 5 BigQuery dry-run scans diverge materially from local estimates.
