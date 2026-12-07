"""Prepara o dataset Olist em data/raw/.

Dois caminhos, nesta ordem:

1. Manual, sem token: baixe o zip na página do dataset no Kaggle ("Brazilian E-Commerce Public
   Dataset by Olist", botão Download), coloque o .zip dentro de data/raw/ e rode este script.
   Ele extrai os CSVs.
2. Automático: com credenciais do Kaggle (~/.kaggle/kaggle.json ou KAGGLE_USERNAME/KAGGLE_KEY)
   e `pip install -e .[data]`, o script baixa sozinho.

Os CSVs NÃO são versionados (ver .gitignore e ADR-0003). A tabela `geolocation` é ignorada.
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


def missing_files() -> list[str]:
    return [f for f in EXPECTED if not (RAW_DIR / f).exists()]


def extract_zips() -> int:
    """Extrai qualquer .zip em data/raw/ (apenas arquivos .csv, sem caminhos internos)."""
    count = 0
    for zip_path in sorted(RAW_DIR.glob("*.zip")):
        with zipfile.ZipFile(zip_path) as zf:
            for member in zf.namelist():
                name = Path(member).name  # ignora subpastas: evita gravar fora de data/raw
                if name.endswith(".csv"):
                    (RAW_DIR / name).write_bytes(zf.read(member))
        zip_path.unlink()
        count += 1
    return count


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    marker = RAW_DIR / "SYNTHETIC.txt"
    if extract_zips() and marker.exists():
        marker.unlink()  # os CSVs sintéticos foram sobrescritos pelos reais
        print("Dados reais extraídos por cima dos sintéticos. Rode o dbt build novamente.")
    if marker.exists():
        print(
            "data/raw contém dados SINTÉTICOS (SYNTHETIC.txt). Para usar o Olist real, coloque o "
            "zip do Kaggle nesta pasta e rode o script de novo (ou apague a pasta e use o token).",
            file=sys.stderr,
        )
        return 1
    if not missing_files():
        print(f"Dados prontos em {RAW_DIR}")
        return 0

    print(f"Baixando {DATASET} pelo Kaggle ...")
    try:
        subprocess.run(
            ["kaggle", "datasets", "download", "-d", DATASET, "-p", str(RAW_DIR)], check=True
        )
    except FileNotFoundError:
        print(
            "CLI do Kaggle não encontrada. Opções: (a) baixe o zip manualmente na página do "
            f"dataset e coloque em {RAW_DIR}; ou (b) rode: pip install -e .[data]",
            file=sys.stderr,
        )
        return 1
    except subprocess.CalledProcessError:
        print(
            "Falha no download. Confira as credenciais do Kaggle e aceite os termos na página "
            "do dataset, ou baixe o zip manualmente.",
            file=sys.stderr,
        )
        return 1

    extract_zips()
    if missing_files():
        print(f"Arquivos esperados não encontrados: {missing_files()}", file=sys.stderr)
        return 1
    print("OK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
