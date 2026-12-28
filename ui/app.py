"""Starlette API + static operator UI ('The Cockpit') for PipeMedic (Sprint 4).

Zero new heavy dependencies: uses starlette + uvicorn already installed via mcp.
Wraps real fault injection, DuckDBAdapter, split MCP services, LangGraph HITL
interrupt() resume, Chaos Benchmark evals, and OpenTelemetry GenAI traces.
"""
from __future__ import annotations

import json
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from chaos.eval_runner import run_chaos_benchmark
from chaos.injector import inject_fault, load_scenarios
from langgraph.types import Command
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from pipemedic.adapters.duckdb_adapter import DuckDBAdapter
from pipemedic.adapters.llm_adapter import ReplayLLMAdapter
from pipemedic.config import find_repo_root
from pipemedic.data_gen import generate_patient_data
from pipemedic.graph.workflow import DedupRegistry, build_pipemedic_graph
from pipemedic.mcp_servers import ReadOnlyInvestigationService, SandboxActionService
from pipemedic.models import IncidentTrigger
from pipemedic.observability import configure_genai_tracer, record_agent_run_span
from pipemedic.warehouse import load_raw_csvs_to_duckdb

UI_DIR = Path(__file__).resolve().parent
STATIC_DIR = UI_DIR / "static"


class CockpitRuntime:
    """In-memory session state holding active HITL-paused LangGraph runs."""

    def __init__(self, repo_root: Path | None = None) -> None:
        self.repo_root = repo_root or find_repo_root()
        self.results_dir = self.repo_root / "chaos" / "results"
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.otel_path = self.results_dir / "otel_genai_traces.jsonl"
        self.tracer, _ = configure_genai_tracer(self.otel_path, enable_langfuse_env=True)
        self.sessions: dict[str, dict[str, Any]] = {}
        self.tmp_dir = tempfile.TemporaryDirectory(prefix="pipemedic_cockpit_")
        self.work_root = Path(self.tmp_dir.name)
        self.clean_dir = self.work_root / "clean"
        self.baseline = generate_patient_data(self.clean_dir, seed=42)

    def _serialize_state(
        self,
        thread_id: str,
        scenario_id: str,
        state: dict[str, Any],
    ) -> dict[str, Any]:
        paused = "__interrupt__" in state
        interrupt_payload: dict[str, Any] | None = None
        if paused:
            raw_int = state.get("__interrupt__", [])
            if raw_int and hasattr(raw_int[0], "value"):
                val = raw_int[0].value
                interrupt_payload = val if isinstance(val, dict) else {"message": str(val)}

        return {
            "thread_id": thread_id,
            "scenario_id": scenario_id,
            "status": "AWAITING_APPROVAL" if paused else str(state.get("outcome", "UNKNOWN")),
            "paused": paused,
            "interrupt": interrupt_payload,
            "root_cause_asset": state.get("root_cause_asset", ""),
            "root_cause_column": state.get("root_cause_column", ""),
            "blast_radius": state.get("blast_radius", []),
            "decision_action": state.get("decision_action", ""),
            "reasoning": state.get("reasoning", ""),
            "recommended_owner": state.get("recommended_owner", ""),
            "target_path": state.get("target_path", ""),
            "proposed_sql": state.get("proposed_sql", ""),
            "guardrail_ok": state.get("guardrail_ok"),
            "guardrail_error": state.get("guardrail_error", ""),
            "cost_estimate": state.get("cost_estimate", {}),
            "attempts_used": state.get("attempts_used", 0),
            "llm_cost_usd": state.get("llm_cost_usd", 0.0),
            "tokens_used": state.get("tokens_used", 0),
            "evidence": state.get("evidence", {}),
            "pr_packet": state.get("pr_packet"),
            "escalate_packet": state.get("escalate_packet"),
        }

    def list_scenarios(self) -> list[dict[str, Any]]:
        scenarios = load_scenarios(self.repo_root / "chaos" / "scenarios.yaml")
        return [scenarios[sid].model_dump() for sid in sorted(scenarios)]

    def run_scenario(self, scenario_id: str) -> dict[str, Any]:
        scenarios = load_scenarios(self.repo_root / "chaos" / "scenarios.yaml")
        if scenario_id not in scenarios:
            raise KeyError(f"Unknown scenario: {scenario_id}")
        sc = scenarios[scenario_id]

        run_uid = uuid.uuid4().hex[:8]
        thread_id = f"cockpit-{scenario_id.lower()}-{run_uid}"
        sc_dir = self.work_root / thread_id
        inj_dir = sc_dir / "injected"
        db_path = sc_dir / "patient.duckdb"
        staging_db = sc_dir / "staging.duckdb"

        inject_fault(sc, self.clean_dir, inj_dir)
        load_raw_csvs_to_duckdb(inj_dir, db_path)

        adapter = DuckDBAdapter(
            db_path=db_path,
            staging_db_path=staging_db,
            project_dir=self.repo_root / "data_platform",
            contracts_dir=self.repo_root / "contracts",
        )
        readonly = ReadOnlyInvestigationService(
            warehouse=adapter,
            contracts_dir=self.repo_root / "contracts",
            openlineage_jsonl=self.results_dir / "openlineage" / "events.jsonl",
            manifest_path=self.repo_root / "data_platform" / "target" / "manifest.json",
        )
        sandbox = SandboxActionService(warehouse=adapter, dialect="duckdb")
        llm = ReplayLLMAdapter()
        graph = build_pipemedic_graph(
            readonly, sandbox, llm, dedup=DedupRegistry(), run_staging_build=False
        )

        trigger = IncidentTrigger(
            incident_id=f"ui-{sc.id.lower()}-{run_uid}",
            detected_at=datetime.now(tz=UTC),
            detector="datacontract-cli",
            target_asset=sc.source_layer,
            failing_checks=[sc.detecting_check],
            lineage_run_id=f"ol-ui-{run_uid}",
        )
        cfg: dict[str, Any] = {"configurable": {"thread_id": thread_id}}
        state: dict[str, Any] = graph.invoke(
            {"trigger": trigger, "scenario_id": sc.id}, config=cfg
        )

        self.sessions[thread_id] = {
            "graph": graph,
            "config": cfg,
            "scenario_id": sc.id,
            "incident_id": trigger.incident_id,
        }
        payload = self._serialize_state(thread_id, sc.id, state)

        if not payload["paused"]:
            record_agent_run_span(
                self.tracer,
                incident_id=trigger.incident_id,
                scenario_id=sc.id,
                model_name="replay-ci-v1",
                outcome=payload["status"],
                root_cause_asset=payload["root_cause_asset"],
                root_cause_column=payload["root_cause_column"],
                tokens_used=payload["tokens_used"],
                cost_usd=payload["llm_cost_usd"],
                attempts_used=payload["attempts_used"],
                tool_names=[
                    "get_lineage_root_cause",
                    "get_odcs_contract",
                    "get_redacted_table_stats",
                ],
            )
        return payload

    def decide_hitl(self, thread_id: str, approved: bool) -> dict[str, Any]:
        session = self.sessions.get(thread_id)
        if session is None:
            raise KeyError(f"Unknown session thread_id: {thread_id}")
        graph = session["graph"]
        cfg = session["config"]
        state: dict[str, Any] = graph.invoke(Command(resume={"approved": approved}), config=cfg)
        payload = self._serialize_state(thread_id, session["scenario_id"], state)
        record_agent_run_span(
            self.tracer,
            incident_id=session["incident_id"],
            scenario_id=session["scenario_id"],
            model_name="replay-ci-v1",
            outcome=payload["status"],
            root_cause_asset=payload["root_cause_asset"],
            root_cause_column=payload["root_cause_column"],
            tokens_used=payload["tokens_used"],
            cost_usd=payload["llm_cost_usd"],
            attempts_used=payload["attempts_used"],
            tool_names=[
                "get_lineage_root_cause",
                "validate_sql_patch",
                "estimate_query_cost",
                "prepare_pr_packet" if approved else "emit_escalate",
            ],
        )
        return payload

    def get_eval_report(self) -> dict[str, Any] | None:
        report_path = self.results_dir / "eval_report.json"
        if not report_path.exists():
            return None
        data: dict[str, Any] = json.loads(report_path.read_text(encoding="utf-8"))
        return data

    def get_recent_traces(self, limit: int = 24) -> list[dict[str, Any]]:
        if not self.otel_path.exists():
            return []
        lines = [ln for ln in self.otel_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        return [json.loads(ln) for ln in lines[-limit:]][::-1]


def create_app(repo_root: Path | None = None) -> Starlette:
    """Build the Starlette ASGI app serving the Cockpit UI and REST API."""
    rt = CockpitRuntime(repo_root=repo_root)

    async def index(_: Request) -> Response:
        return FileResponse(STATIC_DIR / "index.html")

    async def api_health(_: Request) -> JSONResponse:
        return JSONResponse({"status": "ok", "engine": "duckdb", "billing": "off"})

    async def api_scenarios(_: Request) -> JSONResponse:
        return JSONResponse({"scenarios": rt.list_scenarios()})

    async def api_run(request: Request) -> JSONResponse:
        body = await request.json()
        sid = str(body.get("scenario_id", "")).strip()
        try:
            payload = rt.run_scenario(sid)
        except KeyError as exc:
            return JSONResponse({"error": str(exc)}, status_code=404)
        return JSONResponse(payload)

    async def api_decide(request: Request) -> JSONResponse:
        body = await request.json()
        thread_id = str(body.get("thread_id", "")).strip()
        approved = bool(body.get("approved", False))
        try:
            payload = rt.decide_hitl(thread_id, approved=approved)
        except KeyError as exc:
            return JSONResponse({"error": str(exc)}, status_code=404)
        return JSONResponse(payload)

    async def api_eval(_: Request) -> JSONResponse:
        rep = rt.get_eval_report()
        if rep is None:
            return JSONResponse({"available": False, "report": None})
        return JSONResponse({"available": True, "report": rep})

    async def api_run_eval(_: Request) -> JSONResponse:
        report = run_chaos_benchmark(rt.repo_root, results_dir=rt.results_dir)
        return JSONResponse({"available": True, "report": report.model_dump()})

    async def api_traces(_: Request) -> JSONResponse:
        return JSONResponse({"traces": rt.get_recent_traces(limit=24)})

    routes = [
        Route("/", index, methods=["GET"]),
        Route("/api/health", api_health, methods=["GET"]),
        Route("/api/scenarios", api_scenarios, methods=["GET"]),
        Route("/api/run", api_run, methods=["POST"]),
        Route("/api/decide", api_decide, methods=["POST"]),
        Route("/api/eval", api_eval, methods=["GET"]),
        Route("/api/eval/run", api_run_eval, methods=["POST"]),
        Route("/api/traces", api_traces, methods=["GET"]),
        Mount("/static", app=StaticFiles(directory=str(STATIC_DIR)), name="static"),
    ]
    return Starlette(debug=False, routes=routes)


app = create_app()
