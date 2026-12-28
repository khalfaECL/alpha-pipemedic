select
    order_item_id,
    order_id,
    sku,
    cast(qty as integer) as qty,
    cast(unit_price_eur as decimal(18, 2)) as unit_price_eur,
    cast(qty * unit_price_eur as decimal(18, 2)) as line_total_eur,
    ingested_at
from {{ source('raw', 'order_items') }}
