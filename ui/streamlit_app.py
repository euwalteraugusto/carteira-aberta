"""Painel Streamlit: achados prontos primeiro, perguntas livres depois.

Dois modos:
- API_URL definida: fala com a API HTTP (uso local, com a API em outro processo);
- sem API_URL: roda tudo no mesmo processo (hospedagem gratuita, que só executa um arquivo).

Executar:  streamlit run ui/streamlit_app.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import altair as alt
import httpx
import pandas as pd
import streamlit as st

API_URL = os.environ.get("API_URL", "")
SOURCE = "Novo CAGED (Ministério do Trabalho e Emprego)"
REPO = "https://github.com/euwalteraugusto/trusted-analytics-agent"
BLUE = "#257de0"
SUGGESTIONS = [
    ("Que parcela das contratações em tecnologia foi para jovens de 18 a 24 anos em cada ano, "
    "de janeiro a outubro?"),
    "Quanto ganha um cientista de dados contratado em São Paulo em 2026? Use a mediana.",
    ("Homens e mulheres entram ganhando igual como analista de desenvolvimento de sistemas em "
    "2026? Compare as medianas."),
    "Quais as 5 ocupações de tecnologia com maior salário mediano de contratação em 2026?",
]


class HttpBackend:
    def _call(self, method: str, path: str, payload: dict | None = None) -> dict:
        fn = httpx.post if method == "post" else httpx.get
        kwargs = {"json": payload} if payload is not None else {}
        if os.environ.get("API_KEY"):
            kwargs["headers"] = {"X-API-Key": os.environ["API_KEY"]}
        resp = fn(f"{API_URL}{path}", timeout=180, **kwargs)
        resp.raise_for_status()
        return resp.json()

    def status(self) -> dict:
        return self._call("get", "/status")

    def insights(self) -> dict:
        return self._call("get", "/insights")

    def ask(self, question: str, approval: bool) -> dict:
        return self._call("post", "/ask", {"question": question, "require_approval": approval})

    def approve(self, thread_id: str, ok: bool) -> dict:
        return self._call("post", "/approve", {"thread_id": thread_id, "approve": ok})


class LocalBackend:
    def __init__(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
        from trusted_analytics.api.service import AgentService

        self.svc = AgentService.from_env()

    def status(self) -> dict:
        return {"provider": self.svc.provider, "memory_backend": self.svc.backend}

    def insights(self) -> dict:
        return self.svc.insights()

    def ask(self, question: str, approval: bool) -> dict:
        return self.svc.ask(question, approval)

    def approve(self, thread_id: str, ok: bool) -> dict:
        return self.svc.approve(thread_id, ok)


@st.cache_resource(show_spinner="Abrindo os dados...")
def local_backend() -> LocalBackend:
    return LocalBackend()


def number(value, decimals: int = 2) -> str:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return str(value)
    text = f"{value:,.{decimals}f}" if value % 1 else f"{value:,.0f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def bars(df: pd.DataFrame, vertical: bool = False) -> alt.LayerChart:
    """Barras com o valor escrito. sort=None mantém a ordem da consulta (o ranking)."""
    label, value = df.columns
    top, low = max(df[value].max(), 0), min(df[value].min(), 0)
    decimals = 0 if top >= 1000 else 1 if top >= 1 else 3
    df = df.assign(texto=df[value].map(lambda v: number(v, decimals)))
    room = (top - low) * 0.18  # espaço para o texto não ser cortado nem cair sobre a barra
    scale = alt.Scale(domain=[low - room if low < 0 else 0, top + room])
    cat = alt.X if vertical else alt.Y
    num = alt.Y if vertical else alt.X
    axis = alt.Axis(labelLimit=230, labelAngle=0, title=None)
    enc = {
        "x" if vertical else "y": cat(f"{label}:N", sort=None, axis=axis),
        "y" if vertical else "x": num(f"{value}:Q", axis=None, scale=scale),
        "tooltip": [alt.Tooltip(f"{label}:N"), alt.Tooltip("texto:N", title=value)],
    }
    base = alt.Chart(df).encode(**enc)
    if vertical:
        text = base.mark_text(dy=-8).encode(text="texto:N")
    else:
        text = base.transform_filter(alt.datum[value] >= 0).mark_text(align="left", dx=4).encode(
            text="texto:N"
        ) + base.transform_filter(alt.datum[value] < 0).mark_text(align="right", dx=-4).encode(
            text="texto:N"
        )
    chart = base.mark_bar(color=BLUE, size=36 if vertical else 18) + text
    return chart.properties(height=230 if vertical else max(120, 30 * len(df)))


def render_chart(chart: dict) -> None:
    df = pd.DataFrame(chart["rows"], columns=chart["columns"])
    kind = chart["type"]
    if kind == "kpi":
        st.metric(chart["columns"][0], number(df.iloc[0, 0]))
    elif kind == "line" and len(df.columns) == 2 and len(df) > 1:
        label, value = df.columns
        if label == "ano":
            st.altair_chart(bars(df.astype({label: str}), vertical=True))
        else:
            st.line_chart(df.assign(**{label: pd.to_datetime(df[label])}).set_index(label)[value])
    elif kind == "bar" and len(df.columns) == 2:
        st.altair_chart(bars(df))
    else:
        st.dataframe(df, hide_index=True)


def render_insights(data: dict) -> None:
    st.caption(f"Contratações com carteira assinada, {data['period']}. Fonte: {SOURCE}")
    for col, kpi in zip(st.columns(len(data["kpis"])), data["kpis"], strict=True):
        col.metric(
            kpi["label"], kpi["value"], kpi["delta"], border=True, height="stretch",
            delta_color="off" if kpi.get("neutral") else "normal",
        )
    findings = data["findings"]
    for i in range(0, len(findings), 2):
        for col, item in zip(st.columns(2), findings[i : i + 2], strict=False):
            with col.container(border=True):
                st.markdown(f"**{item['title']}**")
                st.caption(item["subtitle"])
                df = pd.DataFrame(item["rows"], columns=item["columns"])
                st.altair_chart(bars(df, vertical=item["type"] == "year"))


def render_result(backend, result: dict) -> None:
    status = result["status"]
    if status == "pending_approval":
        st.warning("O modelo escreveu um SQL livre. Aprove antes de executar:")
        st.code(result["pending"]["sql"], language="sql")
        for col, text, ok, key in zip(
            st.columns(2), ("Aprovar e executar", "Rejeitar"), (True, False),
            ("approve_yes", "approve_no"), strict=True,
        ):
            if col.button(text, key=key):
                st.session_state.result = backend.approve(result["thread_id"], ok)
                st.rerun()
        return
    if status != "answered":
        st.warning(result["answer"] or "Não foi possível responder.")
        return

    st.success(result["answer"].replace("$", "\\$"))  # "$" abriria fórmula no Markdown
    official = result["plan"]["strategy"] == "metric"
    st.caption(" · ".join([
        "Fórmula oficial do catálogo" if official else "SQL escrito pela IA e revisado",
        "Consulta executada e validada",
        f"Tentativas reprovadas: {result['attempts']}",
        "Resposta do cache" if result.get("cache_hit") else "Resposta nova",
    ]))
    if result["chart"]:
        render_chart(result["chart"])
    with st.expander("Ver o SQL executado"):
        st.code(result["sql"], language="sql")
    with st.expander("Ver o caminho dos agentes"):
        if result["trace"]:
            st.dataframe(pd.DataFrame(result["trace"]), hide_index=True)


def main() -> None:
    st.set_page_config(page_title="Emprego em TI na era da IA", layout="wide")
    st.title("O emprego em tecnologia na era da IA")
    st.markdown("Li que a IA está tirando vagas em tecnologia e fui conferir nos dados oficiais.")
    try:
        backend = HttpBackend() if API_URL else local_backend()
        info, data = backend.status(), backend.insights()
    except Exception as exc:  # noqa: BLE001  qualquer falha vira mensagem na tela
        st.error(f"Não consegui abrir os dados: {type(exc).__name__}")
        return

    render_insights(data)

    st.subheader("Pergunte aos dados")
    choice = st.pills("Sugestões", SUGGESTIONS, key="suggestion", label_visibility="collapsed")
    if choice and choice != st.session_state.get("last_suggestion"):
        st.session_state.last_suggestion = choice
        st.session_state.question = choice
    question = st.text_input("Sua pergunta", key="question", max_chars=500)
    hitl = st.checkbox("Quero aprovar o SQL quando a IA escrever um", key="hitl")
    if st.button("Perguntar", key="ask", type="primary") and question.strip():
        with st.spinner("Planejando, consultando e conferindo..."):
            st.session_state.result = backend.ask(question, hitl)
    if "result" in st.session_state:
        render_result(backend, st.session_state.result)

    st.subheader("O que estes dados não mostram")
    st.markdown(
        "- **A causa.** Eles mostram o que mudou, não se foi a IA, os juros ou outro motivo.\n"
        "- **PJ, autônomos e informais.** A base só registra carteira assinada.\n"
        "- **O salário de quem já está empregado.** Só o de quem foi contratado.\n"
        "- **O nível da vaga.** Não há júnior ou sênior; a idade é uma aproximação."
    )
    st.caption(f"Código, arquitetura e testes: {REPO} · modelo: {info['provider']}")


main()
