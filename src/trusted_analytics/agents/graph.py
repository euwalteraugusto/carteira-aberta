"""Montagem do grafo LangGraph e função de execução."""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from ..mcp_server.tools import AnalyticsTools
from ..memory import InMemoryStore, MemoryStore
from .nodes import Nodes, route_after_critic, route_after_guardrail
from .state import AgentState


def build_graph(
    llm,
    tools: AnalyticsTools | None = None,
    memory: MemoryStore | None = None,
    max_attempts: int = 3,
    checkpointer=None,
):
    nodes = Nodes(llm, tools or AnalyticsTools(), memory or InMemoryStore(), max_attempts)
    g = StateGraph(AgentState)
    for name in (
        "guardrail_in", "recall_memory", "planner", "schema_agent", "sql_agent",
        "critic", "memory_write", "viz_agent", "narrative",
    ):
        g.add_node(name, getattr(nodes, name))

    g.add_edge(START, "guardrail_in")
    g.add_conditional_edges(
        "guardrail_in", route_after_guardrail,
        {"recall_memory": "recall_memory", "narrative": "narrative"},
    )
    g.add_edge("recall_memory", "planner")
    g.add_edge("planner", "schema_agent")
    g.add_edge("schema_agent", "sql_agent")
    g.add_edge("sql_agent", "critic")
    g.add_conditional_edges(
        "critic", route_after_critic,
        {"memory_write": "memory_write", "sql_agent": "sql_agent", "narrative": "narrative"},
    )
    g.add_edge("memory_write", "viz_agent")
    g.add_edge("viz_agent", "narrative")
    g.add_edge("narrative", END)
    return g.compile(checkpointer=checkpointer)


def run_question(graph, question: str, thread_id: str = "default", config: dict | None = None) -> dict[str, Any]:
    """Executa o grafo e devolve um resumo pronto para API/UI/evals."""
    cfg = {"configurable": {"thread_id": thread_id}, **(config or {})}
    state = graph.invoke(
        {"question": question, "attempts": 0, "approved": False, "gave_up": False,
         "critique": "", "blocked": "", "trace": []},
        cfg,
    )
    result = state.get("result") or {}
    return {
        "question": question,
        "answer": state.get("answer", ""),
        "approved": state.get("approved", False),
        "blocked": state.get("blocked", ""),
        "attempts": state.get("attempts", 0),
        "plan": state.get("plan"),
        "sql": state.get("sql", ""),
        "columns": result.get("columns", []),
        "rows": result.get("rows", []),
        "chart": state.get("chart"),
        "trace": state.get("trace", []),
    }
