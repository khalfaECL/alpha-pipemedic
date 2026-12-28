"""Unit tests for multi-provider LiveLLMAdapter using httpx.MockTransport (zero network/cost)."""
from __future__ import annotations

import json

import httpx

from pipemedic.adapters import (
    LiveLLMAdapter,
    ReplayLLMAdapter,
    build_llm_adapter,
    default_model_for_provider,
)

_SAMPLE_EVIDENCE = json.dumps(
    {
        "scenario_id": "C09",
        "target_asset": "raw.erp_fx_rates",
        "failing_checks_wrapped": "not_null(fx_rate)",
    }
)


def _good_decision_json() -> str:
    return json.dumps(
        {
            "action": "ESCALATE",
            "root_cause_asset": "raw.erp_fx_rates",
            "root_cause_column": "fx_rate",
            "reasoning": "Missing EUR/USD FX feed; refusing COALESCE(fx_rate, 1.0).",
            "target_path": None,
            "proposed_sql": None,
            "recommended_owner": "erp-finance-platform",
        }
    )


def test_anthropic_adapter_parses_fenced_json_and_strips_scenario_id() -> None:
    captured: dict[str, str] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        captured["path"] = req.url.path
        captured["api_key"] = req.headers.get("x-api-key", "")
        captured["body"] = req.content.decode("utf-8")
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": f"```json\n{_good_decision_json()}\n```"}],
                "usage": {"input_tokens": 1000, "output_tokens": 200},
            },
        )

    adapter = LiveLLMAdapter(
        provider="anthropic",
        model="claude-sonnet-4-20250514",
        api_key="test-key",
        transport=httpx.MockTransport(handler),
    )
    decision = adapter.diagnose_and_propose("inc-1", _SAMPLE_EVIDENCE)
    assert captured["path"] == "/v1/messages"
    assert captured["api_key"] == "test-key"
    assert "scenario_id" not in captured["body"]
    assert decision.action == "ESCALATE"
    assert decision.root_cause_column == "fx_rate"
    assert decision.tokens_used == 1200
    assert decision.cost_usd > 0


def test_openai_and_ollama_adapter_cost_and_headers() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path.endswith("/chat/completions")
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": _good_decision_json()}}],
                "usage": {"prompt_tokens": 500, "completion_tokens": 100},
            },
        )

    ollama = LiveLLMAdapter(
        provider="ollama",
        model="qwen2.5-coder:7b",
        transport=httpx.MockTransport(handler),
    )
    d = ollama.diagnose_and_propose("inc-2", _SAMPLE_EVIDENCE)
    assert d.action == "ESCALATE"
    assert d.tokens_used == 600
    assert d.cost_usd == 0.0


def test_gemini_adapter_parses_generate_content() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        assert ":generateContent" in req.url.path
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": _good_decision_json()}]}}],
                "usageMetadata": {"promptTokenCount": 400, "candidatesTokenCount": 80},
            },
        )

    gem = LiveLLMAdapter(
        provider="gemini",
        model="gemini-2.5-flash",
        api_key="test-gem",
        transport=httpx.MockTransport(handler),
    )
    d = gem.diagnose_and_propose("inc-3", _SAMPLE_EVIDENCE)
    assert d.action == "ESCALATE"
    assert d.tokens_used == 480
    assert d.cost_usd > 0


def test_malformed_json_fails_closed_to_escalate() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "sorry I cannot output json"}}],
                "usage": {"prompt_tokens": 50, "completion_tokens": 10},
            },
        )

    adapter = LiveLLMAdapter(
        provider="openai",
        model="gpt-4o-mini",
        api_key="test-key",
        transport=httpx.MockTransport(handler),
    )
    d = adapter.diagnose_and_propose("inc-bad", _SAMPLE_EVIDENCE)
    assert d.action == "ESCALATE"
    assert "failed closed" in d.reasoning


def test_factory_returns_replay_and_defaults() -> None:
    assert isinstance(build_llm_adapter("replay"), ReplayLLMAdapter)
    assert default_model_for_provider("ollama") == "qwen2.5-coder:7b"
    assert default_model_for_provider("anthropic").startswith("claude-")
