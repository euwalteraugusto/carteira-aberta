"""Cache de respostas por pergunta normalizada (evita pagar LLM duas vezes pela mesma pergunta).

Observação honesta: é um cache por correspondência normalizada (minúsculas, sem acento,
espaços colapsados), não um cache semântico por embeddings. Perguntas parafraseadas não dão hit.

A normalização NÃO apaga pontuação com significado ("> 100" e "< 100" são perguntas diferentes).
A chave inclui a versão do warehouse, do catálogo de métricas e do provedor de LLM, então
recarregar dados, mudar uma fórmula ou trocar de modelo invalida o cache.
O valor guardado não contém a pergunta original nem o thread_id de quem perguntou antes.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import OrderedDict
from typing import Any, Protocol

from ..config import Settings
from ..semantic import catalog_fingerprint
from .graph import run_question

_NOT_CACHED = {"question", "thread_id", "trace", "pending"}


class AnswerCache(Protocol):
    def get(self, key: str) -> dict[str, Any] | None: ...

    def set(self, key: str, value: dict[str, Any]) -> None: ...


def normalize_question(question: str) -> str:
    text = unicodedata.normalize("NFKD", question)
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"[?!.,;:\s]+$", "", text)  # só pontuação final, que não muda o sentido


def warehouse_version(settings: Settings) -> str:
    try:
        return str(settings.warehouse_path.stat().st_mtime_ns)
    except FileNotFoundError:
        return "no-warehouse"


def cache_key(question: str, version: str) -> str:
    digest = hashlib.sha256(f"{version}|{normalize_question(question)}".encode()).hexdigest()
    return digest[:32]


class InMemoryAnswerCache:
    """Cache em processo com limite de itens (descarta o menos recente)."""

    def __init__(self, max_items: int = 256) -> None:
        self._data: OrderedDict[str, str] = OrderedDict()
        self.max_items = max_items

    def get(self, key: str) -> dict[str, Any] | None:
        raw = self._data.get(key)
        if raw is None:
            return None
        self._data.move_to_end(key)
        return json.loads(raw)

    def set(self, key: str, value: dict[str, Any]) -> None:
        self._data[key] = json.dumps(value, default=str)
        self._data.move_to_end(key)
        while len(self._data) > self.max_items:
            self._data.popitem(last=False)


class RedisAnswerCache:
    def __init__(self, client, ttl_s: int = 3600, namespace: str = "ta:cache"):
        self.r, self.ttl_s, self.ns = client, ttl_s, namespace

    def get(self, key: str) -> dict[str, Any] | None:
        raw = self.r.get(f"{self.ns}:{key}")
        if raw is None:
            return None
        return json.loads(raw.decode() if isinstance(raw, bytes) else raw)

    def set(self, key: str, value: dict[str, Any]) -> None:
        self.r.set(f"{self.ns}:{key}", json.dumps(value, default=str), ex=self.ttl_s)


def run_question_cached(
    graph,
    cache: AnswerCache,
    question: str,
    settings: Settings | None = None,
    version_extra: str = "",
    **kwargs,
) -> dict[str, Any]:
    """Responde do cache quando possível; só respostas aprovadas são armazenadas."""
    version = f"{warehouse_version(settings or Settings.from_env())}|{catalog_fingerprint()}|{version_extra}"
    if not normalize_question(question):
        return {**run_question(graph, question, **kwargs), "cache_hit": False}
    key = cache_key(question, version)
    hit = cache.get(key)
    if hit is not None:
        return {
            **hit,
            "question": question,
            "thread_id": "cache",
            "cache_hit": True,
            "trace": [{"node": "cache", "ms": 0.0, "hit": True}],
        }
    result = run_question(graph, question, **kwargs)
    if result.get("status") == "answered":
        cache.set(key, {k: v for k, v in result.items() if k not in _NOT_CACHED})
    return {**result, "cache_hit": False}
