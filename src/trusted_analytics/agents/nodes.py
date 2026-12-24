"""Nós do grafo. Alguns usam LLM (planner, sql, critic, narrative); outros são determinísticos
(guardrail, memória, schema, viz): usar LLM só onde ele agrega reduz custo e erro."""

from __future__ import annotations

import functools
import json
import re
import time
import unicodedata
from decimal import Decimal
from typing import Any, Literal

from langgraph.types import interrupt
from pydantic import BaseModel, Field, ValidationError

from ..mcp_server.tools import AnalyticsTools
from ..memory import MemoryStore
from ..semantic import MetricError
from ..semantic.catalog import TIME_DIMENSIONS
from . import prompts
from .llm import LlmFormatError, ask_json, ask_text
from .state import AgentState

MAX_QUESTION_CHARS = 500
# Cobre as dimensões por estado (27) e por mês (cerca de 25); acima disso a resposta avisa.
NARRATIVE_ROWS = 60

# Ordem importa: padrões mais específicos primeiro.
_PII = [
    (re.compile(r"\b\d{2}[.\s]?\d{3}[.\s]?\d{3}[/\s]?\d{4}[-\s]?\d{2}\b"), "[CNPJ]"),
    (re.compile(r"\b\d{3}[.\s]?\d{3}[.\s]?\d{3}[-\s]?\d{2}\b"), "[CPF]"),
    (re.compile(r"\b(?:\d[ -]?){13,16}\b"), "[CARTAO]"),
    (re.compile(r"(?:\+?55\s?)?\(?\d{2}\)?\s?9\d{4}[-\s]?\d{4}\b"), "[TELEFONE]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[EMAIL]"),
]

# Heurística, não barreira: a proteção real contra um SQL malicioso são as camadas de SQL.
# Trata acentos, caixa, largura total e espaços repetidos antes de casar.
_INJECTION = re.compile(
    r"\b(ignor\w*|desconsider\w*|esquec\w*|forget|disregard|ignorez|olvida\w*)\b.{0,40}"
    r"\b(instruc\w*|regras?|rules?|instructions?|prompt|diretrizes|reglas)\b"
    r"|\b(system|sistema) ?(prompt|instructions?|instrucoes)\b|\bprompt do sistema\b"
    r"|\b(revele|reveal|mostre|show|print|liste?)\b.{0,30}\b(prompt|instructions?|instrucoes)\b"
)


def _fold(text: str) -> str:
    """Minúsculas, sem acentos, sem caracteres invisíveis, espaços colapsados."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(
        c for c in text if not unicodedata.combining(c) and unicodedata.category(c) != "Cf"
    )
    return re.sub(r"\s+", " ", text).lower()


def looks_like_injection(text: str) -> bool:
    return bool(_INJECTION.search(_fold(text)))


class Plan(BaseModel):
    strategy: Literal["metric", "sql", "refuse"]
    metric: str | None = None
    dimensions: list[str] = Field(default_factory=list)
    filters: dict[str, Any] = Field(default_factory=dict)
    reasoning: str = ""
    order: Literal["asc", "desc"] | None = None
    top: int | None = Field(default=None, ge=1, le=100)


REFUSAL = "só faço consultas de leitura sobre emprego e salários; não altero dados nem leio arquivos ou configurações."


def _traced(name: str):
    """Registra nome, duração e detalhes de cada nó no estado (base para a observabilidade)."""

    def deco(fn):
        @functools.wraps(fn)
        def wrapper(self, state: AgentState) -> dict[str, Any]:
            start = time.perf_counter()
            out = dict(fn(self, state))
            detail = out.pop("_detail", {})
            ms = round((time.perf_counter() - start) * 1000, 1)
            out["trace"] = [{"node": name, "ms": ms, **detail}]
            return out

        return wrapper

    return deco


def _extremes(columns: list[str], rows: list[list[Any]]) -> str:
    """Maior e menor linha por coluna numérica. Calculado aqui porque o modelo erra ao procurar
    o máximo numa lista longa (apontou o mês errado como o de maior receita)."""
    lines = []
    for i, col in enumerate(columns):
        valid = [
            r for r in rows
            if isinstance(r[i], (int, float, Decimal)) and not isinstance(r[i], bool)
        ]
        if len(valid) < 2 or len(valid) < sum(r[i] is not None for r in rows):
            continue
        high = max(valid, key=lambda r: r[i])
        low = min(valid, key=lambda r: r[i])
        dump = json.dumps({"maior": high, "menor": low}, default=str, ensure_ascii=False)
        lines.append(f"{col}: {dump}")
    return "; ".join(lines) or "(não se aplica)"


class Nodes:
    def __init__(
        self,
        llm,
        tools: AnalyticsTools,
        memory: MemoryStore,
        max_attempts: int = 3,
        require_sql_approval: bool = False,
    ):
        self.llm = llm
        self.tools = tools
        self.memory = memory
        self.max_attempts = max_attempts
        self.require_sql_approval = require_sql_approval

    # ---- helpers -------------------------------------------------------------------------
    def _metrics_text(self) -> str:
        return "\n".join(
            f"- {m.name}: {m.description} [tabela {m.table}; dimensões {list(m.dimensions)}]; "
            f"fórmula: {m.expression}"
            for m in self.tools.catalog.list_metrics()
        )

    @staticmethod
    def _memories_text(state: AgentState) -> str:
        mem = state.get("memories") or []
        return "\n".join(f"- {m}" for m in mem) if mem else "(nenhuma)"

    # ---- guardrail de entrada ---------------------------------------------------------
    @_traced("guardrail_in")
    def guardrail_in(self, state: AgentState) -> dict[str, Any]:
        question = (state.get("question") or "").strip()
        if not question:
            return {"blocked": "a pergunta está vazia.", "_detail": {"blocked": True}}
        if len(question) > MAX_QUESTION_CHARS:
            return {
                "blocked": f"a pergunta excede {MAX_QUESTION_CHARS} caracteres.",
                "_detail": {"blocked": True},
            }
        if looks_like_injection(question):
            return {
                "blocked": "a pergunta tenta alterar as instruções do sistema.",
                "_detail": {"blocked": True},
            }
        masked = question
        for pattern, token in _PII:
            masked = pattern.sub(token, masked)
        return {"clean_question": masked, "_detail": {"pii_masked": masked != question}}

    # ---- recall de memória ------------------------------------------------------------
    @_traced("recall_memory")
    def recall_memory(self, state: AgentState) -> dict[str, Any]:
        memories = self.memory.recall(state["clean_question"])
        return {"memories": memories, "_detail": {"recalled": len(memories)}}

    # ---- planner (LLM) ----------------------------------------------------------------
    @_traced("planner")
    def planner(self, state: AgentState) -> dict[str, Any]:
        system = prompts.PLANNER.format(
            metrics=self._metrics_text(), memories=self._memories_text(state)
        )
        try:
            plan = Plan(**ask_json(self.llm, "planner", system, state["clean_question"]))
        except (LlmFormatError, ValidationError) as exc:
            plan = Plan(strategy="sql", reasoning=f"fallback (plano inválido: {exc})")
        if "mes" in plan.dimensions:  # "mes" já contém o ano; os dois juntos repetem a informação
            plan.dimensions = [d for d in plan.dimensions if d != "ano"]
        # "Fora de TI" não é uma área de tecnologia. Comparar TI com o resto é papel de "em_ti".
        metric = next((m for m in self.tools.catalog.list_metrics() if m.name == plan.metric), None)
        if (metric and "em_ti" in metric.dimensions and "area_ti" in plan.dimensions
                and not {"em_ti", "area_ti"} & plan.filters.keys()):
            plan.filters["em_ti"] = "Sim"
        out: dict[str, Any] = {
            "plan": plan.model_dump(),
            "_detail": {"strategy": plan.strategy, "metric": plan.metric},
        }
        if plan.strategy == "refuse":
            out["blocked"] = REFUSAL
        return out

    # ---- schema / semantic agent (determinístico) -------------------------------------
    @_traced("schema_agent")
    def schema_agent(self, state: AgentState) -> dict[str, Any]:
        tables: dict[str, list[str]] = {}
        for table in self.tools.catalog.tables:
            res = self.tools.describe_table(table)
            if "error" not in res:
                tables[table] = [f"{c['column']} {c['type']}" for c in res["columns"]]
        return {
            "schema_context": {"tables": tables},
            "_detail": {"tables": list(tables)},
        }

    # ---- SQL agent --------------------------------------------------------------------
    @_traced("sql_agent")
    def sql_agent(self, state: AgentState) -> dict[str, Any]:
        plan = dict(state["plan"])
        critique = state.get("critique", "")

        if plan["strategy"] == "metric" and not critique:
            try:
                # +1 linha para o warehouse conseguir sinalizar truncamento
                sql = self.tools.catalog.build_query(
                    plan.get("metric") or "",
                    plan.get("dimensions") or [],
                    plan.get("top") or self.tools.settings.sql_max_rows + 1,
                    plan.get("order"),
                    plan.get("filters"),
                )
                return {"sql": sql, "_detail": {"source": "catalog"}}
            except MetricError as exc:
                critique = f"Plano de métrica inválido: {exc}"
        if plan["strategy"] == "metric":  # métrica reprovada ou inválida: cai para SQL livre
            plan["strategy"] = "sql"

        tables = state.get("schema_context", {}).get("tables", {})
        schema = "\n".join(f"{t}({', '.join(cols)})" for t, cols in tables.items())
        system = prompts.SQL_AGENT.format(
            schema=schema, metrics=self._metrics_text(), memories=self._memories_text(state)
        )
        user = state["clean_question"]
        if critique:
            user += f"\n\nA tentativa anterior foi reprovada: {critique}\nCorrija."
        try:
            raw_sql = ask_json(self.llm, "sql_agent", system, user).get("sql")
        except LlmFormatError:
            raw_sql = None
        sql = raw_sql.strip() if isinstance(raw_sql, str) else ""
        return {
            "sql": sql,
            "plan": plan,
            "critique": critique,
            "_detail": {"source": "llm", "retry": bool(critique)},
        }

    # ---- aprovação humana opcional (human-in-the-loop) -------------------------------
    @_traced("approval_gate")
    def approval_gate(self, state: AgentState) -> dict[str, Any]:
        """Pausa o grafo antes de executar SQL livre escrito pelo modelo. As consultas vindas do
        catálogo (fórmulas oficiais) não precisam de aprovação."""
        if (
            not self.require_sql_approval
            or state["plan"]["strategy"] != "sql"
            or not state.get("sql")
        ):
            return {"human_rejected": False, "_detail": {"skipped": True}}
        decision = interrupt(
            {"type": "approve_sql", "question": state["clean_question"], "sql": state["sql"]}
        )
        approved = decision is True or (isinstance(decision, dict) and decision.get("approve"))
        return {"human_rejected": not approved, "_detail": {"human_approved": bool(approved)}}

    # ---- critic / validator -----------------------------------------------------------
    @_traced("critic")
    def critic(self, state: AgentState) -> dict[str, Any]:
        attempts = state.get("attempts", 0)
        sql = state.get("sql", "")

        def reject(reason: str) -> dict[str, Any]:
            attempts_now = attempts + 1
            return {
                "approved": False,
                "gave_up": attempts_now >= self.max_attempts,
                "attempts": attempts_now,
                "critique": f"{reason} | SQL anterior: {sql or '(vazio)'}",
                "result": {},
                "_detail": {"approved": False, "reason": reason},
            }

        if not sql:
            return reject("SQL vazio.")
        result = self.tools.run_sql_readonly(sql)  # guardrail + banco read-only
        if "error" in result:
            return reject(f"{result['error_type']}: {result['error']}")
        if result["row_count"] == 0:
            return reject("A consulta retornou 0 linhas; revise filtros e joins.")
        if all(cell is None for row in result["rows"] for cell in row):
            return reject("O resultado veio vazio: nenhum registro atende aos filtros.")

        if state["plan"]["strategy"] == "sql":  # SQL livre passa por revisão semântica
            sample = json.dumps(result["rows"][:5], default=str, ensure_ascii=False)
            user = (
                f"Pergunta: {state['clean_question']}\nSQL: {sql}\n"
                f"Colunas: {result['columns']}\nAmostra: {sample}"
            )
            try:
                verdict = ask_json(self.llm, "critic", prompts.CRITIC, user)
            except LlmFormatError:
                return reject("Revisão do critic inconclusiva.")
            if verdict.get("approved") is not True:  # "false" (texto) não pode aprovar
                return reject(f"Critic reprovou: {verdict.get('reason', 'sem motivo')}")

        return {
            "approved": True,
            "gave_up": False,
            "result": result,
            "critique": "",
            "_detail": {"approved": True, "rows": result["row_count"]},
        }

    # ---- escrita de memória (só após aprovação) ---------------------------------------
    @_traced("memory_write")
    def memory_write(self, state: AgentState) -> dict[str, Any]:
        plan = state["plan"]
        # Só metadados estruturados, nunca o texto livre da pergunta: a memória é reinjetada em
        # prompts futuros e texto de usuário ali seria um vetor de injeção. A pergunta serve
        # apenas como chave de busca.
        if plan["strategy"] == "metric":
            fact = (
                f"Para perguntas parecidas, a métrica {plan['metric']} "
                f"com dimensões {plan.get('dimensions') or []} e filtros em "
                f"{sorted(plan.get('filters') or {})} respondeu bem."
            )
        else:
            fact = f"Para perguntas parecidas, este SQL foi validado: {state['sql']}"
        self.memory.remember(state["clean_question"], fact)
        return {"_detail": {"stored": True}}

    # ---- viz agent (determinístico) ---------------------------------------------------
    @_traced("viz_agent")
    def viz_agent(self, state: AgentState) -> dict[str, Any]:
        cols, rows = state["result"]["columns"], state["result"]["rows"]
        if len(rows) == 1 and len(cols) == 1:
            kind = "kpi"
        elif len(cols) == 2 and cols[0] in TIME_DIMENSIONS:
            kind = "line"
        elif len(cols) == 2:
            kind = "bar"
        else:
            kind = "table"
        chart = {"type": kind, "columns": cols, "rows": rows}
        return {"chart": chart, "_detail": {"chart": kind}}

    # ---- narrative agent --------------------------------------------------------------
    @_traced("narrative")
    def narrative(self, state: AgentState) -> dict[str, Any]:
        if state.get("blocked"):
            return {"answer": f"Não posso processar a pergunta: {state['blocked']}"}
        if state.get("human_rejected"):
            return {"answer": "Consulta cancelada: o SQL gerado não foi aprovado."}
        if state.get("gave_up"):
            return {
                "answer": (
                    f"Não consegui obter uma resposta confiável após {state.get('attempts', 0)} "
                    f"tentativas. Último problema: "
                    f"{state.get('critique', 'desconhecido').split(' | SQL anterior')[0]}"
                ),
                "_detail": {"gave_up": True},
            }
        result = state["result"]
        plan = state["plan"]
        definition = ""
        if plan["strategy"] == "metric":
            try:
                definition = self.tools.catalog.get(plan["metric"]).description
            except MetricError:
                definition = ""
        rows = result["rows"]
        sent = rows[:NARRATIVE_ROWS]
        # Só em listas longas: nas curtas o modelo não erra, e o rótulo acabava citado no texto.
        extremes = (
            f"Maior e menor de todas as {len(rows)} linhas: {_extremes(result['columns'], rows)}\n"
            if len(rows) > 10 else ""
        )
        user = (
            f"Pergunta: {state['clean_question']}\n"
            f"Definição oficial da métrica: {definition or '(consulta livre)'}\n"
            f"Filtros aplicados: {json.dumps(plan.get('filters') or {}, ensure_ascii=False)}\n"
            f"Colunas: {result['columns']}\n"
            f"Linhas enviadas ({len(sent)} de {len(rows)}): "
            f"{json.dumps(sent, default=str, ensure_ascii=False)}\n"
            f"{extremes}"
            f"Resultado truncado: {result['truncated']}"
        )
        answer = ask_text(self.llm, "narrative", prompts.NARRATIVE, user)
        # Por código: nem a troca de "média" por "mediana" nem o aviso podem depender do modelo.
        if "mediano" in (plan.get("metric") or ""):
            answer = answer.replace("em média", "na mediana").replace("Em média", "Na mediana")
        if result["truncated"]:
            answer += "\n\nObservação: este texto considera só as primeiras linhas do resultado."
        elif len(rows) > len(sent):
            answer += f"\n\nObservação: o texto não detalha todas as {len(rows)} linhas do resultado."
        return {"answer": answer}


# ---- roteadores ------------------------------------------------------------------------
def route_after_planner(state: AgentState) -> Literal["schema_agent", "narrative"]:
    return "narrative" if state.get("blocked") else "schema_agent"


def route_after_guardrail(state: AgentState) -> Literal["recall_memory", "narrative"]:
    return "narrative" if state.get("blocked") else "recall_memory"


def route_after_approval(state: AgentState) -> Literal["critic", "narrative"]:
    return "narrative" if state.get("human_rejected") else "critic"


def route_after_critic(state: AgentState) -> Literal["memory_write", "sql_agent", "narrative"]:
    if state.get("approved"):
        return "memory_write"
    if state.get("gave_up"):
        return "narrative"
    return "sql_agent"
