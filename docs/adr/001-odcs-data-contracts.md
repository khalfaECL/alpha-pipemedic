# ADR 001: Executable Data Contracts with ODCS v3.2.0 and `datacontract-cli`

- **Status:** Accepted
- **Date:** 2026-12-27
- **Deciders:** Youssef Khalfa

## Context

PipeMedic needs machine-readable, vendor-neutral agreements for all three upstream sources (`erp_invoices`, `erp_fx_rates`, `crm_accounts`, `crm_deals`, `orders`, `order_items`). Those contracts must define schemas, nullability, enum domains, freshness expectations, PII classifications, and quality checks — and they must run deterministically against both local `DuckDB` (zero-cost CI) and cloud `BigQuery` (Sprint 5).

Using both contract YAML and `dbt` `schema.yml` creates a classic **dual source of truth** risk: engineers edit one file, the other drifts silently, and the agent receives conflicting rules.

## Decision

1. **Adopt Open Data Contract Standard (ODCS) `v3.2.0`** (Linux Foundation Bitol) stored under `contracts/<source>/<table>.odcs.yaml`, executed via `datacontract-cli`.
2. **Strict single-source-of-truth split (zero duplication):**
   - **ODCS (`contracts/*.odcs.yaml`) is canonical** for *source boundary* expectations: physical column names, logical types, nullability, uniqueness, allowed enums, freshness SLAs, ownership metadata, and **PII `classification` tags** (`public`, `internal`, `restricted`).
   - **dbt (`data_platform/models/**/schema.yml` + `tests/`) is canonical** for *transformation logic* and *cross-system reconciliation invariants* (e.g., `orders` total vs. `erp_invoices` total, FX-converted revenue bounds).
   - CI validates every contract against the official ODCS `v3.2.0` JSON schema and asserts zero column drift between `contracts/` and `raw` source declarations.
3. **Immutable during automated repair:** PipeMedic may *read* ODCS files via Read-Only MCP and *propose* a breaking-change note inside an `ESCALATE` packet, but it may **never** edit `contracts/*.odcs.yaml` to turn a red check green.

## Alternatives Considered

- **Custom YAML format:** Zero dependency lock-in, but reinvents schema validation, has no IDE schema autocomplete, and signals weak standards awareness in Data Engineer interviews.
- **dbt-only tests (`schema.yml`):** Simple, but couples source contracts to transformation code, lacks standardized ownership/SLA/PII classification fields, and breaks producer-consumer decoupling when upstream sources change.
- **ODCS `v3.1.0`:** Stable, though `v3.2.0` adds richer `enum` support, AI context metadata, and broader engine coverage.

## Consequences

- **Positive:** Vendor-neutral governance standard; PII classification tags directly drive ADR-003 redaction; deterministic detection works identically in local CI and cloud deployments; strong interview signal.
- **Negative / Risk:** `datacontract-cli` feature parity between `DuckDB` and `BigQuery` must be verified explicitly in Sprint 1 (notably freshness timestamps and custom SQL rules). Any engine-specific check gap will live in a deterministic SQL macro tested on both engines.
- **Operational:** Adding a new upstream table requires one ODCS file before any `stg_*` model can depend on it.

## Revisit Triggers

- If `datacontract-cli` cannot execute a required `ODCS v3.2.0` rule reliably on either `DuckDB` or `BigQuery`, isolate that check as a dbt singular test referenced by contract ID.
- Revisit if Bitol ships an incompatible `v4.x` specification after v1 MVP completion.
