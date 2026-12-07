"""MCP server: expõe o catálogo de métricas e o warehouse (somente leitura) como tools.

Executar:  python -m trusted_analytics.mcp_server.server
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from ..config import Settings
from ..semantic import Catalog
from . import warehouse

mcp = FastMCP("trusted-analytics")
_settings = Settings.from_env()
_catalog = Catalog.load()


@mcp.tool()
def list_metrics() -> list[dict]:
    """Lista as métricas oficiais (semantic layer) com descrição, tabela e dimensões permitidas."""
    return [
        {
            "name": m.name,
            "label": m.label,
            "description": m.description,
            "table": m.table,
            "dimensions": list(m.dimensions),
        }
        for m in _catalog.list_metrics()
    ]


@mcp.tool()
def describe_table(table: str) -> list[dict]:
    """Descreve as colunas de uma tabela de fatos (fct_orders ou fct_order_items)."""
    return warehouse.describe_table(_settings, table)


@mcp.tool()
def query_metric(metric: str, dimensions: list[str] | None = None, limit: int = 100) -> dict:
    """Consulta uma métrica do catálogo, opcionalmente agrupada por dimensões permitidas.
    Prefira esta tool a escrever SQL livre: a fórmula vem do catálogo."""
    sql = _catalog.build_query(metric, dimensions, limit)
    return warehouse.run_readonly(_settings, sql)


@mcp.tool()
def run_sql_readonly(sql: str) -> dict:
    """Executa um SELECT/WITH somente leitura (uma instrução, com limite de linhas).
    Use apenas quando nenhuma métrica do catálogo atender à pergunta."""
    return warehouse.run_readonly(_settings, sql)


if __name__ == "__main__":
    mcp.run()
