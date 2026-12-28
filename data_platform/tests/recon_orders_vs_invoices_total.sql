-- Cross-system reconciliation: completed orders total EUR must match ERP invoices total EUR.
-- Catches duplicate invoice replays (C01) and 100x currency unit breaks (C11).
with orders_total as (
    select coalesce(sum(order_total_eur), 0) as total_eur
    from {{ ref('stg_orders') }}
    where status = 'completed'
),
invoices_total as (
    select coalesce(sum(inv_total_eur), 0) as total_eur
    from {{ ref('stg_erp_invoices') }}
    where status in ('issued', 'paid')
)
select
    o.total_eur as orders_total_eur,
    i.total_eur as invoices_total_eur,
    abs(o.total_eur - i.total_eur) as diff_eur
from orders_total o
cross join invoices_total i
where abs(o.total_eur - i.total_eur) > 0.01
