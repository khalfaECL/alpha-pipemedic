# PipeMedic — Session Progress Log

## Checkpoint: Sprint 3 Complete ("The Proof") — Verified Locally & CI Ready

**Date:** 2026-12-28  
**Active Branch:** `feat/sprint-3-evals-and-otel`

### Done — Sprint 3 ("The Proof")
- [x] Installed `otel` extra (`opentelemetry-sdk 1.46.2`, `opentelemetry-semantic-conventions 0.67b2`, `langfuse 5.3.0`)
- [x] Built [src/pipemedic/observability/otel_genai.py](../src/pipemedic/observability/otel_genai.py):
  - `JsonlSpanExporter` writing deterministic spans (`gen_ai.operation.name`, `gen_ai.system`, `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `invoke_agent`, `execute_tool`)
  - Optional `Langfuse` OTLP HTTP exporter enabled automatically only when `LANGFUSE_PUBLIC_KEY` + `LANGFUSE_SECRET_KEY` are set
- [x] Built [chaos/eval_runner.py](../chaos/eval_runner.py) and wired `pipemedic eval --fail-on-gate` in [src/pipemedic/cli.py](../src/pipemedic/cli.py):
  - Runs all **12 scenarios (`C01`–`C12`)** against isolated temp DuckDB databases
  - Verifies exact root cause, AST/path/cost gates, `ESCALATE` trap refusal, `C08` alert-storm dedup, and **zero sentinel PII leaks** across both LLM payloads and exported OTel JSONL spans
  - Emits `chaos/results/eval_report.json`, `chaos/results/eval_report.md`, and `chaos/results/otel_genai_traces.jsonl`
- [x] Added [.github/workflows/ci.yml](../.github/workflows/ci.yml): `ruff` → `mypy --strict` → `pytest` → DuckDB `dbt build` + `OpenLineage` → `pipemedic eval --fail-on-gate`
- [x] Added [tests/test_sprint3_evals.py](../tests/test_sprint3_evals.py)
- [x] Verification results:
  - `ruff check src chaos tests`: `All checks passed!`
  - `mypy --strict`: `Success: no issues found in 24 source files`
  - `pytest -v`: **`20 passed in 21.56s`** (Sprints 1–3)
  - `pipemedic eval --fail-on-gate`: **`gate=PASS`** (`diag=100.0%`, `fix=100.0%`, `false_fix=0.0%`, `p95=1.156s`, `cost=$0.0035`, `pii_leaks=0`, `dedup_ok=True`)

### Honest Engineering Note
- The CI regression benchmark uses the deterministic **`ReplayLLMAdapter`** (with `run_staging_build=False` for speed during CI orchestration checks). It deterministically proves guardrail enforcement, lineage correlation, dedup, zero-PII redaction, OTel GenAI tracing, and KPI gating at `$0.00`. Measuring live LLM reasoning accuracy and per-scenario staging `dbt build` verification will be done when plugging in a real API key.

### Next Step: Sprint 4 — "The Cockpit" (or Live LLM Adapter)
1. Commit & push `feat/sprint-3-evals-and-otel`, open PR & merge into `main` (watch GitHub Actions CI run green!).
2. Create branch `feat/sprint-4-cockpit-ui`.
3. Build a thin operator dashboard under `ui/` wrapping the working backend (inject fault `C01`–`C12` → inspect lineage & redacted evidence → view SQL diff & cost estimate → approve/reject PR at `interrupt()`).
4. Sprint 5 ("Production Cloud"): `Terraform` GCP (`BigQuery`, `Cloud Run`, `Pub/Sub`, `Secret Manager`, least-privilege IAM), `BigQueryAdapter`, architecture diagram, demo video, and pitch deck.
