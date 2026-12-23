"""Interface de memória e implementação simples em processo.

A implementação em Redis (redis_store.py) segue o mesmo protocolo; mem0 é evolução planejada.
"""

from __future__ import annotations

import re
from typing import Protocol

_WORD = re.compile(r"\w+", re.UNICODE)


class MemoryStore(Protocol):
    def recall(self, question: str, k: int = 3) -> list[str]: ...

    def remember(self, question: str, fact: str) -> None: ...


def _tokens(text: str) -> set[str]:
    return {w.lower() for w in _WORD.findall(text) if len(w) > 2}


class InMemoryStore:
    """Memória de longo prazo ingênua: ranqueia fatos por sobreposição de palavras."""

    def __init__(self) -> None:
        self._items: list[tuple[set[str], str]] = []

    def recall(self, question: str, k: int = 3) -> list[str]:
        q = _tokens(question)
        scored = [(len(q & toks), fact) for toks, fact in self._items]
        scored = [s for s in scored if s[0] > 0]
        scored.sort(key=lambda s: s[0], reverse=True)
        return [fact for _, fact in scored[:k]]

    def remember(self, question: str, fact: str) -> None:
        if all(fact != existing for _, existing in self._items):
            self._items.append((_tokens(question), fact))
