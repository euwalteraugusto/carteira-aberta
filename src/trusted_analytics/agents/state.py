from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class AgentState(TypedDict, total=False):
    question: str
    clean_question: str  # pergunta após mascaramento de PII
    blocked: str  # motivo, se o guardrail de entrada bloqueou
    memories: list[str]
    plan: dict[str, Any]
    schema_context: dict[str, Any]
    sql: str
    result: dict[str, Any]
    critique: str  # motivo da última reprovação do critic
    attempts: int
    approved: bool
    gave_up: bool
    human_rejected: bool  # o usuário recusou o SQL no portão de aprovação
    chart: dict[str, Any]
    answer: str
    trace: Annotated[list[dict[str, Any]], operator.add]
