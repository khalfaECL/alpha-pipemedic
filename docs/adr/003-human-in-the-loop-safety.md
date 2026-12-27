# ADR 003: Human-in-the-Loop Safety, Least-Privilege MCP & Guardrails

- **Status:** Accepted
- **Date:** 2026-12-27
- **Deciders:** Youssef Khalfa

## Context

Self-healing data agents fail catastrophically in predictable ways:
1. **Unbounded agency:** Auto-merging broken SQL or holding production write credentials.
2. **Reward hacking / specification gaming:** Editing a test threshold or injecting `COALESCE(fx_rate, 1.0)` so checks turn green while revenue is silently misstated.
3. **Sensitive data leakage (GDPR / PII):** Dumping raw emails, IBANs, or customer names into third-party LLM context windows.
4. **Indirect prompt injection (OWASP LLM01 / MCP06):** Poisoned strings inside upstream CRM/ERP records or error logs steering the agent to run unauthorized actions.
5. **Alert storms & runaway spend:** 10 cascading failures triggering 10 competing PRs and uncontrolled API token retries.

## Decision

Adopt defense-in-depth where **LLMs diagnose and propose; deterministic tools detect, verify, and gate**:

1. **Strict Read-Only vs. Sandbox MCP split:**
   - **Read-Only Investigation MCP:** Exposes `OpenLineage` JSONL/API, `dbt manifest.json`, redacted `INFORMATION_SCHEMA` metadata, `ODCS` contracts, and read-only Git diffs. Zero write credentials, zero warehouse mutations.
   - **Sandbox / Action MCP:** Runs `sqlglot` validation, isolated staging `dbt build`, dry-run cost estimation, and Git branch/PR creation (`pipemedic/<incident_id>` only). Zero access to `main`, zero merge rights, zero production write IAM.
2. **PII & GDPR redaction boundary:**
   - Columns tagged `classification: restricted` in `ODCS` (email, IBAN, address, customer name) are **never** returned as raw values to the LLM.
   - Read-Only MCP returns schemas, null/distinct rates, min/max numeric aggregates, and masked/hashed error samples truncated to safe lengths.
3. **Untrusted-data handling (prompt-injection defense):**
   - All warehouse strings, error messages, and dbt logs are wrapped as untrusted data blocks with hard length limits and control-character stripping. Tool selection is strictly allowlisted per LangGraph node.
4. **`sqlglot` AST allowlist + immutable paths:**
   - Parse every proposed SQL patch into an AST via `sqlglot`. Enforce an **allowlist** (`SELECT`, `WITH`/CTE, safe scalar/window expressions). Reject `DROP`, `TRUNCATE`, `DELETE`, `UPDATE`, `MERGE`, `GRANT`, `CALL`, `CREATE EXTERNAL`, `EXPORT DATA`, and multi-statement payloads.
   - File-path allowlist restricts automated diffs to `data_platform/models/**/*.sql` only. Edits to `raw/`, `contracts/`, `tests/`, `schema.yml`, or reconciliation assertions are **hard-blocked**.
5. **Hard budgets & fail-closed behavior:**
   - `max_attempts = 2` repair iterations per incident.
   - Hard LLM cost cap: `$0.25` per incident (target mean `≤ $0.10`).
   - Hard warehouse scan cap: BigQuery `--dry_run` threshold (`1 GB` / `€0.01` default for sandbox staging checks; configurable).
   - Hard wall-clock timeout: `90 s` per incident locally (`180 s` cloud).
   - **Any breach fails closed to `ESCALATE`** with a structured evidence packet — never a partial patch.
6. **Alert-storm deduplication & idempotency:**
   - Group concurrent failures sharing the same resolved upstream root-cause asset/column and active run window under a deterministic dedup key (`<root_asset>:<root_col>:<date_bucket>`). Enforce at most **one open PR per dedup key**.
7. **HITL `interrupt()` & checkpoint persistence:**
   - Orchestrate the workflow with `LangGraph` and pause before PR publication/approval using `interrupt()`.
   - Persist graph state in **SQLite** locally (`DuckDB` zero-cost dev/CI) and **PostgreSQL / managed store** on Cloud Run (Sprint 5) so container restarts never lose pending approvals.

## Alternatives Considered

- **Single all-in-one MCP server:** Simpler wiring, but violates least privilege and allows an injected prompt during triage to directly invoke write tools.
- **SQL denylist regex:** Trivially bypassed via dialect keywords, comments, or CTE tricks. AST parsing via `sqlglot` is structurally sound.
- **Auto-merge after staging tests pass:** High demo appeal, unacceptable production risk — staging tests cannot capture every semantic accounting invariant (proven by our `COALESCE(fx_rate, 1.0)` false-fix trap).

## Consequences

- **Positive:** Eliminates silent prod writes, GDPR leaks, test-weakening cheats, and PR spam; every safety guarantee is deterministic and unit-testable without calling an LLM.
- **Negative / Risk:** Adds friction for humans (every PR needs review) and increases orchestration boilerplate (two MCP servers + checkpointer + AST validator). Acceptable trade-off for enterprise trustworthiness.

## Revisit Triggers

- Revisit budget thresholds (`$0.25`, `90 s`, `1 GB`) once Sprint 3 Chaos Benchmark produces empirical latency/cost distributions across real model choices.
- If semantic-invariant checks prove insufficient against subtle `AUTO-PATCH` errors, add a dedicated deterministic semantic-diff check comparing row counts and currency totals on staging baselines before opening PRs.
