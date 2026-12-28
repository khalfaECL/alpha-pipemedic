"""Typed runtime settings for PipeMedic (zero-cost DuckDB defaults)."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def find_repo_root() -> Path:
    """Resolve repository root reliably regardless of working directory."""
    here = Path(__file__).resolve()
    for candidate in (here.parent, *here.parents):
        if (candidate / "pyproject.toml").exists():
            return candidate
    return Path.cwd()


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables or defaults."""

    model_config = SettingsConfigDict(env_prefix="PIPEMEDIC_", env_file=".env", extra="ignore")

    repo_root: Path = Field(default_factory=find_repo_root)
    engine: Literal["duckdb", "bigquery"] = "duckdb"
    duckdb_path: Path | None = None
    data_dir: Path | None = None
    openlineage_dir: Path | None = None

    # Safety budgets (ADR-003)
    max_attempts: int = 2
    max_llm_cost_usd: float = 0.25
    timeout_seconds: int = 90
    max_bq_scan_bytes: int = 1_000_000_000  # 1 GB

    def resolved_duckdb_path(self) -> Path:
        return self.duckdb_path or (self.repo_root / "data_platform" / "pipemedic.duckdb")

    def resolved_data_dir(self) -> Path:
        return self.data_dir or (self.repo_root / "data_platform" / "generated_raw")

    def resolved_openlineage_dir(self) -> Path:
        return self.openlineage_dir or (self.repo_root / "chaos" / "results" / "openlineage")
