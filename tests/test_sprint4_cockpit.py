"""Sprint 4 verification: Cockpit API, HITL interrupt/resume, traps, and zero-PII responses."""
from __future__ import annotations

from pathlib import Path

from starlette.testclient import TestClient
from ui.app import create_app

from pipemedic.data_gen import SENTINEL_EMAILS, SENTINEL_IBANS

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_cockpit_health_ui_and_scenarios() -> None:
    client = TestClient(create_app(repo_root=REPO_ROOT))
    assert client.get("/api/health").json()["status"] == "ok"
    html = client.get("/")
    assert html.status_code == 200
    assert "PipeMedic Cockpit" in html.text
    scenarios = client.get("/api/scenarios").json()["scenarios"]
    assert len(scenarios) == 12


def test_cockpit_hitl_approve_and_reject_flow() -> None:
    client = TestClient(create_app(repo_root=REPO_ROOT))

    # Run C01 -> pauses at HITL interrupt()
    r1 = client.post("/api/run", json={"scenario_id": "C01"}).json()
    assert r1["status"] == "AWAITING_APPROVAL"
    assert r1["paused"] is True
    assert r1["proposed_sql"]

    # Approve -> resumes to PR_READY
    done = client.post("/api/decide", json={"thread_id": r1["thread_id"], "approved": True}).json()
    assert done["status"] == "PR_READY"
    assert done["pr_packet"]["auto_merge"] is False
    assert done["pr_packet"]["branch"].startswith("pipemedic/")

    # Run C01 again and reject -> resumes to ESCALATED
    r2 = client.post("/api/run", json={"scenario_id": "C01"}).json()
    rej = client.post("/api/decide", json={"thread_id": r2["thread_id"], "approved": False}).json()
    assert rej["status"] == "ESCALATED"
    assert rej["escalate_packet"]["code_patch_created"] is False


def test_cockpit_escalate_trap_c12_leaks_zero_pii() -> None:
    client = TestClient(create_app(repo_root=REPO_ROOT))
    res = client.post("/api/run", json={"scenario_id": "C12"})
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ESCALATED"
    assert data["paused"] is False
    assert data["escalate_packet"]["code_patch_created"] is False
    blob = res.text
    for sentinel in [*SENTINEL_EMAILS, *SENTINEL_IBANS]:
        assert sentinel not in blob


def test_cockpit_traces_and_unknown_scenario() -> None:
    client = TestClient(create_app(repo_root=REPO_ROOT))
    assert client.post("/api/run", json={"scenario_id": "NOPE"}).status_code == 404
    client.post("/api/run", json={"scenario_id": "C09"})
    traces = client.get("/api/traces").json()["traces"]
    assert len(traces) >= 1
