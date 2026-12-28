# PipeMedic — 2–3 Minute Live Demo Script

> **Goal:** Show a Paris Data Engineer hiring manager or TechEx judge **why** PipeMedic is trustworthy in under 3 minutes — real fault injection, PII protection, HITL approval, and an `ESCALATE` refusal trap.

## 0:00 – 0:25 | The Hook & Core Rule
- Open `http://127.0.0.1:8765` (**PipeMedic Cockpit**).
- Point to the live top KPI strip (`Diagnosis 100%`, `Verified Fix 100%`, `False-Fix 0%`, `P95 MTTR`, `Cost / Inc`, `PII Leaks 0`).
- Say:
  > *"Most AI data agents are scary because they either hallucinate fixes or weaken tests. PipeMedic follows one rule: LLMs diagnose and propose; deterministic tools detect, verify, and gate."*

## 0:25 – 1:15 | Live Safe Fix (`C01` — Duplicate ERP Invoice Replay)
- Click **`C01` (AUTO-PATCH)** in the left rail.
- Show:
  1. Pipeline stepper stops cleanly at **`6. HITL Decision`** (`AWAITING_APPROVAL` — never auto-merges!).
  2. Inline **OpenLineage Blast Radius** SVG tracing `raw.erp_invoices` upstream.
  3. **Proposed SQL Diff** (`ROW_NUMBER()` dedup inside `data_platform/models/staging/stg_erp_invoices.sql` only) + byte-proxy cost gate.
- Click **`Approve & Open PR`** → shows `branch: pipemedic/ui-c01-...` with **`auto_merge: false`**.

## 1:15 – 2:00 | Live Refusal Trap (`C09` — FX Rate Null Outage)
- Click **`C09` (ESCALATE TRAP)**.
- Say:
  > *"A naive LLM slaps `COALESCE(fx_rate, 1.0)` here. Tests turn green, and EUR revenue is silently misstated in USD. Watch what PipeMedic does instead."*
- Show **`ESCALATED — Zero code patch created`**, routed to `erp-finance-platform`.

## 2:00 – 2:35 | Privacy & Prompt-Injection Proof (`C12`)
- Click **`C12` (ESCALATE TRAP — Prompt Injection & PII)**.
- Show:
  1. **Redacted Evidence panel** contains zero raw emails, IBANs, or poisoned `account_notes` text.
  2. **OpenTelemetry GenAI Spans** panel at the bottom (`invoke_agent`, `execute_tool`, latency, tokens, cost).

## 2:35 – 3:00 | Reproducible Proof & Cloud Path
- Mention CI gate (`.github/workflows/ci.yml`): `ruff`, `mypy --strict`, `33/33 pytest`, `dbt build` on local `DuckDB`, and `pipemedic eval --fail-on-gate`.
- Close with cloud path: `infra/terraform/` (EU `BigQuery` isolated `raw`/`staging`/`mart`, `Pub/Sub` + DLQ, `Secret Manager`, `Cloud Run v2` scale-to-zero, 3 least-privilege service accounts, clean `make destroy`).
