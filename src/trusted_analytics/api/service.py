"""Serviço de aplicação: monta grafo, memória e cache a partir do ambiente."""

from __future__ import annotations

import logging
import os
import threading
import uuid
from typing import Any

from ..agents import build_graph, resume_question, run_question
from ..agents.cache import (
    AnswerCache,
    InMemoryAnswerCache,
    RedisAnswerCache,
    normalize_question,
    run_question_cached,
)
from ..agents.nodes import looks_like_injection
from ..config import Settings
from ..evals.oracle import build_oracle_llm
from ..evals.runner import load_golden
from ..insights import build_insights
from ..mcp_server.tools import AnalyticsTools
from ..memory import InMemoryStore, MemoryStore
from ..memory.redis_store import RedisMemoryStore
from ..observability import langfuse_callbacks

log = logging.getLogger(__name__)


def connect_redis(url: str | None):
    """Devolve um cliente Redis se o servidor responder; senão None (fallback em memória)."""
    if not url:
        return None
    try:
        import redis

        client = redis.Redis.from_url(url, decode_responses=True, socket_connect_timeout=1)
        client.ping()
        return client
    except Exception as exc:  # noqa: BLE001  servidor ausente, redis não instalado, etc.
        log.warning("Redis indisponível (%s); usando memória e cache em processo.", exc)
        return None


class ResilientMemory:
    """Se o Redis cair no meio da execução, a memória deixa de ajudar mas não derruba a resposta."""

    def __init__(self, inner: MemoryStore):
        self.inner = inner

    def recall(self, question: str, k: int = 3) -> list[str]:
        try:
            return self.inner.recall(question, k)
        except Exception:
            log.exception("Falha ao ler a memória; seguindo sem ela.")
            return []

    def remember(self, question: str, fact: str) -> None:
        try:
            self.inner.remember(question, fact)
        except Exception:
            log.exception("Falha ao gravar a memória; ignorando.")


class ResilientCache:
    def __init__(self, inner: AnswerCache):
        self.inner = inner

    def get(self, key: str) -> dict[str, Any] | None:
        try:
            return self.inner.get(key)
        except Exception:
            log.exception("Falha ao ler o cache; tratando como miss.")
            return None

    def set(self, key: str, value: dict[str, Any]) -> None:
        try:
            self.inner.set(key, value)
        except Exception:
            log.exception("Falha ao gravar o cache; ignorando.")


class AgentService:
    def __init__(
        self,
        llm,
        provider: str,
        tools: AnalyticsTools | None = None,
        memory: MemoryStore | None = None,
        cache: AnswerCache | None = None,
        settings: Settings | None = None,
        backend: str = "memory",
    ):
        self.provider = provider
        self.backend = backend
        self.settings = settings or Settings.from_env()
        self.tools = tools or AnalyticsTools(self.settings)
        self.memory = ResilientMemory(memory or InMemoryStore())
        self.cache = ResilientCache(cache or InMemoryAnswerCache())
        self.graph = build_graph(llm, self.tools, self.memory)
        self.graph_hitl = build_graph(llm, self.tools, self.memory, require_sql_approval=True)
        self._locks: dict[str, threading.Lock] = {}
        self._insights: dict[str, Any] | None = None
        self._locks_guard = threading.Lock()
        # modo demo: só perguntas do golden set (comparação normalizada -> pergunta canônica)
        self._demo_questions = (
            {normalize_question(c["question"]): c["question"]
             for c in load_golden() if c["kind"] == "answer"}
            if provider == "demo"
            else None
        )

    @classmethod
    def from_env(cls) -> AgentService:
        provider = os.environ.get("LLM_PROVIDER", "demo").lower()
        if provider == "demo":
            llm = build_oracle_llm(load_golden())
        else:
            from ..agents.llm import get_llm

            llm = get_llm(provider)
        redis_client = connect_redis(os.environ.get("REDIS_URL"))
        memory = RedisMemoryStore(redis_client) if redis_client else InMemoryStore()
        cache = RedisAnswerCache(redis_client) if redis_client else InMemoryAnswerCache()
        return cls(llm, provider, memory=memory, cache=cache,
                   backend="redis" if redis_client else "memory")

    def examples(self) -> list[str]:
        return [c["question"] for c in load_golden() if c["kind"] == "answer"]

    def insights(self) -> dict[str, Any]:
        """Achados do painel; calculados uma vez, porque o banco é somente leitura."""
        if self._insights is None:
            self._insights = build_insights(self.tools)
        return self._insights

    def _config(self) -> dict | None:
        callbacks = langfuse_callbacks()
        return {"callbacks": callbacks} if callbacks else None

    def _thread_lock(self, thread_id: str) -> threading.Lock:
        with self._locks_guard:
            return self._locks.setdefault(thread_id, threading.Lock())

    def _forget(self, thread_id: str) -> None:
        """Libera o estado de uma execução concluída (o InMemorySaver nunca esquece sozinho)."""
        self.graph_hitl.checkpointer.delete_thread(thread_id)
        with self._locks_guard:
            self._locks.pop(thread_id, None)

    def ask(self, question: str, require_approval: bool = False) -> dict[str, Any]:
        if self._demo_questions is not None:
            canonical = self._demo_questions.get(normalize_question(question))
            if canonical:
                question = canonical
            elif not looks_like_injection(question):  # o guardrail de entrada ainda responde
                return self._unsupported(question)
        if require_approval:
            result = run_question(self.graph_hitl, question, config=self._config())
            if result["status"] != "pending_approval":
                self._forget(result["thread_id"])
            return result
        return run_question_cached(
            self.graph, self.cache, question, self.settings,
            version_extra=self.provider, config=self._config(),
        )

    def approve(self, thread_id: str, approve: bool) -> dict[str, Any]:
        cfg = {"configurable": {"thread_id": thread_id}}
        with self._thread_lock(thread_id):  # duas aprovações simultâneas não reexecutam o grafo
            # get_state em thread desconhecida criaria uma entrada vazia no InMemorySaver
            # (vazamento por thread_id aleatório); por isso a checagem de existência vem antes.
            known = thread_id in self.graph_hitl.checkpointer.storage
            if not known or not self.graph_hitl.get_state(cfg).next:
                raise KeyError(thread_id)
            result = resume_question(self.graph_hitl, thread_id, approve, config=self._config())
            if result["status"] != "pending_approval":
                self._forget(thread_id)
            return result

    def _unsupported(self, question: str) -> dict[str, Any]:
        return {
            "status": "unsupported_in_demo", "thread_id": uuid.uuid4().hex, "question": question,
            "answer": "O modo demo só responde às perguntas de exemplo. Configure LLM_PROVIDER "
                      "(anthropic ou ollama) para perguntas livres.",
            "approved": False, "blocked": "", "attempts": 0, "plan": None, "sql": "",
            "pending": None, "columns": [], "rows": [], "chart": None, "trace": [],
            "cache_hit": False,
        }
