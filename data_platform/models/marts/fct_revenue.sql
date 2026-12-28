select
    r.invoice_id,
    r.order_id,
    r.account_id,
    r.invoice_date as revenue_date,
    r.inv_total_eur as revenue_eur,
    r.fx_rate_usd,
    r.revenue_usd,
    r.status
from {{ ref('int_rev_usd') }} r
