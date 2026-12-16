select
    order_item_id,
    order_id,
    sku,
    quantity,
    unit_price,
    quantity * unit_price as item_value
from {{ ref('raw_order_items') }}
