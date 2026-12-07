"""Acesso somente leitura ao DuckDB."""

from __future__ import annotations

import threading
from typing import Any

import duckdb

from ..config import Settings
from ..guardrails import validate_readonly_sql


class QueryTimeoutError(ValueError):
    """Consulta interrompida por exceder o tempo máximo."""



def _connect(settings: Settings) -> duckdb.DuckDBPyConnection:
    if not settings.warehouse_path.exists():
        raise FileNotFoundError(
            f"Warehouse não encontrado em {settings.warehouse_path}. "
            "Rode o download do Olist e o `dbt build` (ver README)."
        )
    # read_only + sem acesso externo (bloqueia read_csv/httpfs/ATTACH de arquivos arbitrários)
    return duckdb.connect(
        str(settings.warehouse_path),
        read_only=True,
        config={"enable_external_access": False},
    )


def run_readonly(settings: Settings, sql: str) -> dict[str, Any]:
    """Valida e executa um SELECT. Retorna colunas, linhas (limitadas) e flag de truncamento."""
    clean = validate_readonly_sql(sql)
    con = _connect(settings)
    # Timeout: interrompe consultas caras (ex.: produto cartesiano) em vez de travar o agente.
    timer = threading.Timer(settings.sql_timeout_s, con.interrupt)
    timer.start()
    try:
        cur = con.execute(clean)
        columns = [d[0] for d in cur.description]
        rows = cur.fetchmany(settings.sql_max_rows + 1)
    except duckdb.InterruptException:
        raise QueryTimeoutError(
            f"A consulta excedeu {settings.sql_timeout_s:g}s e foi interrompida. "
            "Simplifique os joins ou filtre mais."
        ) from None
    finally:
        timer.cancel()
        con.close()
    truncated = len(rows) > settings.sql_max_rows
    rows = rows[: settings.sql_max_rows]
    return {
        "sql": clean,
        "columns": columns,
        "rows": [list(r) for r in rows],
        "row_count": len(rows),
        "truncated": truncated,
    }


def describe_table(settings: Settings, table: str) -> list[dict[str, str]]:
    allowed = {"fct_orders", "fct_order_items"}
    if table not in allowed:
        raise ValueError(f"Tabela não permitida: {table!r}. Permitidas: {sorted(allowed)}")
    con = _connect(settings)
    try:
        rows = con.execute(f"describe {table}").fetchall()
    finally:
        con.close()
    return [{"column": r[0], "type": r[1]} for r in rows]
