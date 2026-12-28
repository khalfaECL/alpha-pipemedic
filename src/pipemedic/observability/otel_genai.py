"""OpenTelemetry GenAI Semantic Conventions tracing with JSONL sink & optional Langfuse export."""
from __future__ import annotations

import json
import os
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.trace import Tracer


class JsonlSpanExporter(SpanExporter):
    """Zero-cost deterministic JSONL exporter for CI trace inspection and PII leak audits."""

    def __init__(self, output_path: Path) -> None:
        self.output_path = output_path
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.exported_spans: list[dict[str, Any]] = []

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        with self.output_path.open("a", encoding="utf-8") as fh:
            for span in spans:
                ctx = span.get_span_context()
                record: dict[str, Any] = {
                    "timestamp": datetime.now(tz=UTC).isoformat(),
                    "name": span.name,
                    "trace_id": format(ctx.trace_id, "032x") if ctx else "",
                    "span_id": format(ctx.span_id, "016x") if ctx else "",
                    "attributes": dict(span.attributes or {}),
                    "duration_ms": round(
                        ((span.end_time or 0) - (span.start_time or 0)) / 1_000_000.0, 3
                    ),
                }
                self.exported_spans.append(record)
                fh.write(json.dumps(record, default=str) + "\n")
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        return None


def configure_genai_tracer(
    output_jsonl: Path,
    service_name: str = "pipemedic",
    enable_langfuse_env: bool = True,
) -> tuple[Tracer, JsonlSpanExporter]:
    """Create a TracerProvider emitting OpenTelemetry GenAI semantic attributes to JSONL."""
    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)
    jsonl_exporter = JsonlSpanExporter(output_jsonl)
    provider.add_span_processor(SimpleSpanProcessor(jsonl_exporter))

    # Optional Langfuse OTLP export activates only when credentials are present.
    if (
        enable_langfuse_env
        and os.environ.get("LANGFUSE_PUBLIC_KEY")
        and os.environ.get("LANGFUSE_SECRET_KEY")
    ):
        try:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                OTLPSpanExporter,
            )

            host = os.environ.get("LANGFUSE_HOST", "https://cloud.langfuse.com").rstrip("/")
            provider.add_span_processor(
                SimpleSpanProcessor(OTLPSpanExporter(endpoint=f"{host}/api/public/otel/v1/traces"))
            )
        except Exception:
            # Never fail local CI if optional remote telemetry exporter is unavailable.
            pass

    tracer = provider.get_tracer("pipemedic.observability", "0.1.0")
    return tracer, jsonl_exporter


def record_agent_run_span(
    tracer: Tracer,
    *,
    incident_id: str,
    scenario_id: str,
    model_name: str,
    outcome: str,
    root_cause_asset: str,
    root_cause_column: str,
    tokens_used: int,
    cost_usd: float,
    attempts_used: int,
    tool_names: Sequence[str],
) -> None:
    """Emit OTel GenAI `invoke_agent` parent span with child `execute_tool` spans."""
    with tracer.start_as_current_span("invoke_agent pipemedic") as span:
        span.set_attribute("gen_ai.operation.name", "invoke_agent")
        span.set_attribute("gen_ai.system", "pipemedic")
        span.set_attribute("gen_ai.request.model", model_name)
        span.set_attribute("gen_ai.usage.input_tokens", tokens_used)
        span.set_attribute("gen_ai.usage.output_tokens", 0)
        span.set_attribute("pipemedic.incident_id", incident_id)
        span.set_attribute("pipemedic.scenario_id", scenario_id)
        span.set_attribute("pipemedic.outcome", outcome)
        span.set_attribute("pipemedic.root_cause", f"{root_cause_asset}.{root_cause_column}")
        span.set_attribute("pipemedic.attempts_used", attempts_used)
        span.set_attribute("pipemedic.cost_usd", round(cost_usd, 6))

        for tname in tool_names:
            with tracer.start_as_current_span(f"execute_tool {tname}") as tspan:
                tspan.set_attribute("gen_ai.operation.name", "execute_tool")
                tspan.set_attribute("gen_ai.tool.name", tname)
                tspan.set_attribute("pipemedic.scenario_id", scenario_id)
