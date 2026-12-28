"""Immutable path lock guardrail (ADR-003): restricts edits to data_platform/models/*.sql."""
from __future__ import annotations

from pathlib import PurePosixPath

ALLOWED_PREFIX = "data_platform/models/"
FORBIDDEN_SEGMENTS = ("raw", "contracts", "tests", "infra", ".github")


class PathGuardError(PermissionError):
    """Raised when a proposed patch targets a path outside data_platform/models/**/*.sql."""


def validate_patch_path(rel_path: str) -> str:
    """Normalize and validate a repository-relative target file path.

    Blocks directory traversal, absolute paths, non-SQL files, and locked folders
    (`raw/`, `contracts/`, `tests/`, `schema.yml`, `infra/`, `.github/`).
    """
    if not rel_path or not rel_path.strip():
        raise PathGuardError("Patch path is empty.")

    normalized = rel_path.replace("\\", "/").strip()
    if normalized.startswith("/") or (len(normalized) >= 2 and normalized[1] == ":"):
        raise PathGuardError(f"Absolute paths are forbidden: {rel_path}")

    parts = PurePosixPath(normalized).parts
    if ".." in parts:
        raise PathGuardError(f"Directory traversal is forbidden: {rel_path}")

    canonical = PurePosixPath(*parts).as_posix()
    lower_parts = {p.lower() for p in parts}

    for seg in FORBIDDEN_SEGMENTS:
        if seg in lower_parts:
            raise PathGuardError(f"Path touches locked directory '{seg}/': {canonical}")

    if not canonical.startswith(ALLOWED_PREFIX):
        raise PathGuardError(
            f"Patch path must reside under '{ALLOWED_PREFIX}': {canonical}"
        )

    if not canonical.endswith(".sql"):
        raise PathGuardError(
            f"Only .sql model files may be patched (YAML/tests are locked): {canonical}"
        )

    return canonical
