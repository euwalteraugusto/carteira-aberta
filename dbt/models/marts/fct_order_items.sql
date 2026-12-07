-- Grão: 1 linha por item de pedido. Usada para análises por categoria e vendedor.
select
    oi.order_id,
    oi.order_item_id,
    oi.product_id,
    pr.category                as product_category,
    oi.seller_id,
    s.state                    as seller_state,
    o.purchase_month,
    o.customer_state,
    o.order_status,
    oi.price,
    oi.freight_value
from {{ ref('stg_order_items') }} as oi
left join {{ ref('stg_products') }} as pr using (product_id)
left join {{ ref('stg_sellers') }}  as s  using (seller_id)
left join {{ ref('fct_orders') }}   as o  using (order_id)
