"""Montagem do grafo LangGraph e funções de execução."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from ..mcp_server.tools import AnalyticsTools
from ..memory import InMemoryStore, MemoryStore
from .nodes import (
    Nodes,
    route_after_approval,
    route_after_critic,
    route_after_guardrail,
    route_after_planner,
)
from .state import AgentState

log = logging.getLogger(__name__)

INTERNAL_ERROR = "Ocorreu um erro interno ao processar a pergunta. Tente novamente em instantes."


def build_graph(
    llm,
    tools: AnalyticsTools | None = None,
    memory: MemoryStore | None = None,
    max_attempts: int = 3,
    checkpointer=None,
    require_sql_approval: bool = False,
):
    """Monta o grafo. Com `require_sql_approval`, SQL livre pausa para aprovação humana
    (exige checkpointer; usa InMemorySaver se nenhum for informado)."""
    if require_sql_approval and checkpointer is None:
        checkpointer = InMemorySaver()
    nodes = Nodes(
        llm, tools or AnalyticsTools(), memory or InMemoryStore(), max_attempts, require_sql_approval
    )
    g = StateGraph(AgentState)
    for name in (
        "guardrail_in", "recall_memory", "planner", "schema_agent", "sql_agent",
        "approval_gate", "critic", "memory_write", "viz_agent", "narrative",
    ):
        g.add_node(name, getattr(nodes, name))

    g.add_edge(START, "guardrail_in")
    g.add_conditional_edges(
        "guardrail_in", route_after_guardrail,
        {"recall_memory": "recall_memory", "narrative": "narrative"},
    )
    g.add_edge("recall_memory", "planner")
    g.add_conditional_edges(
        "planner", route_after_planner,
        {"schema_agent": "schema_agent", "narrative": "narrative"},
    )
    g.add_edge("schema_agent", "sql_agent")
    g.add_edge("sql_agent", "approval_gate")
    g.add_conditional_edges(
        "approval_gate", route_after_approval, {"critic": "critic", "narrative": "narrative"}
    )
    g.add_conditional_edges(
        "critic", route_after_critic,
        {"memory_write": "memory_write", "sql_agent": "sql_agent", "narrative": "narrative"},
    )
    g.add_edge("memory_write", "viz_agent")
    g.add_edge("viz_agent", "narrative")
    g.add_edge("narrative", END)
    return g.compile(checkpointer=checkpointer)


def _summarize(state: dict[str, Any], question: str, thread_id: str) -> dict[str, Any]:
    result = state.get("result") or {}
    interrupts = state.get("__interrupt__")
    if state.get("error"):
        status = "error"
    elif interrupts:
        status = "pending_approval"
    elif state.get("blocked"):
        status = "blocked"
    elif state.get("human_rejected"):
        status = "rejected"
    elif state.get("approved"):
        status = "answered"
    else:
        status = "failed"
    return {
        "status": status,
        "error_type": state.get("error_type", ""),
        "thread_id": thread_id,
        "question": question,
        "answer": state.get("answer", ""),
        "approved": state.get("approved", False),
        "blocked": state.get("blocked", ""),
        "attempts": state.get("attempts", 0),
        "plan": state.get("plan"),
        "sql": state.get("sql", ""),
        "pending": interrupts[0].value if interrupts else None,
        "columns": result.get("columns", []),
        "rows": result.get("rows", []),
        "chart": state.get("chart"),
        "trace": state.get("trace", []),
    }


def run_question(
    graph, question: str, thread_id: str | None = None, config: dict | None = None
) -> dict[str, Any]:
    """Executa o grafo e devolve um resumo pronto para API/UI/evals.

    Cada pergunta usa um thread_id novo por padrão (o estado não vaza entre perguntas)."""
    thread_id = thread_id or uuid.uuid4().hex
    cfg = {"configurable": {"thread_id": thread_id}, **(config or {})}
    try:
        state = graph.invoke(
            {"question": question, "attempts": 0, "approved": False, "gave_up": False,
             "human_rejected": False, "critique": "", "blocked": "", "trace": []},
            cfg,
        )
    except Exception as exc:
        log.exception("Falha ao executar o grafo")
        state = {"question": question, "answer": INTERNAL_ERROR, "error": True,
                 "error_type": type(exc).__name__}
    return _summarize(state, question, thread_id)


def resume_question(
    graph, thread_id: str, approve: bool, config: dict | None = None
) -> dict[str, Any]:
    """Retoma uma execução pausada no portão de aprovação."""
    cfg = {"configurable": {"thread_id": thread_id}, **(config or {})}
    try:
        state = graph.invoke(Command(resume=bool(approve)), cfg)
    except Exception:
        log.exception("Falha ao retomar o grafo")
        state = {"answer": INTERNAL_ERROR, "error": True}
    return _summarize(state, state.get("question", ""), thread_id)
