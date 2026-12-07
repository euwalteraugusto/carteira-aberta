"""Memória de longo prazo persistida em Redis (índice invertido simples por palavra).

Estrutura:  {ns}:item:{id} -> hash {fact}   |   {ns}:tok:{palavra} -> set de ids
Aceita qualquer cliente compatível com redis-py (inclusive fakeredis nos testes).
Para busca semântica com embeddings, a evolução natural é Redis Stack (RediSearch) ou mem0;
esta versão evita depender de um modelo de embeddings.
"""

from __future__ import annotations

import hashlib
from collections import Counter

from .base import _tokens


def _s(value) -> str:
    return value.decode() if isinstance(value, bytes) else value


class RedisMemoryStore:
    def __init__(self, client, namespace: str = "ta:mem", ttl_s: int | None = None):
        self.r = client
        self.ns = namespace
        self.ttl_s = ttl_s

    def _item_key(self, item_id: str) -> str:
        return f"{self.ns}:item:{item_id}"

    def remember(self, question: str, fact: str) -> None:
        item_id = hashlib.sha1(fact.encode("utf-8")).hexdigest()[:16]
        key = self._item_key(item_id)
        if self.r.exists(key):
            return
        pipe = self.r.pipeline()
        pipe.hset(key, mapping={"fact": fact})
        if self.ttl_s:
            pipe.expire(key, self.ttl_s)
        for token in _tokens(question):
            pipe.sadd(f"{self.ns}:tok:{token}", item_id)
        pipe.execute()

    def recall(self, question: str, k: int = 3) -> list[str]:
        scores: Counter[str] = Counter()
        for token in _tokens(question):
            for item_id in self.r.smembers(f"{self.ns}:tok:{token}"):
                scores[_s(item_id)] += 1
        facts: list[str] = []
        for item_id, _ in scores.most_common(k * 2):  # margem para itens expirados
            fact = self.r.hget(self._item_key(item_id), "fact")
            if fact is not None:
                facts.append(_s(fact))
            if len(facts) == k:
                break
        return facts
