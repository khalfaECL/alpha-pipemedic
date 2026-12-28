-- Cross-system daily bucket reconciliation: completed orders by UTC date must match ERP invoices.
-- Catches timezone shift regressions (C07) where late-evening UTC orders drift across midnight.
with daily_orders as (
    select
        order_date as biz_date,
        sum(order_total_eur) as orders_eur
    from {{ ref('stg_orders') }}
    where status = 'completed'
    group by order_date
),
daily_invoices as (
    select
        invoice_date as biz_date,
        sum(inv_total_eur) as invoices_eur
    from {{ ref('stg_erp_invoices') }}
    where status in ('issued', 'paid')
    group by invoice_date
)
select
    coalesce(o.biz_date, i.biz_date) as biz_date,
    coalesce(o.orders_eur, 0) as orders_eur,
    coalesce(i.invoices_eur, 0) as invoices_eur
from daily_orders o
full outer join daily_invoices i
    on o.biz_date = i.biz_date
where abs(coalesce(o.orders_eur, 0) - coalesce(i.invoices_eur, 0)) > 0.01
