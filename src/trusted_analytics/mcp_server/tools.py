"""Implementação das ferramentas, independente de transporte.

O MCP server (server.py) e os agentes em processo usam esta mesma classe. Erros viram um
dict {"error": ...} em vez de exceção, para que o agente leia o motivo e se corrija.
As mensagens passam por `public_message`: nada de caminhos do servidor para o usuário ou o LLM.
"""

from __future__ import annotations

import logging
import re
from typing import Any

import duckdb

from ..config import Settings
from ..guardrails import SqlGuardError
from ..semantic import Catalog, MetricError
from . import warehouse

log = logging.getLogger(__name__)

_EXPECTED = (SqlGuardError, MetricError, ValueError, FileNotFoundError, duckdb.Error)
_PATH = re.compile(r"(?:[A-Za-z]:[\\/]|(?<![\w)\]])/(?=[\w.-]+/))[^\s'\"|]+")


def public_message(exc: Exception) -> str:
    """Mensagem segura para exibir: sem caminhos de arquivo."""
    return _PATH.sub("<caminho>", str(exc))


def _safe(fn):
    def wrapper(*args, **kwargs) -> dict[str, Any]:
        try:
            return fn(*args, **kwargs)
        except _EXPECTED as exc:
            log.info("erro de ferramenta %s: %s", fn.__name__, exc)
            return {"error": public_message(exc), "error_type": type(exc).__name__}

    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    return wrapper


class AnalyticsTools:
    def __init__(self, settings: Settings | None = None, catalog: Catalog | None = None):
        self.settings = settings or Settings.from_env()
        self.catalog = catalog or Catalog.load()

    def list_metrics(self) -> dict[str, Any]:
        return {
            "metrics": [
                {
                    "name": m.name,
                    "label": m.label,
                    "description": m.description,
                    "table": m.table,
                    "dimensions": list(m.dimensions),
                }
                for m in self.catalog.list_metrics()
            ]
        }

    @_safe
    def describe_table(self, table: str) -> dict[str, Any]:
        return {"table": table, "columns": warehouse.describe_table(self.settings, table)}

    @_safe
    def query_metric(
        self,
        metric: str,
        dimensions: list[str] | None = None,
        limit: int = 100,
        filters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        sql = self.catalog.build_query(metric, dimensions, limit, filters=filters)
        return warehouse.run_readonly(self.settings, sql)

    @_safe
    def run_sql_readonly(self, sql: str) -> dict[str, Any]:
        return warehouse.run_readonly(self.settings, sql)
