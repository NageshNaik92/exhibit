select
    o.order_id,
    o.customer_id,
    c.region,
    o.ordered_at,
    o.status
from {{ ref('stg_orders') }} o
left join {{ ref('stg_customers') }} c on c.customer_id = o.customer_id
