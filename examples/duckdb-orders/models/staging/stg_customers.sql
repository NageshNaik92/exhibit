select
    customer_id,
    customer_name,
    email,
    region,
    cast(created_at as date) as created_at
from {{ ref('raw_customers') }}
