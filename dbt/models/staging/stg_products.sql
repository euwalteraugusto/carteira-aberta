select
    p.product_id,
    p.product_category_name                                   as category_pt,
    coalesce(t.product_category_name_english,
             p.product_category_name, 'unknown')              as category
from {{ source('olist', 'olist_products_dataset') }} as p
left join {{ source('olist', 'product_category_name_translation') }} as t
    on p.product_category_name = t.product_category_name
