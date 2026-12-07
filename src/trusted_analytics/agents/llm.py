"""Camada de abstração de LLM (ADR-0004) e utilitário de resposta JSON."""

from __future__ import annotations

import json
import os
import re
from typing import Any


class LlmFormatError(ValueError):
    """O modelo não devolveu o JSON esperado."""


def get_llm(provider: str | None = None):
    """Cria o chat model conforme LLM_PROVIDER (openai_compat | ollama | anthropic)."""
    provider = (provider or os.environ.get("LLM_PROVIDER", "anthropic")).lower()
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5"),
            temperature=0,
            max_tokens=1024,
        )
    if provider == "ollama":
        from langchain_ollama import ChatOllama

        model = os.environ.get("OLLAMA_MODEL")
        if not model:
            raise RuntimeError("Defina OLLAMA_MODEL para usar o provedor ollama.")
        return ChatOllama(
            model=model,
            base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"),
            temperature=0,
        )
    if provider == "openai_compat":
        # Qualquer serviço com API compatível com a da OpenAI: Groq, OpenRouter, Google AI Studio,
        # LM Studio, vLLM... Vários têm plano gratuito (com limite de requisições).
        base_url = os.environ.get("LLM_BASE_URL")
        api_key = os.environ.get("LLM_API_KEY")
        model = os.environ.get("LLM_MODEL")
        if not (base_url and api_key and model):
            raise RuntimeError("Defina LLM_BASE_URL, LLM_API_KEY e LLM_MODEL para openai_compat.")
        from langchain_openai import ChatOpenAI

        # max_retries alto: planos gratuitos devolvem 429 (limite de taxa) com frequência.
        return ChatOpenAI(
            model=model, base_url=base_url, api_key=api_key,
            temperature=0, max_tokens=int(os.environ.get("LLM_MAX_TOKENS", "1024")),
            max_retries=6, timeout=90,
        )
    raise ValueError(f"LLM_PROVIDER desconhecido: {provider!r}")


def content_text(message: Any) -> str:
    """Normaliza o conteúdo de uma resposta (str ou lista de blocos) para texto."""
    content = getattr(message, "content", message)
    if isinstance(content, str):
        return content
    parts = []
    for block in content:
        parts.append(block.get("text", "") if isinstance(block, dict) else str(block))
    return "".join(parts)


def _extract_json(text: str) -> dict[str, Any]:
    """Primeiro objeto JSON válido do texto (tolera prosa e cercas de código ao redor)."""
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            data, _ = decoder.raw_decode(text[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    raise LlmFormatError(f"Sem JSON na resposta: {text[:120]!r}")


def _messages(role: str, system: str, user: str) -> list[tuple[str, str]]:
    # O marcador de papel é inofensivo para modelos reais e permite LLMs roteirizados em testes.
    return [("system", f"[[role:{role}]]\n{system}"), ("human", user)]


def ask_text(llm, role: str, system: str, user: str) -> str:
    return content_text(llm.invoke(_messages(role, system, user))).strip()


def ask_json(llm, role: str, system: str, user: str, retries: int = 1) -> dict[str, Any]:
    """Pede JSON ao modelo; em caso de formato inválido, tenta de novo avisando o erro."""
    last_error: LlmFormatError | None = None
    prompt = user
    for _ in range(retries + 1):
        raw = ask_text(llm, role, system, prompt)
        try:
            return _extract_json(raw)
        except LlmFormatError as exc:
            last_error = exc
            prompt = f"{user}\n\nSua resposta anterior era inválida ({exc}). Responda APENAS com JSON."
    raise last_error  # type: ignore[misc]
