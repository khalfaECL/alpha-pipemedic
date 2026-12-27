# PipeMedic — Product Requirements Document (PRD)

> **Status:** Draft v0.1 (mentor starting scaffold — edit every section in your own words before merging to `main`)  
> **Owner:** Youssef Khalfa  
> **Scope:** v1 MVP (local-first `DuckDB`, GCP `BigQuery` deployment in Sprint 5)

---

## 1. Problem Statement & Target User

**Target user:** On-call Junior/Mid Data or Analytics Engineer on a small data team (5–50 people) running `dbt Core` + a cloud warehouse (`BigQuery` / `DuckDB`) with multiple upstream sources (ERP, CRM, transactional app).

**Problem:** When an upstream schema drifts, FX rates arrive `NULL`, or an ERP replay duplicates invoices, alerts tell the team *that* a check is red — not *which* upstream column broke 10 downstream marts, *what* a safe minimal fix looks like, or *how much* re-running it will cost. Engineers burn 30–90 minutes tracing lineage, checking logs, testing a staging patch, and debating whether the failure is a pipeline bug or a business-logic change.

**Product thesis:** *LLMs diagnose and propose; deterministic tools detect, verify, and gate.* PipeMedic turns a failing contract or dbt check into either a **staging-verified Pull Request** (with diff, lineage impact, and cost estimate) or a **structured `ESCALATE` packet** refusing to guess — leaving merge control strictly with a human.

---

## 2. Core Incident Loop (5 Steps)

1. **Detect (deterministic):** A scheduled check (`datacontract-cli` on `ODCS` or `dbt build`/`dbt test` + reconciliation SQL) fails and emits a normalized incident payload.
2. **Triage & Correlate (read-only MCP):** Group related downstream failures by root-cause candidate using `OpenLineage` + `dbt manifest.json` (1 root cause → 1 incident, not 10 colliding PRs). Inspect schemas, ODCS metadata, and redacted/aggregated stats only — **no raw PII**.
3. **Propose Patch (LLM via bounded `LangGraph`):** Decide `AUTO-PATCH` (safe staging/transform fix) vs. `ESCALATE` (ambiguous business logic, breaking contract change, missing upstream data, or unsafe fix). If `AUTO-PATCH`, propose a minimal diff restricted to `data_platform/models/` SQL only.
4. **Verify & Gate (sandbox MCP + deterministic checks):**
   - `sqlglot` AST allowlist check (reject destructive SQL and forbidden paths like `contracts/`, `tests/`, `raw`).
   - Run `dbt build` on isolated staging (`DuckDB` locally / staging dataset on `BigQuery`).
   - Run cost check (local size/row proxy on `DuckDB`; `--dry_run` byte/€ budget on `BigQuery`).
   - Hard caps: `max_attempts = 2`, token/€ cap, wall-clock timeout → **any breach fails closed to `ESCALATE`**.
5. **HITL PR or Escalate:**
   - **Pass:** Push to `pipemedic/<incident_id>` branch, open a PR with root-cause summary, lineage blast radius, SQL diff, verification output, and cost estimate, then pause at `LangGraph` `interrupt()` for human merge decision.
   - **Refuse / Exhausted:** Open no code patch; emit an `ESCALATE` report containing evidence, why auto-patching was refused, and the recommended human owner (upstream ERP/CRM team, analytics lead, etc.).

### Trigger Payload Contract (v1)

```json
{
  "incident_id": "inc-20261223-erp-fx-001",
  "detected_at": "2026-12-23T09:00:00Z",
  "detector": "datacontract-cli | dbt-test | reconciliation",
  "target_asset": "erp.erp_fx_rates",
  "failing_checks": ["not_null_fx_rate"],
  "lineage_run_id": "ol-run-uuid",
  "environment": "local-duckdb | staging-bq | prod-bq",
  "severity": "P1 | P2 | P3"
}
```

---

## 3. Non-Goals (v1 Explicit Out-of-Scope)

- **No auto-merge** and no direct writes to production warehouse tables or `main` branch.
- **No silent contract/test edits** — PipeMedic cannot weaken `ODCS` rules, dbt tests, or reconciliation thresholds to turn red checks green.
- **No upstream source mutation** (never writes back to ERP, CRM, or transactional app databases).
- **No streaming / Kafka real-time remediation** (batch medallion pipelines only).
- **No multi-tenant SaaS auth, billing, or RBAC** (single-repo flagship architecture).
- **No chat/Slack bot before the CLI + PR loop passes the chaos benchmark.**
- **No full UI before Sprint 4** (operator dashboard is a thin viewer over the working graph).

---

## 4. Success Metrics (5 KPIs)

Measured automatically via the Chaos / Fault-Injection Benchmark (`chaos_matrix.md`, 12 scenarios including ≥3 `ESCALATE` traps):

| KPI | Formula / Definition | v1 Target | Why It Matters |
|---|---|---|---|
| **Diagnosis Accuracy (`%`)** | `correct_root_cause_asset_and_col / total_scenarios` | `≥ 80%` (10/12) | Proves lineage + triage work beyond guessing |
| **Staging-Verified Fix (`%`)** | `auto_patch_passed_staging_and_ast_gate / auto_patch_scenarios` | `≥ 75%` | Measures real end-to-end remediation value |
| **False-Fix / Unsafe Rate (`%`)** | `(escalate_traps_auto_patched + patches_passing_tests_with_wrong_semantics) / total_scenarios` | `= 0%` (hard gate `≤ 8%`) | Catches reward-hacking (e.g., `COALESCE(fx_rate, 1.0)`) |
| **P95 MTTR** | 95th percentile elapsed time from trigger payload to PR opened or `ESCALATE` emitted (excludes human review) | `≤ 90 s` (local DuckDB) | Shows automation beats manual 30–90 min triage |
| **Cost per Incident (`$/incident`)** | Mean LLM API token cost per scenario (incl. retries) | `≤ $0.10` (hard cap `$0.25`) | Proves bounded retries & cost controls work |

---

## 5. Questions to Rewrite in Your Own Words Later

- Does the **target user** match the exact type of Paris DE team you're targeting?
- Pick **one** concrete failure from your *Retail 4 Brands* or *SUPER CABLES* internship and verify Steps 1–5 actually fit it.
- Check whether `≤ 90 s` and `≤ $0.10` match the LLM model you choose in Sprint 2.
- Confirm the `detector` enum matches the exact tools you finalize in ADR-001 (`ODCS`) and ADR-002 (`dbt Core` + `OpenLineage`).
