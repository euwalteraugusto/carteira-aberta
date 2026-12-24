"""MCP server: expõe o catálogo de métricas e o warehouse (somente leitura) como tools.

Executar:  python -m trusted_analytics.mcp_server.server
"""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from .tools import AnalyticsTools

mcp = MCPServer("trusted-analytics")
_tools = AnalyticsTools()


@mcp.tool()
def list_metrics() -> dict:
    """Lista as métricas oficiais (semantic layer) com descrição, tabela e dimensões permitidas."""
    return _tools.list_metrics()


@mcp.tool()
def describe_table(table: str) -> dict:
    """Descreve as colunas de uma tabela de fatos (fct_emprego ou fct_admissoes_ti)."""
    return _tools.describe_table(table)


@mcp.tool()
def query_metric(
    metric: str,
    dimensions: list[str] | None = None,
    limit: int = 100,
    filters: dict | None = None,
) -> dict:
    """Consulta uma métrica do catálogo, opcionalmente agrupada e filtrada por dimensões
    permitidas (ex.: filters={"uf": "SP", "ano": 2026}).
    Prefira esta tool a escrever SQL livre: a fórmula vem do catálogo."""
    return _tools.query_metric(metric, dimensions, limit, filters)


@mcp.tool()
def run_sql_readonly(sql: str) -> dict:
    """Executa um SELECT/WITH somente leitura (uma instrução, com limite de linhas).
    Use apenas quando nenhuma métrica do catálogo atender à pergunta."""
    return _tools.run_sql_readonly(sql)


if __name__ == "__main__":
    mcp.run()
