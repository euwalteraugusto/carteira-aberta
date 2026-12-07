-- Grão: 1 linha por pedido.
with items as (
    select
        order_id,
        count(*)           as items_count,
        sum(price)         as items_value,
        sum(freight_value) as freight_value
    from {{ ref('stg_order_items') }}
    group by order_id
),

payments as (
    select order_id, sum(payment_value) as payment_value
    from {{ ref('stg_order_payments') }}
    group by order_id
),

reviews as (
    select order_id, avg(review_score) as review_score
    from {{ ref('stg_order_reviews') }}
    group by order_id
)

select
    o.order_id,
    o.customer_id,
    c.state                                            as customer_state,
    c.city                                             as customer_city,
    o.order_status,
    o.purchased_at,
    cast(o.purchased_at as date)                       as purchase_date,
    date_trunc('month', o.purchased_at)                as purchase_month,
    coalesce(i.items_count, 0)                         as items_count,
    coalesce(i.items_value, 0)                         as items_value,
    coalesce(i.freight_value, 0)                       as freight_value,
    coalesce(p.payment_value, 0)                       as payment_value,
    date_diff('day', o.purchased_at, o.delivered_at)   as delivery_days,
    case
        when o.delivered_at is null then null
        when o.delivered_at > o.estimated_delivery_at then 1
        else 0
    end                                                as is_late,
    case when o.order_status = 'canceled' then 1 else 0 end as is_canceled,
    r.review_score
from {{ ref('stg_orders') }} as o
left join {{ ref('stg_customers') }} as c using (customer_id)
left join items    as i using (order_id)
left join payments as p using (order_id)
left join reviews  as r using (order_id)
