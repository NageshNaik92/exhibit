select
    payment_id,
    order_id,
    method,
    amount,
    status,
    cast(attempted_at as timestamp) as attempted_at
from {{ ref('raw_payments') }}
