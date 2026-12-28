-- PII-safe projection: restricted columns (contact_name, email, iban, account_notes)
-- are intentionally excluded from downstream analytical models per ADR-003.
select
    account_id,
    company_name,
    lower(segment) as segment,
    upper(country) as country,
    updated_at
from {{ source('raw', 'crm_accounts') }}
