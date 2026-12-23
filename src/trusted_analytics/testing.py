"""Utilitários de teste: um LLM roteirizado e determinístico.

O prompt de sistema de cada chamada começa com [[role:<papel>]] (ver agents/llm.py), e o
ScriptedLLM responde conforme o papel. Permite testar o grafo sem API, sem custo e sem
variação entre execuções.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from langchain_core.messages import AIMessage

_ROLE = re.compile(r"\[\[role:(\w+)\]\]")

Response = str | Callable[[list[tuple[str, str]]], str]


class ScriptedLLM:
    """`responses` mapeia papel -> lista de respostas (a última se repete) ou função."""

    def __init__(self, responses: dict[str, Response | list[Response]]):
        self._responses = {k: (v if isinstance(v, list) else [v]) for k, v in responses.items()}
        self._cursor: dict[str, int] = {}
        self.calls: list[tuple[str, list[tuple[str, str]]]] = []

    def roles_called(self) -> list[str]:
        return [role for role, _ in self.calls]

    def invoke(self, messages: list[tuple[str, str]], *_: Any, **__: Any) -> AIMessage:
        match = _ROLE.match(messages[0][1])
        if not match:
            raise AssertionError("Chamada sem marcador [[role:...]]")
        role = match.group(1)
        self.calls.append((role, messages))
        if role not in self._responses:
            raise AssertionError(f"ScriptedLLM sem resposta para o papel {role!r}")
        queue = self._responses[role]
        i = self._cursor.get(role, 0)
        self._cursor[role] = i + 1
        item = queue[min(i, len(queue) - 1)]
        return AIMessage(content=item(messages) if callable(item) else item)
