# ADR 002: Transformation & Lineage with `dbt Core` and `OpenLineage`

- **Status:** Accepted
- **Date:** 2026-12-27
- **Deciders:** Youssef Khalfa

## Context

To diagnose cascading pipeline incidents accurately, PipeMedic must transform raw ERP, CRM, and App tables through Medallion layers (`raw` → `stg_*` → `int_*` → marts) and emit **machine-readable dependency graphs** at both table and column granularity.

Table-level lineage alone identifies which models failed, but fails to pinpoint exact root causes on **column rename**, **type drift**, or **FX conversion bugs**. Additionally, running heavy JVM/Postgres lineage servers inside every unit test or CI job would slow development and complicate Windows local setup.

## Decision

1. **Use `dbt Core` (Apache-2.0)** for transformations, testing, and artifact generation (`manifest.json`, `run_results.json`, `catalog.json`), keeping full parity across `dbt-duckdb` and `dbt-bigquery`.
2. **Adopt `OpenLineage` (Linux Foundation AI & Data)** as the vendor-neutral runtime lineage standard (`Job`, `Run`, `Dataset`, and `Facets` emitted via `dbt-ol` / OpenLineage integration).
3. **Hybrid column-level lineage strategy:**
   - Emit OpenLineage `columnLineage` facets wherever natively supported.
   - Pair with a **deterministic `sqlglot` AST column-lineage extractor** run against dbt's compiled SQL (`target/compiled/`). This guarantees reliable column-level tracing from `mart_exec_kpis` back to `erp_fx_rates.fx_rate` even when an adapter omits a facet.
4. **Tiered local vs. demo transport:**
   - **Unit tests & CI (default):** Write OpenLineage events to local JSONL files (`file` transport) — zero Docker overhead, deterministic, instant replay.
   - **Local visual demo / Sprint 4 UI (opt-in):** Docker Compose profile running `Marquez` (OpenLineage server + UI) consuming the exact same HTTP events.

## Alternatives Considered

- **`dbt Fusion`:** Faster engine and strong roadmap, but licensing/source-available constraints and evolving open-source adapter/OpenLineage parity make `dbt Core` (Apache-2.0) safer for an open, vendor-neutral portfolio project.
- **`SQLMesh`:** Genuinely compelling — native virtual environments, automatic column-level lineage, and strong semantic diffing. Rejected for v1 solely because `dbt Core` remains the dominant hiring requirement in Paris junior/mid Data Engineering roles and integrates cleanly with `ODCS` + `OpenLineage`.
- **dbt `manifest.json` alone:** Covers static dbt edges, but misses upstream ingestion/contract jobs and fails vendor-neutral lineage goals outside dbt.

## Consequences

- **Positive:** Fully open-source Apache-2.0 stack; deterministic JSONL CI keeps tests fast on Windows; column-level lineage unlocks precise root-cause accuracy and alert-storm collapsing (10 red checks → 1 upstream root cause).
- **Negative / Risk:** Maintaining compiled-SQL `sqlglot` lineage extraction adds a small, testable module inside `src/pipemedic/`. `Marquez` + Postgres consumes notable RAM when enabled locally, so it remains strictly opt-in.

## Revisit Triggers

- If `dbt Core` loses first-class `OpenLineage` or `BigQuery` parity, or if `SQLMesh` becomes dominant in target production stacks.
- If `sqlglot` fails to parse specific dbt macro-generated SQL patterns, add explicit fallback unit tests and document unsupported syntax.
