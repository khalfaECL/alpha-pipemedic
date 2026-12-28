"""Deterministic synthetic ERP, CRM, and Transactional App data generator ("The Patient")."""
from __future__ import annotations

import csv
import random
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from pipemedic.models import BaselineMetrics

TWO_DP = Decimal("0.01")
SIX_DP = Decimal("0.000001")

# Sentinel PII tokens saved in baseline_metrics.json so eval traces can assert zero leaks.
SENTINEL_EMAILS = [
    "sentinel.alice.martin@restricted-demo.example",
    "sentinel.jean.dupont@restricted-demo.example",
]
SENTINEL_IBANS = [
    "FR7630006000011234567890189",
    "FR7610011000201234567890142",
]


def _d2(val: Decimal) -> Decimal:
    return val.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _d6(val: Decimal) -> Decimal:
    return val.quantize(SIX_DP, rounding=ROUND_HALF_UP)


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def generate_patient_data(
    output_dir: Path,
    seed: int = 42,
    start_date: date = date(2026, 12, 1),
    num_days: int = 14,
    num_accounts: int = 30,
    num_orders: int = 180,
) -> BaselineMetrics:
    """Generate clean, reconciled CSV datasets + baseline metrics JSON."""
    rng = random.Random(seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    segments = ["smb", "mid_market", "enterprise"]
    countries = ["FR", "DE", "GB", "US", "ES"]
    stages = ["prospect", "qualified", "closed_won", "closed_lost"]
    skus = [
        ("SKU-PRO-MO", Decimal("299.00")),
        ("SKU-ENT-MO", Decimal("1200.00")),
        ("SKU-ADDON-API", Decimal("150.00")),
        ("SKU-ADDON-SSO", Decimal("240.00")),
        ("SKU-ONBOARD", Decimal("800.00")),
    ]
    promos = ["STANDARD", "STANDARD", "STANDARD", "WINTER26", "PARTNER10", "LOYALTY15"]
    first_names = ["Camille", "Lucas", "Ines", "Hugo", "Chloe", "Nathan", "Lea", "Arthur"]
    last_names = ["Bernard", "Petit", "Robert", "Richard", "Durand", "Dubois", "Moreau", "Laurent"]

    # 1. erp_fx_rates
    fx_rows: list[dict[str, object]] = []
    fx_usd_by_day: dict[date, Decimal] = {}
    for offset in range(num_days):
        day = start_date + timedelta(days=offset)
        usd_rate = _d6(Decimal("1.085000") + Decimal(str(round(rng.uniform(-0.012, 0.018), 6))))
        gbp_rate = _d6(Decimal("0.855000") + Decimal(str(round(rng.uniform(-0.008, 0.009), 6))))
        fx_usd_by_day[day] = usd_rate
        ing = datetime(day.year, day.month, day.day, 6, 0, tzinfo=UTC).isoformat()
        fx_rows.append(
            {
                "rate_date": day.isoformat(),
                "from_currency": "EUR",
                "to_currency": "USD",
                "fx_rate": str(usd_rate),
                "source_system": "ecb_feed",
                "ingested_at": ing,
            }
        )
        fx_rows.append(
            {
                "rate_date": day.isoformat(),
                "from_currency": "EUR",
                "to_currency": "GBP",
                "fx_rate": str(gbp_rate),
                "source_system": "ecb_feed",
                "ingested_at": ing,
            }
        )

    # 2. crm_accounts (includes deterministic sentinel PII for GDPR leak checks)
    account_rows: list[dict[str, object]] = []
    account_ids: list[str] = []
    for i in range(1, num_accounts + 1):
        aid = f"ACC-{i:04d}"
        account_ids.append(aid)
        fname = first_names[(i - 1) % len(first_names)]
        lname = last_names[(i * 3) % len(last_names)]
        if i == 1:
            email = SENTINEL_EMAILS[0]
            iban = SENTINEL_IBANS[0]
            contact = "Alice Martin"
        elif i == 2:
            email = SENTINEL_EMAILS[1]
            iban = SENTINEL_IBANS[1]
            contact = "Jean Dupont"
        else:
            email = f"{fname.lower()}.{lname.lower()}{i}@demo-company-{i:02d}.example"
            iban = f"FR763000600001{i:011d}42"
            contact = f"{fname} {lname}"
        upd = datetime(
            start_date.year, start_date.month, start_date.day, 8, i % 60, tzinfo=UTC
        ).isoformat()
        account_rows.append(
            {
                "account_id": aid,
                "company_name": f"Atelier Demo {i:02d} SAS",
                "contact_name": contact,
                "email": email,
                "iban": iban,
                "segment": segments[i % len(segments)],
                "country": countries[i % len(countries)],
                "account_notes": "Standard B2B renewal schedule.",
                "updated_at": upd,
            }
        )

    # 3. crm_deals
    deal_rows: list[dict[str, object]] = []
    for i in range(1, num_accounts * 2 + 1):
        aid = account_ids[(i - 1) % len(account_ids)]
        day = start_date + timedelta(days=rng.randint(0, num_days - 1))
        amt = _d2(Decimal(str(rng.choice([2400, 6000, 12500, 24000, 48000]))))
        deal_rows.append(
            {
                "deal_id": f"DEAL-{i:04d}",
                "account_id": aid,
                "stage": stages[rng.randint(0, len(stages) - 1)],
                "deal_amount": str(amt),
                "close_date": day.isoformat(),
                "updated_at": datetime(day.year, day.month, day.day, 12, 0, tzinfo=UTC).isoformat(),
            }
        )

    # 4. orders, order_items, and reconciled erp_invoices
    order_rows: list[dict[str, object]] = []
    item_rows: list[dict[str, object]] = []
    invoice_rows: list[dict[str, object]] = []
    item_seq = 1
    inv_seq = 1
    total_order_eur = Decimal("0.00")
    total_invoice_eur = Decimal("0.00")
    total_revenue_usd = Decimal("0.00")

    for i in range(1, num_orders + 1):
        oid = f"ORD-{i:05d}"
        aid = account_ids[rng.randint(0, len(account_ids) - 1)]
        day = start_date + timedelta(days=rng.randint(0, num_days - 1))
        # Place ~20% of orders late UTC evening so timezone bugs (C07) cross midnight cleanly
        hour = 23 if i % 5 == 0 else rng.randint(7, 20)
        minute = rng.randint(15, 55)
        order_ts = datetime(day.year, day.month, day.day, hour, minute, tzinfo=UTC)
        status = "completed" if i % 10 != 0 else ("pending" if i % 20 == 0 else "cancelled")

        n_items = rng.randint(1, 3)
        order_total = Decimal("0.00")
        for _ in range(n_items):
            sku, price = skus[rng.randint(0, len(skus) - 1)]
            qty = rng.randint(1, 4)
            order_total += _d2(price * qty)
            item_rows.append(
                {
                    "order_item_id": f"ITEM-{item_seq:06d}",
                    "order_id": oid,
                    "sku": sku,
                    "qty": qty,
                    "unit_price_eur": str(_d2(price)),
                    "ingested_at": (order_ts + timedelta(minutes=5)).isoformat(),
                }
            )
            item_seq += 1

        order_total = _d2(order_total)
        order_rows.append(
            {
                "order_id": oid,
                "account_id": aid,
                "order_ts": order_ts.isoformat(),
                "currency": "EUR",
                "order_total_eur": str(order_total),
                "promo_code": promos[rng.randint(0, len(promos) - 1)],
                "status": status,
            }
        )

        if status == "completed":
            total_order_eur += order_total
            total_invoice_eur += order_total
            total_revenue_usd += _d2(order_total * fx_usd_by_day[day])
            invoice_rows.append(
                {
                    "invoice_id": f"INV-{inv_seq:05d}",
                    "order_id": oid,
                    "account_id": aid,
                    "invoice_date": day.isoformat(),
                    "currency": "EUR",
                    "inv_total_eur": str(order_total),
                    "status": "paid" if inv_seq % 3 != 0 else "issued",
                    "ingested_at": (order_ts + timedelta(minutes=15)).isoformat(),
                }
            )
            inv_seq += 1

    # Write CSVs
    _write_csv(
        output_dir / "erp_fx_rates.csv",
        ["rate_date", "from_currency", "to_currency", "fx_rate", "source_system", "ingested_at"],
        fx_rows,
    )
    _write_csv(
        output_dir / "erp_invoices.csv",
        [
            "invoice_id",
            "order_id",
            "account_id",
            "invoice_date",
            "currency",
            "inv_total_eur",
            "status",
            "ingested_at",
        ],
        invoice_rows,
    )
    _write_csv(
        output_dir / "crm_accounts.csv",
        [
            "account_id",
            "company_name",
            "contact_name",
            "email",
            "iban",
            "segment",
            "country",
            "account_notes",
            "updated_at",
        ],
        account_rows,
    )
    _write_csv(
        output_dir / "crm_deals.csv",
        ["deal_id", "account_id", "stage", "deal_amount", "close_date", "updated_at"],
        deal_rows,
    )
    _write_csv(
        output_dir / "orders.csv",
        [
            "order_id",
            "account_id",
            "order_ts",
            "currency",
            "order_total_eur",
            "promo_code",
            "status",
        ],
        order_rows,
    )
    _write_csv(
        output_dir / "order_items.csv",
        ["order_item_id", "order_id", "sku", "qty", "unit_price_eur", "ingested_at"],
        item_rows,
    )

    metrics = BaselineMetrics(
        generated_at=datetime(start_date.year, start_date.month, start_date.day, 0, 0, tzinfo=UTC),
        seed=seed,
        row_counts={
            "erp_fx_rates": len(fx_rows),
            "erp_invoices": len(invoice_rows),
            "crm_accounts": len(account_rows),
            "crm_deals": len(deal_rows),
            "orders": len(order_rows),
            "order_items": len(item_rows),
        },
        total_order_eur=str(_d2(total_order_eur)),
        total_invoice_eur=str(_d2(total_invoice_eur)),
        total_revenue_usd=str(_d2(total_revenue_usd)),
        restricted_sentinels=[*SENTINEL_EMAILS, *SENTINEL_IBANS],
    )
    (output_dir / "baseline_metrics.json").write_text(
        metrics.model_dump_json(indent=2), encoding="utf-8"
    )
    return metrics
