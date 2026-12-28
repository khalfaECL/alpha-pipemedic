select
    account_id,
    company_name,
    segment,
    country,
    deal_count,
    won_deal_eur,
    updated_at
from {{ ref('int_acct_360') }}
