"""Modo offline: um "modelo" roteirizado a partir do golden set.

`good` simula um modelo correto; `degraded` simula uma regressão (prompt ruim/modelo pior).
Serve para validar o próprio harness e o gate de regressão, NÃO mede qualidade de LLM real.
"""

from __future__ import annotations

import json
import re

from ..testing import ScriptedLLM


def _fmt(cell) -> str:
    if isinstance(cell, float):
        return f"{cell:.2f}"
    text = str(cell)
    return text[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}[ T]00:00:00", text) else text


def build_oracle_llm(cases: list[dict], degraded: bool = False) -> ScriptedLLM:
    by_len = sorted(cases, key=lambda c: len(c["question"]), reverse=True)

    def find(messages) -> dict:
        text = messages[1][1]
        for case in by_len:
            if case["question"] in text:
                return case
        raise AssertionError(f"Pergunta fora do golden set: {text[:80]!r}")

    def oracle(messages) -> dict:
        return find(messages).get("oracle") or {"strategy": "sql", "sql": "select 1 as x"}

    def planner(messages) -> str:
        o = oracle(messages)
        if o["strategy"] == "metric":
            if degraded:  # regressão: escolhe sempre a métrica errada
                return json.dumps({"strategy": "metric", "metric": "desligamentos", "dimensions": []})
            return json.dumps({"strategy": "metric", "metric": o["metric"],
                               "dimensions": o.get("dimensions", []),
                               "filters": o.get("filters", {}),
                               "top": o.get("top"), "order": o.get("order")})
        return json.dumps({"strategy": "sql"})

    def sql_agent(messages) -> str:
        o = oracle(messages)
        return json.dumps({"sql": "select 1 as x" if degraded else o.get("sql", "select 1 as x")})

    def narrative(messages) -> str:
        match = re.search(r"Linhas enviadas \(\d+ de \d+\): (.*)", messages[1][1])
        rows = json.loads(match.group(1)) if match else []
        first = ", ".join(_fmt(c) for c in rows[0]) if rows else "sem dados"
        return f"Resultado da consulta: {first}."

    approve = json.dumps({"approved": True, "reason": "ok"})
    return ScriptedLLM(
        {"planner": planner, "sql_agent": sql_agent, "critic": approve, "narrative": narrative}
    )
