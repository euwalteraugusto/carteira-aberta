"""Gera o banco que o AGENTE enxerga: só as tabelas de fatos, sem views de staging.

O dbt grava tudo em data/warehouse/caged.duckdb (staging + marts). O agente, porém, só
precisa de fct_emprego e fct_admissoes_ti. Dar a ele um banco com apenas essas tabelas é a
forma mais forte de allowlist: o que não existe não pode ser lido, nem por um SQL que
passe pelas outras camadas.

Uso:  python scripts/build_agent_db.py   (depois do `dbt build`)
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "warehouse" / "caged.duckdb"
TARGET = ROOT / "data" / "warehouse" / "agent.duckdb"
TABLES = ("fct_emprego", "fct_admissoes_ti")
# Ordenar agrupa valores repetidos, o que reduz bastante o arquivo por compressão.
ORDER = "ocupacao, uf, faixa_etaria, sexo, mes"


def build_agent_db(source: Path = SOURCE, target: Path = TARGET) -> list[str]:
    if not source.exists():
        raise FileNotFoundError(f"{source} não existe. Rode o dbt build primeiro.")
    if target.exists():
        target.unlink()
    quoted = str(source).replace("'", "''")
    con = duckdb.connect(str(target))
    con.execute("SET memory_limit='2GB'")
    try:
        con.execute(f"ATTACH '{quoted}' AS src (READ_ONLY)")
        for table in TABLES:
            con.execute(f"CREATE TABLE {table} AS SELECT * FROM src.main.{table} ORDER BY {ORDER}")
        con.execute("DETACH src")
        return [r[0] for r in con.execute("SELECT table_name FROM duckdb_tables() ORDER BY 1").fetchall()]
    finally:
        con.close()


if __name__ == "__main__":
    try:
        print("Banco do agente criado com:", ", ".join(build_agent_db()))
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(1) from None
