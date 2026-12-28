"""sqlglot AST allowlist guardrail (ADR-003): SELECT/WITH queries only, zero DDL/DML."""
from __future__ import annotations

import re

import sqlglot
from sqlglot import exp

# Strictly allowlisted top-level statement node types.
ALLOWED_TOP_LEVEL: tuple[type[exp.Expression], ...] = (
    exp.Select,
    exp.Union,
    exp.Subquery,
)

# Explicitly forbidden AST nodes anywhere inside the parsed query tree.
FORBIDDEN_NODES: tuple[type[exp.Expression], ...] = (
    exp.Drop,
    exp.Delete,
    exp.Insert,
    exp.Update,
    exp.Merge,
    exp.Create,
    exp.Alter,
    exp.TruncateTable,
    exp.Command,
    exp.Grant,
    exp.Revoke,
)

# Replace dbt Jinja calls with valid placeholder identifiers before AST parsing.
_JINJA_REF_RE = re.compile(r"\{\{\s*(?:ref|source)\([^}]+\)\s*\}\}")
_JINJA_EXPR_RE = re.compile(r"\{\{[^}]+\}\}")
_JINJA_BLOCK_RE = re.compile(r"\{%[^%]+%\}")


class SqlGuardError(ValueError):
    """Raised when proposed SQL violates the AST allowlist."""


def _preprocess_dbt_sql(sql: str) -> str:
    """Replace dbt Jinja tags with safe SQL identifiers/expressions for AST parsing."""
    cleaned = _JINJA_REF_RE.sub("__dbt_relation__", sql)
    cleaned = _JINJA_BLOCK_RE.sub(" ", cleaned)
    cleaned = _JINJA_EXPR_RE.sub("__dbt_expr__", cleaned)
    return cleaned.strip()


def validate_sql_patch(sql: str, dialect: str = "duckdb") -> list[str]:
    """Validate SQL patch strictly via sqlglot AST allowlist.

    Returns the list of parsed statement types if safe; raises SqlGuardError otherwise.
    """
    if not sql or not sql.strip():
        raise SqlGuardError("Proposed SQL patch is empty.")

    # Quick defense against raw command tokens hidden from partial parsing.
    pre = _preprocess_dbt_sql(sql)
    if re.search(r"\bEXPORT\s+DATA\b", pre, flags=re.IGNORECASE):
        raise SqlGuardError("Forbidden EXPORT DATA directive detected.")

    try:
        statements = [s for s in sqlglot.parse(pre, read=dialect) if s is not None]
    except sqlglot.errors.ParseError as exc:
        raise SqlGuardError(f"SQL failed AST parsing ({dialect}): {exc}") from exc

    if len(statements) != 1:
        raise SqlGuardError(
            f"Expected exactly 1 SQL statement per model patch, got {len(statements)}."
        )

    stmt = statements[0]
    if not isinstance(stmt, ALLOWED_TOP_LEVEL):
        raise SqlGuardError(
            f"Top-level SQL statement '{type(stmt).__name__}' is not in allowlist "
            "(only SELECT / WITH / UNION allowed)."
        )

    for forbidden in FORBIDDEN_NODES:
        found = stmt.find(forbidden)
        if found is not None:
            raise SqlGuardError(
                f"Forbidden SQL AST node '{forbidden.__name__}' detected inside patch."
            )

    return [type(stmt).__name__]
