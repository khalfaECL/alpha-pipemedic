# Multi-stage lean Cloud Run image for PipeMedic Cockpit (Python 3.12 + uv, non-root).
FROM ghcr.io/astral-sh/uv:latest AS uvbin

FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIPEMEDIC_ENGINE=duckdb \
    PORT=8080

COPY --from=uvbin /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
COPY chaos ./chaos
COPY ui ./ui
COPY contracts ./contracts
COPY data_platform ./data_platform

RUN uv sync --frozen --no-dev --extra dbt --extra agent --extra otel \
    && useradd --create-home --shell /bin/sh pipemedic \
    && chown -R pipemedic:pipemedic /app

USER pipemedic
EXPOSE 8080

CMD ["sh", "-c", "uv run --no-sync pipemedic cockpit --host 0.0.0.0 --port ${PORT}"]
