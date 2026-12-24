"""Gera dados SINTÉTICOS com o esquema de scripts/download_caged.py, para testes e CI.

NÃO são dados reais: os números não têm significado. Ficam em uma pasta separada, para nunca se
misturarem com os reais. Para usá-los no dbt: CAGED_DIR=../data/raw/caged_sintetico

Uso:  python scripts/generate_synthetic_caged.py [--linhas 1500] [--seed 42]
"""

from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

import duckdb

OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "caged_sintetico"
UFS = [35, 33, 31, 43, 41, 42, 29, 26, 23, 52]
OCCUPATIONS = [  # (cbo, peso, salário típico)
    ("521110", 30, 1900), ("784205", 20, 1850), ("411005", 15, 2000), ("223505", 6, 4200),
    ("212405", 10, 7000), ("211220", 4, 11000), ("317110", 6, 3800), ("317210", 6, 2200),
    ("142520", 3, 14000),
]
SCHEMA = (
    "competencia integer, uf utinyint, municipio integer, secao varchar, saldo tinyint, "
    "cbo varchar, categoria usmallint, instrucao utinyint, idade usmallint, horas double, "
    "raca_cor utinyint, sexo utinyint, tipo_movimentacao utinyint, intermitente utinyint, "
    "aprendiz utinyint, salario double, unidade_salario utinyint, arquivo varchar"
)


def movement(rng: random.Random, month: int, kind: str) -> tuple:
    cbo, _, base = rng.choices(OCCUPATIONS, weights=[o[1] for o in OCCUPATIONS])[0]
    age = min(70, max(16, int(rng.gauss(31, 10))))
    hired = rng.random() < 0.52
    salary = round(max(700.0, rng.gauss(base, base * 0.25) * (0.7 + age / 100)), 2)
    if rng.random() < 0.01:
        salary = 0.0  # a base real também traz salários inválidos
    return (
        month, rng.choice(UFS), 355030, rng.choice("CGJNQ"), 1 if hired else -1, cbo, 101,
        rng.choices([6, 7, 8, 9, 80, 99], weights=[8, 45, 12, 30, 4, 1])[0], age, 44.0,
        rng.choice([1, 2, 3]), rng.choice([1, 3]), 97 if hired else 31,
        1 if rng.random() < 0.03 else 0, 0, salary, 5, kind,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--linhas", type=int, default=1500, help="movimentações por mês")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    OUT.mkdir(parents=True, exist_ok=True)
    months = [y * 100 + m for y in range(2022, 2027) for m in range(1, 13) if y * 100 + m <= 202610]
    source = OUT / "todos.csv"
    with source.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        for i, month in enumerate(months):
            rows = [movement(rng, month, "MOV") for _ in range(args.linhas)]
            if i:
                rows += [movement(rng, months[i - 1], "FOR") for _ in range(args.linhas // 20)]
                rows += [movement(rng, months[i - 1], "EXC") for _ in range(2)]
            writer.writerows((*row, month) for row in rows)
    con = duckdb.connect()
    con.execute(f"create table t ({SCHEMA}, publicacao integer)")
    con.execute(f"insert into t select * from read_csv('{source.as_posix()}', header=false)")
    for month in months:
        con.execute(
            f"copy (select * exclude (publicacao) from t where publicacao = {month}) "
            f"to '{(OUT / f'caged_{month}.parquet').as_posix()}' (format parquet)"
        )
    con.close()
    source.unlink()
    print(f"{len(months)} meses de dados sinteticos em {OUT}")


if __name__ == "__main__":
    main()
