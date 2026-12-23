"""Observabilidade opcional com Langfuse (ADR-0002).

Ativa só se LANGFUSE_PUBLIC_KEY e LANGFUSE_SECRET_KEY estiverem definidas e o pacote
`langfuse` instalado. Caso contrário devolve lista vazia e nada muda no comportamento.
"""

from __future__ import annotations

import logging
import os

log = logging.getLogger(__name__)


def langfuse_enabled() -> bool:
    return bool(os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"))


def langfuse_callbacks() -> list:
    if not langfuse_enabled():
        return []
    try:
        from langfuse.langchain import CallbackHandler
    except ModuleNotFoundError:
        log.warning("Chaves do Langfuse definidas, mas o pacote langfuse não está instalado.")
        return []
    return [CallbackHandler()]


def flush_langfuse() -> None:
    if not langfuse_enabled():
        return
    try:
        from langfuse import get_client

        get_client().flush()
    except Exception:  # observabilidade nunca derruba a aplicação
        log.exception("Falha ao enviar traces ao Langfuse.")
