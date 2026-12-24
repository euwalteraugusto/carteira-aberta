"""Acesso somente leitura ao DuckDB."""

from __future__ import annotations

import datetime
import math
import threading
from decimal import Decimal
from typing import Any

import duckdb

from ..config import Settings
from ..guardrails import validate_readonly_sql


class QueryTimeoutError(ValueError):
    """Consulta interrompida por exceder o tempo máximo."""


def _connect(settings: Settings) -> duckdb.DuckDBPyConnection:
    if not settings.warehouse_path.exists():
        raise FileNotFoundError("Warehouse não encontrado. Rode o dbt build (ver README).")
    # read_only + sem acesso externo (bloqueia read_csv, httpfs e ATTACH de arquivos arbitrários).
    # memory_limit e threads limitam o estrago de uma consulta cara; lock_configuration impede
    # que o SQL altere essas configurações.
    return duckdb.connect(
        str(settings.warehouse_path),
        read_only=True,
        config={
            "enable_external_access": False,
            "memory_limit": settings.sql_memory_limit,
            "threads": 2,
            "lock_configuration": True,
        },
    )


def to_jsonable(value: Any) -> Any:
    """Converte para tipos nativos de JSON, de forma idêntica para respostas novas e em cache.
    NaN e infinito viram None (o JSON padrão não os suporta)."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, (float, Decimal)):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    return str(value)


def run_readonly(settings: Settings, sql: str) -> dict[str, Any]:
    """Valida e executa um SELECT. Retorna colunas, linhas (limitadas) e flag de truncamento."""
    clean = validate_readonly_sql(sql)
    con = _connect(settings)
    # Timeout: interrompe consultas caras em vez de travar o agente. Não é um limite rígido
    # (algumas funções só checam a interrupção ao terminar); o memory_limit complementa.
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
        "rows": [[to_jsonable(c) for c in r] for r in rows],
        "row_count": len(rows),
        "truncated": truncated,
    }


def describe_table(settings: Settings, table: str) -> list[dict[str, str]]:
    allowed = {"fct_emprego", "fct_admissoes_ti"}
    if table not in allowed:
        raise ValueError(f"Tabela não permitida: {table!r}. Permitidas: {sorted(allowed)}")
    con = _connect(settings)
    try:
        rows = con.execute(f"describe {table}").fetchall()
    finally:
        con.close()
    return [{"column": r[0], "type": r[1]} for r in rows]
