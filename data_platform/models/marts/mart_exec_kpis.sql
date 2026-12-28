with daily_rev as (
    select
        revenue_date as kpi_date,
        count(*) as invoice_count,
        count(distinct account_id) as active_accounts,
        cast(sum(revenue_eur) as decimal(18, 2)) as revenue_eur,
        cast(sum(revenue_usd) as decimal(18, 2)) as revenue_usd
    from {{ ref('fct_revenue') }}
    group by revenue_date
),
daily_won as (
    select
        close_date as kpi_date,
        cast(sum(deal_amount) as decimal(18, 2)) as won_deal_eur
    from {{ ref('stg_crm_deals') }}
    where stage = 'closed_won'
    group by close_date
)
select
    r.kpi_date,
    r.invoice_count,
    r.active_accounts,
    r.revenue_eur,
    r.revenue_usd,
    cast(coalesce(w.won_deal_eur, 0) as decimal(18, 2)) as won_deal_eur
from daily_rev r
left join daily_won w
    on r.kpi_date = w.kpi_date
order by r.kpi_date
