# PipeMedic — Session Progress Log

## Checkpoint: Sprints 0–5 Complete — Flagship v1 Ready (Cloud Billing Still OFF)

**Date:** 2026-12-28  
**Active Branch:** `feat/sprint-5-cloud-and-launch`

### Full Roadmap Completion Summary
- [x] **Sprint 0 ("Foundation"):** PR `#1` — `README.md` (with verified research foundations), `docs/prd.md`, `docs/adr/001`–`004`, `docs/chaos_matrix.md` (12 scenarios), `docs/architecture.md`, `pyproject.toml`
- [x] **Sprint 1 ("The Patient"):** PR `#2` — deterministic ERP/CRM/Orders generator, `DuckDB` loader, 6/6 live `ODCS v3.2.0` contracts, `dbt Core 1.12.8` Medallion (`44/44`), JSONL `OpenLineage` + `sqlglot` column lineage, Fault Injector (`C01`–`C12`)
- [x] **Sprint 2 ("The Brain & Hands"):** PR `#3` — `sqlglot` AST allowlist, immutable path lock, ODCS PII redactor + prompt-injection wrapper, fail-closed budgets, `DuckDBAdapter` + `ReplayLLMAdapter`, split `mcp v2` `MCPServer`s, bounded `LangGraph` HITL `interrupt()` + alert-storm dedup
- [x] **Sprint 3 ("The Proof"):** PR `#4` — `OpenTelemetry GenAI` (`invoke_agent`, `execute_tool`, `gen_ai.*` → JSONL / optional `Langfuse`), automated 12-scenario Chaos Benchmark (`pipemedic eval --fail-on-gate`), `.github/workflows/ci.yml`
- [x] **Sprint 4 ("The Cockpit"):** PR `#5` — `Starlette` + `uvicorn` operator dashboard (`pipemedic cockpit`), inline SVG lineage DAG, SQL diff + cost gate, live KPI strip, real HITL Approve/Reject controls, OTel span explorer
- [x] **Sprint 5 ("Production Cloud"):**
  - [src/pipemedic/adapters/bigquery_adapter.py](../src/pipemedic/adapters/bigquery_adapter.py) (`--dry_run` exact bytes/€ check, EU default, lazy SDK import so CI stays credential-free)
  - [Dockerfile](../Dockerfile) (multi-stage lean Python `3.12` + `uv`, non-root `USER pipemedic`, Cloud Run `${PORT}`) + [.dockerignore](../.dockerignore)
  - [infra/terraform/](../infra/terraform/) (`versions.tf`, `variables.tf`, `main.tf`, `outputs.tf`, `terraform.tfvars.example`): 3 isolated EU BigQuery datasets (`raw`, `staging`, `mart`), Pub/Sub + DLQ, Secret Manager, Cloud Run v2 scale-to-zero, and 3 least-privilege service accounts (`readonly`, `sandbox`, `runner`)
  - [Makefile](../Makefile) (`lint`, `typecheck`, `test`, `eval`, `cockpit`, `tf-init`, `tf-plan`, `tf-apply`, **`destroy`**)
  - [tests/test_sprint5_cloud.py](../tests/test_sprint5_cloud.py)

### Verification Status
- `ruff check src chaos ui tests`: **`All checks passed!`**
- `mypy` (`strict = true`): **`0` errors across `25` source files**
- `pytest -v`: **`28 passed in 17.98s`** (Sprints 1–5)
- `pipemedic eval --fail-on-gate`: **`gate=PASS`** (CI replay mode: `diag=100%`, `fix=100%`, `false_fix=0%`, `pii_leaks=0`, `dedup_ok=True`)
- **Cloud cost spent so far:** **`$0.00`** (GCP billing remains **OFF**)

### Post-v1 Added: Multi-Provider Live `LLMAdapter` (`feat/live-llm-adapter`)
- [x] Added [src/pipemedic/adapters/live_llm_adapter.py](../src/pipemedic/adapters/live_llm_adapter.py) (zero new dependencies via `httpx`): supports `anthropic`, `openai`, `ollama` (local free), and `gemini`
- [x] Strips `scenario_id` from evidence sent to live providers, validates structured `LLMDecision` JSON via Pydantic v2, fails closed to `ESCALATE` on malformed JSON or HTTP errors, tracks real token/cost usage into `OpenTelemetry GenAI` spans
- [x] Wired `--llm-provider`, `--model`, and `--base-url` into `pipemedic eval` ([src/pipemedic/cli.py](../src/pipemedic/cli.py), [chaos/eval_runner.py](../chaos/eval_runner.py))
- [x] Added [tests/test_live_llm_adapter.py](../tests/test_live_llm_adapter.py) (`httpx.MockTransport`, zero API spend) — total **`33/33 pytest`**, `mypy --strict` (`26` files), `ruff` green

### Post-v1 Optional Enhancements (Only When You Want to Deploy or Present)
1. Merge `feat/sprint-5-cloud-and-launch` → `main` via Pull Request.
2. **Optional live cloud demo:** Install `terraform` CLI, enable GCP billing temporarily, copy `infra/terraform/terraform.tfvars.example` → `terraform.tfvars`, build/push container, run `make tf-apply`, record a 2–3 min demo video, then run **`make destroy`** immediately.
3. **Optional live LLM eval:** Add a live API provider implementation of `LLMAdapter` and run `pipemedic eval` to compare real model scores against the CI replay baseline.
4. **Portfolio polish:** Rewrite [docs/prd.md](prd.md) sections in your own words if submitting publicly, and link the repo + short demo clip in your Paris Data Engineer CDI CV.
