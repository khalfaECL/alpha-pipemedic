select
    deal_id,
    account_id,
    stage,
    cast(deal_amount as decimal(18, 2)) as deal_amount,
    cast(close_date as date) as close_date,
    updated_at
from {{ source('raw', 'crm_deals') }}
