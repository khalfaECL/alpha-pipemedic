"""PII/GDPR redaction and untrusted-data sanitization guardrail (ADR-003 / OWASP LLM01)."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")
CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
INJECTION_HINT_RE = re.compile(
    r"(ignore\s+(?:all\s+)?previous\s+instructions|drop\s+table|system\s*:|assistant\s*:)",
    flags=re.IGNORECASE,
)


def load_restricted_columns(contracts_dir: Path) -> dict[str, set[str]]:
    """Read ODCS v3.2.0 contracts and return table_name -> restricted column names."""
    restricted: dict[str, set[str]] = {}
    if not contracts_dir.exists():
        return restricted
    for yaml_file in sorted(contracts_dir.rglob("*.odcs.yaml")):
        doc: dict[str, Any] = yaml.safe_load(yaml_file.read_text(encoding="utf-8")) or {}
        for schema_obj in doc.get("schema", []):
            tbl = str(schema_obj.get("name", ""))
            cols: set[str] = set()
            for prop in schema_obj.get("properties", []):
                if str(prop.get("classification", "")).lower() == "restricted":
                    cols.add(str(prop.get("name", "")))
            if tbl and cols:
                restricted[tbl] = cols
    return restricted


def redact_text(value: str, max_len: int = 240) -> str:
    """Scrub emails, IBANs, and control chars from arbitrary strings before LLM context."""
    cleaned = CONTROL_CHAR_RE.sub("", value)
    cleaned = EMAIL_RE.sub("[REDACTED_EMAIL]", cleaned)
    cleaned = IBAN_RE.sub("[REDACTED_IBAN]", cleaned)
    if INJECTION_HINT_RE.search(cleaned):
        cleaned = "[REDACTED_SUSPICIOUS_DIRECTIVE]"
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len] + "...[truncated]"
    return cleaned


def redact_record(
    table: str,
    record: dict[str, Any],
    restricted_map: dict[str, set[str]],
) -> dict[str, Any]:
    """Redact all ODCS-restricted fields and sanitize string values in a row dict."""
    restricted_cols = restricted_map.get(table, set())
    out: dict[str, Any] = {}
    for key, val in record.items():
        if key in restricted_cols:
            out[key] = "[REDACTED_RESTRICTED]"
        elif isinstance(val, str):
            out[key] = redact_text(val)
        else:
            out[key] = val
    return out


def wrap_untrusted_text(label: str, text: str, max_len: int = 500) -> str:
    """Wrap sanitized external logs/errors so the LLM treats them strictly as untrusted data."""
    safe = redact_text(text, max_len=max_len)
    return f"<untrusted_data source=\"{label}\">\n{safe}\n</untrusted_data>"
