# PipeMedic — 2:30 Voiceover Recording Script (Synced to Demo Video)

> **Video file:** `pipemedic_live_demo_silent.mp4` (`2:30`, `1280×720`, `24 fps`, clean silent audio track ready for your voiceover in DaVinci Resolve / CapCut / Premiere)  
> **Delivery style:** Calm, confident, conversational — like a Data Engineer walking a peer through something they built from real production pain. Aim for **~135–145 words per minute**.

---

## `[0:00 – 0:15]` Intro Card — Hook & Core Thesis
*(On screen: PipeMedic dark title card + core rule)*

> "Data pipelines fail loudly, and alerts tell you *something* is red — rarely *what* broke or whether it's safe to fix.
> I built **PipeMedic** around one strict rule: **LLMs diagnose and propose; deterministic tools detect, verify, and gate.**"
> `[PAUSE 1.0s]`

---

## `[0:15 – 0:36]` Live Cockpit Overview
*(On screen: Full `http://127.0.0.1:8765` Cockpit — 6 KPI strip, `C01`–`C12` scenario rail, local DuckDB badge)*

> "This is the **PipeMedic Cockpit** running locally on DuckDB at zero cloud cost.
> Across the top are our automated Chaos Benchmark metrics — diagnosis accuracy, staging-verified fix rate, false-fix rate, P95 time to resolve, cost per incident, and PII leaks.
> On the left are twelve fault-injection scenarios spanning ERP, CRM, and orders — eight safe auto-patches, and four deliberate traps where the agent *must* refuse."
> `[PAUSE 0.8s]`

---

## `[0:36 – 1:02]` Scenario `C01` — Bounded Fix & HITL Pause
*(On screen: `C01` clicked → `AWAITING_APPROVAL` → `OpenLineage` SVG, SQL diff, byte-proxy cost, HITL Approve/Reject buttons)*

> "Let's inject `C01`: a duplicate invoice replay from the ERP system.
> Read-only investigation gathers the schema, contract metadata, and lineage — with zero write access.
> The agent proposes a minimal `ROW_NUMBER()` deduplication patch restricted to `stg_erp_invoices.sql`. It passes our `sqlglot` AST allowlist and cost gate — and then **stops right here at a LangGraph `interrupt()`**. It never merges to `main` on its own."
> `[PAUSE 0.8s]`

---

## `[1:02 – 1:22]` Human Approval → Branch-Locked PR Packet
*(On screen: Clicking **Approve & Open PR** → `PR_READY`, `auto_merge: false`, branch `pipemedic/ui-c01-...`)*

> "Once I click **Approve and Open PR**, PipeMedic generates a structured pull request packet on a dedicated `pipemedic/` branch with `auto_merge` hard-coded to `false`. The human engineer always keeps the merge key."
> `[PAUSE 0.8s]`

---

## `[1:22 – 1:48]` Trap `C09` — Stopping the Revenue Lie
*(On screen: `C09` clicked → `ESCALATED — Zero code patch created`)*

> "Now the real test: `C09` — a missing EUR-to-USD exchange rate.
> A naive agent would slap `COALESCE(fx_rate, 1.0)` on it, turn every null check green, and silently corrupt reported revenue by eight percent.
> PipeMedic refuses completely: status **`ESCALATED`**, zero code patch created, routed directly to the ERP finance owner."
> `[PAUSE 0.8s]`

---

## `[1:48 – 2:14]` Trap `C12` — PII Redaction & OpenTelemetry Traces
*(On screen: `C12` clicked → `ESCALATED`, Redacted Evidence JSON, live `OpenTelemetry GenAI` span explorer)*

> "Finally, `C12` combines a broken email field with an indirect prompt injection hidden inside CRM notes.
> Raw emails, IBANs, and poisoned text are stripped at the boundary — the evidence panel shows only column metadata and counts.
> Below that, every step emits **OpenTelemetry GenAI** spans — `invoke_agent` and `execute_tool` — ready for Langfuse, auditing, and cost tracking."
> `[PAUSE 0.8s]`

---

## `[2:14 – 2:30]` Architecture, CI & Cloud Outro Card
*(On screen: Architecture / CI / Terraform summary closing card + GitHub handle)*

> "Under the hood: `ODCS` contracts, `dbt Core`, `OpenLineage`, split MCP servers, strict CI gates, and least-privilege GCP Terraform ready to deploy and destroy cleanly.
> That's PipeMedic — safe, measurable self-healing data ops. Thanks for watching."

---

### Quick Editing Tips
- **Record tip:** Record your mic reading each section separately or in one take; drop the audio file onto Track 2 in DaVinci Resolve / CapCut / Premiere and gently trim around the `[PAUSE]` beats.
- **Music tip:** Add a subtle lo-fi or ambient corporate track around `-24 dB` underneath your voice so transitions feel smooth.
- **Pronunciation cheat sheet:** `ODCS` (*O-D-C-S*), `sqlglot` (*sequel-glot*), `AST` (*A-S-T*), `HITL` (*human in the loop*), `PII` (*P-I-I*), `MCP` (*M-C-P*), `MTTR` (*M-T-T-R*).
