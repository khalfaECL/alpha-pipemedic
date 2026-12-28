"""Fail-closed retry, token/cost, scan-byte, and wall-clock budget tracker (ADR-003)."""
from __future__ import annotations

import time
from dataclasses import dataclass, field


class BudgetExceededError(RuntimeError):
    """Raised whenever an incident breaches a hard safety budget (fails closed to ESCALATE)."""


@dataclass
class IncidentBudget:
    """Tracks bounded consumption for a single incident remediation run."""

    max_attempts: int = 2
    max_llm_cost_usd: float = 0.25
    timeout_seconds: float = 90.0
    max_scan_bytes: int = 1_000_000_000

    attempts_used: int = 0
    llm_cost_usd: float = 0.0
    tokens_used: int = 0
    started_at: float = field(default_factory=time.monotonic)

    def check_timeout(self) -> None:
        elapsed = time.monotonic() - self.started_at
        if elapsed > self.timeout_seconds:
            raise BudgetExceededError(
                f"Wall-clock timeout exceeded ({elapsed:.1f}s > {self.timeout_seconds:.1f}s)."
            )

    def record_attempt(self) -> None:
        self.check_timeout()
        if self.attempts_used >= self.max_attempts:
            raise BudgetExceededError(
                f"Max repair attempts exceeded ({self.attempts_used}/{self.max_attempts})."
            )
        self.attempts_used += 1

    def record_llm_usage(self, tokens: int, cost_usd: float) -> None:
        self.check_timeout()
        self.tokens_used += tokens
        self.llm_cost_usd += cost_usd
        if self.llm_cost_usd > self.max_llm_cost_usd:
            raise BudgetExceededError(
                f"LLM cost cap exceeded (${self.llm_cost_usd:.4f} > ${self.max_llm_cost_usd:.2f})."
            )

    def check_scan_bytes(self, estimated_bytes: int) -> None:
        if estimated_bytes > self.max_scan_bytes:
            raise BudgetExceededError(
                f"Query scan budget exceeded ({estimated_bytes} > {self.max_scan_bytes} bytes)."
            )

    def elapsed_seconds(self) -> float:
        return round(time.monotonic() - self.started_at, 3)
