select
    cast(rate_date as date) as rate_date,
    upper(from_currency) as from_currency,
    upper(to_currency) as to_currency,
    cast(fx_rate as decimal(18, 6)) as fx_rate,
    source_system,
    ingested_at
from {{ source('raw', 'erp_fx_rates') }}
