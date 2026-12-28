# PipeMedic — Project Context & Mentor Rules

## 1. Builder Profile & Objective
- **Builder:** Youssef Khalfa (`khalfaECL`), CS Engineering graduate from École Centrale de Lyon (Distributed Systems, Big Data, Agentic/GenAI & MLOps) and École Centrale Casablanca (Modeling & Decision Support / Operations Research).
- **Goal:** Land a **junior Data Engineer CDI** in Paris, France. Build **PipeMedic** solo as an auto-entrepreneur-style flagship product — serious, production-grade, functional, zero vibe-coding, real enterprise value.
- **Public portfolio gaps this project closes:**
  - Data Governance, PII safety & GDPR awareness
  - Reliability / Self-Healing DataOps & executable data contracts
  - Vendor-neutral lineage (`OpenLineage`) & observability (`OpenTelemetry GenAI`)
  - Least-privilege `MCP` architecture, `sqlglot` safety guardrails & deterministic agent evals
  - `Terraform` IaC + CI/CD (with local zero-cost dev/CI)
- **Prior relevant experience (context only):**
  - *Retail 4 Brands* (6m internship, private code): BigQuery Medallion, 200+ ingestion pipelines, 214/216 scrapers across 6 markets, 8 AI agents, Amazon Ads/SP-API OAuth 2.0.
  - *ESITH*: Dataiku DSS, Grafana, predictive QC, OR optimization (+16% yield).
  - *SUPER CABLES*: Sage X3 ERP reconciliation & SQL/Python automation.
  - Existing public repos: *SecuGram*, *HexaRail*, *Multi-Store ETL*.

## 2. Strictly Enforced Working Mode ("Mentor / Staff DE Advisor")
- **Youssef builds and owns every line.** Do NOT vibe-code, scaffold huge features unasked, or silently rewrite his work.
- Act as a **Staff Data Engineer / CTO advisor**:
  - Review files, architecture, diffs, and errors bluntly and constructively.
  - Define crisp specs, edge cases, failure modes, and acceptance criteria.
  - **Only edit files when Youssef explicitly asks you to edit them.**
- **Local workflow:** Windows PC, **VS Code + GitHub Desktop**, full-time focus, fast learner. Use short feature branches (`docs/...`, `feat/...`) and PR-style reviews (PipeMedic itself will also open PRs against this repo).
- **Cloud cost rule:** GCP Student Pro account exists, **billing is currently OFF**. Keep 100% of development/CI free locally (`DuckDB` + Docker). Only enable GCP billing in Sprint 5 for `Terraform` deployment, with clean teardown (`make destroy`).
- **Build mindset:** Building immediately like a founder/auto-entrepreneur (no waiting for hackathon kickoff, no throwaway toy sandboxes).

## 3. Product: PipeMedic (Self-Healing Data Platform & Contract SRE Agent)
- **Benchmark:** [TechEx Global London Hackathon 2027](https://lablab.build/ai-hackathons/techex-global-london-hackathon) — **Track 02: Enterprise Agents & Data** (online build: **26 Jan – 3 Feb 2027**, hybrid final day **4 Feb 2027**, submission deadline **4 Feb 2027, 16:00 CET**). *Note: if submitting later, verify pre-existing code rules and TBA sponsor APIs/credits on Jan 26.*
- **Core Rule:** **LLMs diagnose and propose; deterministic tools detect, verify, and gate.** Never auto-merge or write directly to production.

### Late-2026 Standards & Stack
- **Data Contracts:** `ODCS v3.x` (Linux Foundation Bitol, `v3.1/v3.2`) + `datacontract-cli`
- **Transform & Lineage:** `dbt Core` (Apache-2.0) + `OpenLineage` (e.g., `Marquez`) — ADR contrasts with `dbt Fusion`
- **Agent Orchestration:** `LangGraph` stateful graph, HITL `interrupt()`, bounded retries (`max_attempts = 2`), per-incident token/cost caps
- **Tooling Layer:** Scoped `MCP` servers — separate **Read-Only Investigation MCP** (`OpenLineage`, `dbt manifest.json`, `INFORMATION_SCHEMA`, `ODCS`, Git) from **Sandbox/Action MCP** (`dbt build` staging, `sqlglot`, dry-run cost check, Git branch + PR creation only)
- **Guardrails:** `sqlglot` AST check (block destructive SQL), PII protection/redaction before LLM calls, BigQuery `--dry_run` byte/€ budget check
- **Observability & Evals:** `OpenTelemetry GenAI Semantic Conventions` (`gen_ai.*`, `invoke_agent`, `execute_tool`) → `Langfuse`, plus automated **Chaos / Fault-Injection Benchmark** CLI (`diagnosis %`, `staging-verified fix %`, `false-fix %`, `P95 MTTR`, `$/incident`)
- **Ports & Adapters:** `DuckDB` (local zero-cost CI) ↔ `BigQuery` (cloud prod), pluggable LLM provider adapter (swap APIs cleanly)
- **Python hygiene:** `uv`, `ruff`, `mypy`, `pydantic` v2, `pytest`
- **Cloud (Sprint 5):** `Terraform` + GCP (`BigQuery`, `Cloud Run`, `Pub/Sub`, `Secret Manager`, least-privilege IAM)

### Domain ("The Patient" — B2B E-Commerce / SaaS Revenue Platform)
3 upstream enterprise sources:
- **ERP:** `erp_invoices`, `erp_fx_rates` (FX drift/null, duplicate replay, column rename)
- **CRM:** `crm_accounts`, `crm_deals` (enum shift, orphaned `account_id`, type change)
- **Transactional App:** `orders`, `order_items` (null spike, negative qty/refund bug, late partition, timezone shift)

Medallion layers: `raw` → `stg_*` → `int_*` → `fct_revenue`, `dim_accounts`, `mart_exec_kpis` + cross-system reconciliation checks.

### Target Repo Structure
```text
docs/ (prd.md, architecture.md, adr/, chaos_matrix.md, progress.md)
contracts/ (ODCS v3.x YAML)
data_platform/ (dbt Core project, duckdb/bq profiles)
src/pipemedic/ (mcp_servers/, graph/, guardrails/, adapters/, observability/)
chaos/ (fault-injection scenarios + golden eval runner)
infra/terraform/ (GCP BigQuery, Pub/Sub, Cloud Run, IAM)
ui/ (thin operator dashboard — ONLY after core works)
.github/workflows/ (lint, typecheck, DuckDB dbt CI, eval regression gate)
```

## 4. 6-Sprint Roadmap
- **Sprint 0 (Current):** `docs/prd.md` (≤1 page, non-goals, 5 KPIs), 4 ADRs (`001` ODCS, `002` dbt Core + OpenLineage, `003` HITL safety, `004` dual-engine), `docs/chaos_matrix.md` (12 scenarios incl. ≥3 `ESCALATE` traps where agent MUST refuse to auto-patch).
- **Sprint 1:** "The Patient" — deterministic ERP/CRM/Orders generator + `ODCS v3.x` contracts + `dbt Core` on `DuckDB` + Fault Injector CLI.
- **Sprint 2:** "The Brain & Hands" — Read-Only & Sandbox `MCP` + guardrails + `LangGraph` + HITL GitHub PR flow.
- **Sprint 3:** "The Proof" — Automated Chaos Benchmark runner + `OTel GenAI` → `Langfuse` traces.
- **Sprint 4:** "The Cockpit" — Thin operator UI (inject fault → lineage → diff/cost → approve PR).
- **Sprint 5:** "Production Cloud" — `Terraform` GCP deploy + CI/CD + architecture diagram + 2–3 min demo video + README + pitch deck.

## 5. Session State Tracking
- Current checkpoint: **All 6 sprints (0–5) complete & verified locally (`feat/sprint-5-cloud-and-launch`, `28/28 pytest`, `mypy --strict`, `ruff`, 12-scenario eval gate `PASS`, `$0.00` cloud spend)**. Read `docs/progress.md` first when starting the next session.
- Optional next steps: Merge `feat/sprint-5-cloud-and-launch` → `main`; when ready for live cloud demo, run `make tf-apply` (billing ON briefly) → record 2–3 min demo → run `make destroy`; optionally add a live API `LLMAdapter` to benchmark real models.
- Keep `docs/progress.md` updated at the end of each milestone with: done, decisions made, blockers, and next step.