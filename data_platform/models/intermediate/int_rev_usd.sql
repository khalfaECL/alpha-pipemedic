with invoices as (
    select * from {{ ref('stg_erp_invoices') }}
    where status in ('issued', 'paid')
),
fx_usd as (
    select
        rate_date,
        fx_rate
    from {{ ref('stg_erp_fx_rates') }}
    where from_currency = 'EUR'
      and to_currency = 'USD'
)
select
    i.invoice_id,
    i.order_id,
    i.account_id,
    i.invoice_date,
    i.inv_total_eur,
    f.fx_rate as fx_rate_usd,
    cast(round(i.inv_total_eur * f.fx_rate, 2) as decimal(18, 2)) as revenue_usd,
    i.status,
    i.ingested_at
from invoices i
left join fx_usd f
    on i.invoice_date = f.rate_date
