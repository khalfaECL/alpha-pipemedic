# PipeMedic — Session Progress Log

## Checkpoint: Sprint 4 Complete ("The Cockpit") — Verified Locally

**Date:** 2026-12-28  
**Active Branch:** `feat/sprint-4-cockpit-ui`

### Done — Sprint 4 ("The Cockpit")
- [x] Built [ui/app.py](../ui/app.py) — thin `Starlette` + `uvicorn` operator API (zero new dependencies; reused packages already locked via `mcp`):
  - `GET /` — serves dark-studio Cockpit UI
  - `GET /api/health` — runtime & engine status (`duckdb`, `billing: off`)
  - `GET /api/scenarios` — serves all 12 machine-readable scenarios (`C01`–`C12`)
  - `POST /api/run` — injects fault into isolated temp `DuckDB`, runs real `LangGraph` + split MCP services, pauses at `interrupt()` for `AUTO-PATCH` scenarios or returns `ESCALATED` for traps
  - `POST /api/decide` — resumes real `LangGraph interrupt()` (`Command(resume={"approved": ...})`) to emit branch-locked PR packet or `ESCALATE` packet
  - `GET /api/eval` & `POST /api/eval/run` — reads/re-runs the 12-scenario Chaos Benchmark scoreboard
  - `GET /api/traces` — displays recent `OpenTelemetry GenAI` spans live
- [x] Built [ui/static/index.html](../ui/static/index.html) — clean dark-studio single-page UI (scenario rail, 6-KPI scoreboard, 6-step pipeline stepper, inline SVG `OpenLineage` blast-radius DAG, proposed SQL diff & cost gate, redacted evidence viewer, HITL Approve/Reject buttons, OTel span explorer)
- [x] Wired `pipemedic cockpit` CLI command in [src/pipemedic/cli.py](../src/pipemedic/cli.py) and added `ui` to wheel packages in [pyproject.toml](../pyproject.toml)
- [x] Added [tests/test_sprint4_cockpit.py](../tests/test_sprint4_cockpit.py) covering UI serving, HITL approve/reject resume, `C12` zero-PII API responses, traces, and `404` unknown scenario
- [x] Updated [.github/workflows/ci.yml](../.github/workflows/ci.yml) to lint `ui/` alongside `src/`, `chaos/`, and `tests/`
- [x] Verification results:
  - `ruff check src chaos ui tests`: `All checks passed!`
  - `mypy --strict`: `Success: no issues found in 24 source files`
  - `pytest -v`: **`24 passed in 13.53s`** (Sprints 1–4)

### Run Locally
```powershell
uv run pipemedic cockpit
# Open http://127.0.0.1:8765
```

### Next Step: Sprint 5 — "Production Cloud" (Final Flagship Milestone)
1. Commit & push `feat/sprint-4-cockpit-ui`, open PR & merge into `main`.
2. Create branch `feat/sprint-5-cloud-and-launch`.
3. Add `BigQueryAdapter` (`--dry_run` bytes/€ check) and optional live `LLMAdapter`.
4. Add `infra/terraform/` for GCP (`BigQuery`, `Cloud Run`, `Pub/Sub`, `Secret Manager`, least-privilege IAM, clean `make destroy` teardown) — keep billing OFF until ready to deploy.
5. Add `Dockerfile` for Cloud Run deployment + final portfolio polish (`README`, architecture diagram, demo video / pitch deck).
