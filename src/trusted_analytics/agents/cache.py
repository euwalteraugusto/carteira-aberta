"""Cache de respostas por pergunta normalizada (evita pagar LLM duas vezes pela mesma pergunta).

Observação honesta: é um cache por correspondência normalizada (minúsculas, sem acento nem
pontuação), não um cache semântico por embeddings. Perguntas parafraseadas não dão hit.
A chave inclui a versão do warehouse, então recarregar os dados invalida o cache.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any, Protocol

from ..config import Settings
from .graph import run_question


class AnswerCache(Protocol):
    def get(self, key: str) -> dict[str, Any] | None: ...

    def set(self, key: str, value: dict[str, Any]) -> None: ...


def normalize_question(question: str) -> str:
    text = unicodedata.normalize("NFKD", question.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def warehouse_version(settings: Settings) -> str:
    try:
        return str(settings.warehouse_path.stat().st_mtime_ns)
    except FileNotFoundError:
        return "no-warehouse"


def cache_key(question: str, version: str) -> str:
    digest = hashlib.sha256(f"{version}|{normalize_question(question)}".encode()).hexdigest()
    return digest[:32]


class InMemoryAnswerCache:
    def __init__(self) -> None:
        self._data: dict[str, str] = {}

    def get(self, key: str) -> dict[str, Any] | None:
        raw = self._data.get(key)
        return json.loads(raw) if raw else None

    def set(self, key: str, value: dict[str, Any]) -> None:
        self._data[key] = json.dumps(value, default=str)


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
    graph, cache: AnswerCache, question: str, settings: Settings | None = None, **kwargs
) -> dict[str, Any]:
    """Responde do cache quando possível; só respostas aprovadas são armazenadas."""
    key = cache_key(question, warehouse_version(settings or Settings.from_env()))
    hit = cache.get(key)
    if hit is not None:
        return {**hit, "cache_hit": True, "trace": [{"node": "cache", "ms": 0.0, "hit": True}]}
    result = run_question(graph, question, **kwargs)
    if result.get("status") == "answered":
        cache.set(key, {k: v for k, v in result.items() if k != "trace"})
    return {**result, "cache_hit": False}
