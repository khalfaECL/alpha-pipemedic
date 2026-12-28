select
    invoice_id,
    order_id,
    account_id,
    cast(invoice_date as date) as invoice_date,
    upper(currency) as currency,
    cast(inv_total_eur as decimal(18, 2)) as inv_total_eur,
    lower(status) as status,
    ingested_at
from {{ source('raw', 'erp_invoices') }}
