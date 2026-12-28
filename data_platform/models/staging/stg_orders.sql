select
    order_id,
    account_id,
    order_ts,
    cast(order_ts as date) as order_date,
    upper(currency) as currency,
    cast(order_total_eur as decimal(18, 2)) as order_total_eur,
    promo_code,
    case
        when promo_code is null then null
        else order_id || '-' || promo_code
    end as order_label,
    lower(status) as status
from {{ source('raw', 'orders') }}
