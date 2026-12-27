# PipeMedic — System Architecture

> **Status:** Sprint 0 Baseline (aligned with [PRD](prd.md) and [ADR-001](adr/001-odcs-data-contracts.md)–[ADR-004](adr/004-dual-engine-duckdb-bigquery.md))

## 1. Runtime Data Flow & Trust Boundaries

The core architectural invariant separates **untrusted inputs & probabilistic reasoning** from **deterministic detection, isolation, and gating**.

```mermaid
flowchart TB
    subgraph SRC["Upstream Sources (Synthetic ERP / CRM / App)"]
        ERP["erp_invoices, erp_fx_rates"]
        CRM["crm_accounts, crm_deals"]
        APP["orders, order_items"]
    end

    subgraph WH["Analytical Warehouse (DuckDB Local / BigQuery Prod)"]
        RAW["raw"] --> STG["stg_*"] --> INT["int_*"] --> MART["fct_revenue / dim_accounts / mart_exec_kpis"]
    end

    SRC --> RAW
    RAW --> ODCS["datacontract-cli (ODCS v3.2.0)"]
    MART --> DBT["dbt build / test + Reconciliation SQL"]
    ODCS --> TRIG["Normalized Incident Payload (JSON)"]
    DBT --> TRIG

    subgraph RO["Read-Only Investigation MCP (No Write IAM)"]
        OL["OpenLineage JSONL / Marquez"]
        MAN["dbt manifest.json + sqlglot col lineage"]
        PII["PII Redaction & Untrusted-Data Wrapper"]
    end

    TRIG --> GRAPH["LangGraph Orchestrator (SQLite / Postgres Checkpoint)"]
    GRAPH <--> RO
    WH -->|"Schema & aggregates only"| PII

    subgraph SBX["Sandbox / Action MCP (No Prod Creds, No Merge Rights)"]
        AST["sqlglot AST Allowlist & Path Lock"]
        STGBUILD["Isolated Staging dbt build"]
        COST["Cost Gate (DuckDB Proxy / BQ --dry_run EUR)"]
        GIT["Git Branch & PR Creator (pipemedic/id)"]
    end

    GRAPH -->|"Candidate SQL diff (max_attempts = 2)"| AST
    AST -->|"Pass"| STGBUILD --> COST
    COST -->|"Pass"| GIT --> HITL["LangGraph interrupt() -> Human PR Review"]
    AST -->|"Block"| ESC["ESCALATE Evidence Packet"]
    COST -->|"Breach / Cap Hit"| ESC
    GRAPH -->|"Ambiguous / Unsafe"| ESC
```

### Hard Trust Boundaries

| Boundary | Allowed to Cross | Strictly Blocked |
|---|---|---|
| **Warehouse → Read-Only MCP → LLM** | Schemas, ODCS `classification` tags, null/distinct rates, min/max aggregates, redacted/truncated samples | Raw `restricted` PII (emails, IBANs, names, addresses), unbounded row dumps |
| **LLM → Sandbox MCP** | Structured patch proposal targeting `data_platform/models/**/*.sql` only | `DROP`/`DELETE`/`MERGE`/`TRUNCATE`, multi-statement SQL, edits to `raw/`, `contracts/`, `tests/`, `schema.yml` |
| **Sandbox MCP → Git / Warehouse** | Isolated staging schema/dataset writes; push to `pipemedic/<incident_id>` branch + open PR | Writes to production tables, pushes to `main`, auto-merge |

## 2. Dual-Engine Ports & Adapters (Hexagonal Layout)

```mermaid
flowchart LR
    CORE["PipeMedic Core (LangGraph + Guardrails + Observability)"]
    CORE --> WP["WarehouseAdapter Protocol"]
    CORE --> LP["LLMAdapter Protocol"]
    CORE --> OT["OTel GenAI Tracer (gen_ai.* spans)"]

    WP --> DUCK["DuckDBAdapter (Local Zero-Cost CI)"]
    WP --> BQ["BigQueryAdapter (GCP Sprint 5 + --dry_run)"]

    LP --> MOCK["Deterministic Replay / Mock LLM (CI)"]
    LP --> LIVE["Live Provider API (Configurable)"]

    OT --> LF["Langfuse / JSONL Trace Sink"]
```

## 3. Component Responsibilities

| Module Path | Responsibility | Key Standards / Tools |
|---|---|---|
| `contracts/` | Source-boundary data contracts & PII tags | `ODCS v3.2.0`, `datacontract-cli` |
| `data_platform/` | Medallion SQL models, dbt tests, reconciliation SQL | `dbt Core` (Apache-2.0), ANSI macros |
| `src/pipemedic/adapters/` | Engine & LLM provider interfaces + local/cloud impls | `DuckDB`, `BigQuery`, `pydantic` v2 |
| `src/pipemedic/guardrails/` | `sqlglot` AST allowlist, path lock, PII redactor, budgets | `sqlglot`, OWASP LLM01/MCP06 controls |
| `src/pipemedic/mcp_servers/` | Physically separated Read-Only & Sandbox MCP servers | `MCP` (Model Context Protocol) |
| `src/pipemedic/graph/` | Bounded `LangGraph` workflow, dedup, `interrupt()` | `LangGraph`, SQLite/Postgres checkpointer |
| `src/pipemedic/observability/` | Traces, token/cost accounting, latency spans | `OpenTelemetry GenAI` → `Langfuse` |
| `chaos/` | Deterministic fault injector & 12-scenario eval runner | `chaos_matrix.md`, KPI regression gate |
| `infra/terraform/` | Cloud Run, BigQuery, Pub/Sub, Secret Manager, IAM | `Terraform` (Sprint 5 only) |
| `ui/` | Thin operator dashboard (inject → lineage → PR) | Sprint 4 only (after core proof) |
