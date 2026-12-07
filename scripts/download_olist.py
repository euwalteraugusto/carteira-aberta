"""Baixa o dataset Olist (Kaggle) para data/raw/.

Requisitos: `pip install -e .[data]` e credenciais do Kaggle
(arquivo ~/.kaggle/kaggle.json ou variáveis KAGGLE_USERNAME/KAGGLE_KEY).
Os CSVs NÃO são versionados (ver .gitignore e ADR-0003).
"""

from __future__ import annotations

import subprocess
import sys
import zipfile
from pathlib import Path

DATASET = "olistbr/brazilian-ecommerce"
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
EXPECTED = [
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_sellers_dataset.csv",
    "olist_products_dataset.csv",
    "product_category_name_translation.csv",
]


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    missing = [f for f in EXPECTED if not (RAW_DIR / f).exists()]
    if not missing:
        print(f"Dados já presentes em {RAW_DIR}")
        return 0

    print(f"Baixando {DATASET} para {RAW_DIR} ...")
    try:
        subprocess.run(
            ["kaggle", "datasets", "download", "-d", DATASET, "-p", str(RAW_DIR)],
            check=True,
        )
    except FileNotFoundError:
        print("CLI do Kaggle não encontrada. Rode: pip install -e .[data]", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError:
        print(
            "Falha no download. Confira suas credenciais do Kaggle e aceite os termos "
            "do dataset na página dele.",
            file=sys.stderr,
        )
        return 1

    for zip_path in RAW_DIR.glob("*.zip"):
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(RAW_DIR)
        zip_path.unlink()

    still_missing = [f for f in EXPECTED if not (RAW_DIR / f).exists()]
    if still_missing:
        print(f"Arquivos esperados não encontrados: {still_missing}", file=sys.stderr)
        return 1
    print("OK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
