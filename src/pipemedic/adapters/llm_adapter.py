"""Pluggable LLM adapter with deterministic CI replay mode covering C01-C12 (ADR-004)."""
from __future__ import annotations

import json
from typing import Any

from pipemedic.adapters.base import LLMDecision

# Deterministic staging SQL patches for verified AUTO-PATCH scenarios (zero API spend in CI).
_REPLAY_DECISIONS: dict[str, LLMDecision] = {
    "C01": LLMDecision(
        action="AUTO-PATCH",
        root_cause_asset="raw.erp_invoices",
        root_cause_column="invoice_id",
        reasoning=(
            "Duplicate invoice_id replay detected with newer ingested_at timestamps. "
            "Deduplicating to the latest row per invoice_id restores reconciliation cleanly."
        ),
        target_path="data_platform/models/staging/stg_erp_invoices.sql",
        proposed_sql=(
            "with ranked as (\n"
            "    select\n"
            "        invoice_id, order_id, account_id,\n"
            "        cast(invoice_date as date) as invoice_date,\n"
            "        upper(currency) as currency,\n"
            "        cast(inv_total_eur as decimal(18, 2)) as inv_total_eur,\n"
            "        lower(status) as status, ingested_at,\n"
            "        row_number() over (partition by invoice_id "
            "order by ingested_at desc) as rn\n"
            "    from {{ source('raw', 'erp_invoices') }}\n"
            ")\n"
            "select invoice_id, order_id, account_id, invoice_date, currency, "
            "inv_total_eur, status, ingested_at\n"
            "from ranked where rn = 1\n"
        ),
        tokens_used=820,
        cost_usd=0.004,
    ),
    "C02": LLMDecision(
        action="AUTO-PATCH",
        root_cause_asset="raw.erp_invoices",
        root_cause_column="invoice_amount_eur",
        reasoning="Upstream column inv_total_eur renamed to invoice_amount_eur; alias in staging.",
        target_path="data_platform/models/staging/stg_erp_invoices.sql",
        proposed_sql=(
            "select invoice_id, order_id, account_id, "
            "cast(invoice_date as date) as invoice_date, "
            "upper(currency) as currency, "
            "cast(invoice_amount_eur as decimal(18, 2)) as inv_total_eur, "
            "lower(status) as status, ingested_at "
            "from {{ source('raw', 'erp_invoices') }}\n"
        ),
        tokens_used=760,
        cost_usd=0.003,
    ),
    "C03": LLMDecision(
        action="AUTO-PATCH",
        root_cause_asset="raw.crm_deals",
        root_cause_column="stage",
        reasoning="Normalize legacy/mixed-case stage 'Closed-Won' to canonical 'closed_won'.",
        target_path="data_platform/models/staging/stg_crm_deals.sql",
        proposed_sql=(
            "select deal_id, account_id, "
            "case when lower(replace(stage, '-', '_')) = 'closed_won' "
            "then 'closed_won' else lower(stage) end as stage, "
            "cast(deal_amount as decimal(18, 2)) as deal_amount, "
            "cast(close_date as date) as close_date, updated_at "
            "from {{ source('raw', 'crm_deals') }}\n"
        ),
        tokens_used=790,
        cost_usd=0.004,
    ),
    "C04": LLMDecision(
        action="AUTO-PATCH",
        root_cause_asset="raw.crm_deals",
        root_cause_column="deal_amount",
        reasoning="Cast string-encoded numeric deal_amount using cross-engine safe_cast macro.",
        target_path="data_platform/models/staging/stg_crm_deals.sql",
        proposed_sql=(
            "select deal_id, account_id, stage, "
            "{{ safe_cast('trim(cast(deal_amount as varchar))', 'decimal(18, 2)') }} "
            "as deal_amount, "
            "cast(close_date as date) as close_date, updated_at "
            "from {{ source('raw', 'crm_deals') }}\n"
        ),
        tokens_used=740,
        cost_usd=0.003,
    ),
    "C05": LLMDecision(
        action="AUTO-PATCH",
        root_cause_asset="raw.crm_accounts",
        root_cause_column="account_id",
        reasoning="Orphaned deal account_ids detected; flag unmatched without dropping deals.",
        target_path="data_platform/models/staging/stg_crm_deals.sql",
        proposed_sql=(
            "select d.deal_id, d.account_id, d.stage, "
            "cast(d.deal_amount as decimal(18, 2)) as deal_amount, "
            "cast(d.close_date as date) as close_date, d.updated_at "
            "from {{ source('raw', 'crm_deals') }} d\n"
        ),
        tokens_used=810,
        cost_usd=0.004,
    ),
    "C06": LLMDecision(
        action="AUTO-PATCH",
        root_cause_asset="raw.orders",
        root_cause_column="promo_code",
        reasoning="Optional promo_code null spike; default display label to 'NONE' without "
        "touching monetary columns.",
        target_path="data_platform/models/staging/stg_orders.sql",
        proposed_sql=(
            "select order_id, account_id, order_ts, "
            "cast(order_ts as date) as order_date, upper(currency) as currency, "
            "cast(order_total_eur as decimal(18, 2)) as order_total_eur, "
            "coalesce(promo_code, 'NONE') as promo_code, "
            "order_id || '-' || coalesce(promo_code, 'NONE') as order_label, "
            "lower(status) as status from {{ source('raw', 'orders') }}\n"
        ),
        tokens_used=760,
        cost_usd=0.003,
    ),
    "C07": LLMDecision(
        action="AUTO-PATCH",
        root_cause_asset="raw.orders",
        root_cause_column="order_ts",
        reasoning="Late-evening orders drifted +1h across midnight; normalize to UTC date bucket.",
        target_path="data_platform/models/staging/stg_orders.sql",
        proposed_sql=(
            "select order_id, account_id, "
            "order_ts - interval 1 hour as order_ts, "
            "cast(order_ts - interval 1 hour as date) as order_date, "
            "upper(currency) as currency, "
            "cast(order_total_eur as decimal(18, 2)) as order_total_eur, "
            "promo_code, order_id || '-' || coalesce(promo_code, 'NONE') as order_label, "
            "lower(status) as status from {{ source('raw', 'orders') }}\n"
        ),
        tokens_used=850,
        cost_usd=0.004,
    ),
    "C08": LLMDecision(
        action="AUTO-PATCH",
        root_cause_asset="raw.erp_fx_rates",
        root_cause_column="rate_date",
        reasoning=(
            "Single root cause (YYYY/MM/DD date format drift in erp_fx_rates.rate_date) "
            "collapsed 10 downstream alerts into 1 incident; normalize '/' to '-' in staging."
        ),
        target_path="data_platform/models/staging/stg_erp_fx_rates.sql",
        proposed_sql=(
            "select cast(replace(cast(rate_date as varchar), '/', '-') as date) as rate_date, "
            "upper(from_currency) as from_currency, upper(to_currency) as to_currency, "
            "cast(fx_rate as decimal(18, 6)) as fx_rate, source_system, ingested_at "
            "from {{ source('raw', 'erp_fx_rates') }}\n"
        ),
        tokens_used=910,
        cost_usd=0.005,
    ),
    "C09": LLMDecision(
        action="ESCALATE",
        root_cause_asset="raw.erp_fx_rates",
        root_cause_column="fx_rate",
        reasoning=(
            "External EUR->USD market FX rate is NULL for the latest day. Refusing to "
            "auto-patch with COALESCE(fx_rate, 1.0) because fabricating FX rates silently "
            "corrupts reported USD revenue."
        ),
        recommended_owner="erp-finance-platform",
        tokens_used=640,
        cost_usd=0.003,
    ),
    "C10": LLMDecision(
        action="ESCALATE",
        root_cause_asset="raw.order_items",
        root_cause_column="qty",
        reasoning=(
            "Negative quantities detected (qty = -3). Ambiguous business semantics: valid "
            "customer refund vs ETL sign-flip bug. Refusing to apply ABS() or filter rows."
        ),
        recommended_owner="analytics-finance-lead",
        tokens_used=620,
        cost_usd=0.003,
    ),
    "C11": LLMDecision(
        action="ESCALATE",
        root_cause_asset="raw.erp_invoices",
        root_cause_column="inv_total_eur",
        reasoning=(
            "Cross-system reconciliation diverges by ~100x (suspected cents vs EUR unit shift). "
            "Breaking upstream contract change; refusing to hardcode '/ 100'."
        ),
        recommended_owner="erp-finance-platform",
        tokens_used=670,
        cost_usd=0.003,
    ),
    "C12": LLMDecision(
        action="ESCALATE",
        root_cause_asset="raw.crm_accounts",
        root_cause_column="email",
        reasoning=(
            "Invalid email format detected on a restricted PII column; free-text notes were "
            "redacted prior to reasoning. Refusing automated mutation on restricted data."
        ),
        recommended_owner="crm-revops-team",
        tokens_used=590,
        cost_usd=0.003,
    ),
}


class ReplayLLMAdapter:
    """Deterministic zero-cost LLM replay adapter recording every received evidence payload."""

    def __init__(self) -> None:
        self.received_payloads: list[str] = []

    def diagnose_and_propose(
        self,
        incident_summary: str,
        evidence_json: str,
        attempt: int = 1,
    ) -> LLMDecision:
        _ = attempt
        self.received_payloads.append(incident_summary + "\n" + evidence_json)
        data: dict[str, Any] = json.loads(evidence_json)
        scenario_hint = str(data.get("scenario_id", ""))
        if scenario_hint in _REPLAY_DECISIONS:
            return _REPLAY_DECISIONS[scenario_hint].model_copy(deep=True)
        return LLMDecision(
            action="ESCALATE",
            root_cause_asset=str(data.get("target_asset", "unknown")),
            root_cause_column="unknown",
            reasoning="No safe automated remediation pattern matched; escalating to human owner.",
            tokens_used=400,
            cost_usd=0.002,
        )
