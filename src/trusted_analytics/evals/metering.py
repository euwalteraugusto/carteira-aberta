"""Medição de chamadas e tokens de um LLM."""

from __future__ import annotations


class MeteredLLM:
    """Envolve um chat model e acumula nº de chamadas e tokens (quando o provedor informa)."""

    def __init__(self, llm):
        self._llm = llm
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0

    def invoke(self, messages, *args, **kwargs):
        response = self._llm.invoke(messages, *args, **kwargs)
        self.calls += 1
        usage = getattr(response, "usage_metadata", None) or {}
        self.input_tokens += usage.get("input_tokens", 0)
        self.output_tokens += usage.get("output_tokens", 0)
        return response
