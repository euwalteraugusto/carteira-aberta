"""Gera dados SINTÉTICOS com o mesmo esquema do Olist, para desenvolver e testar
o pipeline sem depender do Kaggle. NÃO são dados reais: os números das métricas
calculadas sobre eles não têm significado de negócio.

Uso:  python scripts/generate_synthetic_olist.py [--orders 4000] [--out data/raw] [--seed 42]
Cria também o arquivo SYNTHETIC.txt na pasta de saída, para não confundir com o dado real.
"""

from __future__ import annotations

import argparse
import csv
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

STATES = ["SP", "RJ", "MG", "RS", "PR", "SC", "BA", "PE", "CE", "GO"]
CITIES = {
    "SP": ["sao paulo", "campinas"], "RJ": ["rio de janeiro", "niteroi"],
    "MG": ["belo horizonte", "uberlandia"], "RS": ["porto alegre", "caxias do sul"],
    "PR": ["curitiba", "londrina"], "SC": ["florianopolis", "joinville"],
    "BA": ["salvador", "feira de santana"], "PE": ["recife", "olinda"],
    "CE": ["fortaleza", "sobral"], "GO": ["goiania", "anapolis"],
}
CATEGORIES = {
    "beleza_saude": "health_beauty", "informatica_acessorios": "computers_accessories",
    "esporte_lazer": "sports_leisure", "moveis_decoracao": "furniture_decor",
    "cama_mesa_banho": "bed_bath_table", "brinquedos": "toys",
    "relogios_presentes": "watches_gifts", "telefonia": "telephony",
}
STATUS_WEIGHTS = [("delivered", 92), ("shipped", 2), ("canceled", 3), ("invoiced", 1),
                  ("processing", 1), ("unavailable", 1)]
PAYMENT_TYPES = [("credit_card", 74), ("boleto", 20), ("voucher", 4), ("debit_card", 2)]
FMT = "%Y-%m-%d %H:%M:%S"


def uid(rng: random.Random) -> str:
    return uuid.UUID(int=rng.getrandbits(128)).hex


def pick(rng: random.Random, weighted):
    return rng.choices([w[0] for w in weighted], weights=[w[1] for w in weighted])[0]


def write(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--orders", type=int, default=4000)
    ap.add_argument("--out", default="data/raw")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    # categorias
    write(out / "product_category_name_translation.csv",
          ["product_category_name", "product_category_name_english"],
          [[k, v] for k, v in CATEGORIES.items()])

    # clientes, vendedores, produtos
    customers = []
    for _ in range(max(50, args.orders // 2)):
        st = rng.choice(STATES)
        customers.append([uid(rng), uid(rng), rng.randint(1000, 99999), rng.choice(CITIES[st]), st])
    write(out / "olist_customers_dataset.csv",
          ["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"],
          customers)

    sellers = []
    for _ in range(60):
        st = rng.choice(STATES)
        sellers.append([uid(rng), rng.randint(1000, 99999), rng.choice(CITIES[st]), st])
    write(out / "olist_sellers_dataset.csv",
          ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"], sellers)

    products = []
    cats = list(CATEGORIES)
    for _ in range(300):
        products.append([uid(rng), rng.choice(cats), rng.randint(20, 60), rng.randint(100, 2000),
                         rng.randint(1, 6), rng.randint(100, 8000), rng.randint(10, 60),
                         rng.randint(5, 40), rng.randint(10, 50)])
    write(out / "olist_products_dataset.csv",
          ["product_id", "product_category_name", "product_name_lenght", "product_description_lenght",
           "product_photos_qty", "product_weight_g", "product_length_cm", "product_height_cm",
           "product_width_cm"], products)

    # pedidos
    start = datetime(2017, 1, 1)
    orders, items, payments, reviews = [], [], [], []
    for _ in range(args.orders):
        oid = uid(rng)
        cust = rng.choice(customers)
        purchased = start + timedelta(days=rng.randint(0, 600), seconds=rng.randint(0, 86399))
        status = pick(rng, STATUS_WEIGHTS)
        approved = purchased + timedelta(hours=rng.randint(1, 24))
        carrier = approved + timedelta(days=rng.randint(1, 4))
        estimated = purchased + timedelta(days=rng.randint(10, 30))
        delivered = None
        if status == "delivered":
            delivered = carrier + timedelta(days=rng.randint(3, 25))
        orders.append([oid, cust[0], status, purchased.strftime(FMT), approved.strftime(FMT),
                       carrier.strftime(FMT) if status in ("delivered", "shipped") else "",
                       delivered.strftime(FMT) if delivered else "", estimated.strftime(FMT)])

        total = 0.0
        for n in range(1, rng.choice([1, 1, 1, 2, 3]) + 1):
            price = round(rng.uniform(10, 600), 2)
            freight = round(rng.uniform(5, 60), 2)
            total += price + freight
            items.append([oid, n, rng.choice(products)[0], rng.choice(sellers)[0],
                          (approved + timedelta(days=3)).strftime(FMT), price, freight])
        payments.append([oid, 1, pick(rng, PAYMENT_TYPES), rng.choice([1, 1, 2, 3, 6, 10]), round(total, 2)])
        if delivered and rng.random() < 0.9:
            late = delivered > estimated
            score = rng.choices([1, 2, 3, 4, 5], weights=[30, 10, 10, 20, 30] if late else [3, 3, 8, 26, 60])[0]
            reviews.append([uid(rng), oid, score, "", "",
                            delivered.strftime(FMT), (delivered + timedelta(days=2)).strftime(FMT)])

    write(out / "olist_orders_dataset.csv",
          ["order_id", "customer_id", "order_status", "order_purchase_timestamp", "order_approved_at",
           "order_delivered_carrier_date", "order_delivered_customer_date", "order_estimated_delivery_date"],
          orders)
    write(out / "olist_order_items_dataset.csv",
          ["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date", "price",
           "freight_value"], items)
    write(out / "olist_order_payments_dataset.csv",
          ["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"],
          payments)
    write(out / "olist_order_reviews_dataset.csv",
          ["review_id", "order_id", "review_score", "review_comment_title", "review_comment_message",
           "review_creation_date", "review_answer_timestamp"], reviews)

    (out / "SYNTHETIC.txt").write_text(
        "Dados SINTETICOS gerados por scripts/generate_synthetic_olist.py. Nao sao dados reais.\n",
        encoding="utf-8")
    print(f"{len(orders)} pedidos, {len(items)} itens, {len(reviews)} avaliacoes em {out} (sintetico)")


if __name__ == "__main__":
    main()
