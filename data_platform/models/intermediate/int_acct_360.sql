with accounts as (
    select * from {{ ref('stg_crm_accounts') }}
),
deals_agg as (
    select
        account_id,
        count(*) as deal_count,
        sum(case when stage = 'closed_won' then deal_amount else 0 end) as won_deal_eur
    from {{ ref('stg_crm_deals') }}
    group by account_id
)
select
    a.account_id,
    a.company_name,
    a.segment,
    a.country,
    coalesce(d.deal_count, 0) as deal_count,
    cast(coalesce(d.won_deal_eur, 0) as decimal(18, 2)) as won_deal_eur,
    a.updated_at
from accounts a
left join deals_agg d
    on a.account_id = d.account_id
