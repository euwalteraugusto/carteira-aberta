"""Serviço de aplicação: monta grafo, memória e cache a partir do ambiente."""

from __future__ import annotations

import logging
import os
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
        self.memory = memory or InMemoryStore()
        self.cache = cache or InMemoryAnswerCache()
        self.graph = build_graph(llm, self.tools, self.memory)
        self.graph_hitl = build_graph(llm, self.tools, self.memory, require_sql_approval=True)
        # modo demo: só perguntas do golden set (comparação normalizada -> pergunta canônica)
        self._demo_questions = (
            {normalize_question(c["question"]): c["question"]
             for c in load_golden() if c["kind"] == "answer"}
            if provider == "demo"
            else None
        )

    @classmethod
    def from_env(cls) -> AgentService:
        provider = os.environ.get("LLM_PROVIDER", "anthropic").lower()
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

    def _config(self) -> dict | None:
        callbacks = langfuse_callbacks()
        return {"callbacks": callbacks} if callbacks else None

    def ask(self, question: str, require_approval: bool = False) -> dict[str, Any]:
        if self._demo_questions is not None:
            canonical = self._demo_questions.get(normalize_question(question))
            if canonical:
                question = canonical
            elif not looks_like_injection(question):  # o guardrail de entrada ainda responde
                return self._unsupported(question)
        if require_approval:
            return run_question(self.graph_hitl, question, config=self._config())
        return run_question_cached(
            self.graph, self.cache, question, self.settings, config=self._config()
        )

    def approve(self, thread_id: str, approve: bool) -> dict[str, Any]:
        cfg = {"configurable": {"thread_id": thread_id}}
        if not self.graph_hitl.get_state(cfg).next:
            raise KeyError(thread_id)
        return resume_question(self.graph_hitl, thread_id, approve, config=self._config())

    def _unsupported(self, question: str) -> dict[str, Any]:
        return {
            "status": "unsupported_in_demo", "thread_id": uuid.uuid4().hex, "question": question,
            "answer": "O modo demo só responde às perguntas de exemplo. Configure LLM_PROVIDER "
                      "(anthropic ou ollama) para perguntas livres.",
            "approved": False, "blocked": "", "attempts": 0, "plan": None, "sql": "",
            "pending": None, "columns": [], "rows": [], "chart": None, "trace": [],
            "cache_hit": False,
        }
