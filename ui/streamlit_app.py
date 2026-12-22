"""Interface Streamlit. Fala com a API HTTP (API_URL, padrão http://127.0.0.1:8000).

Executar:  streamlit run ui/streamlit_app.py
"""

from __future__ import annotations

import os

import altair as alt
import httpx
import pandas as pd
import streamlit as st

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")


def api(method: str, path: str, payload: dict | None = None) -> dict:
    fn = httpx.post if method == "post" else httpx.get
    kwargs = {"json": payload} if payload is not None else {}
    api_key = os.environ.get("API_KEY")
    if api_key:
        kwargs["headers"] = {"X-API-Key": api_key}
    resp = fn(f"{API_URL}{path}", timeout=180, **kwargs)
    resp.raise_for_status()
    return resp.json()


def render_chart(chart: dict) -> None:
    df = pd.DataFrame(chart["rows"], columns=chart["columns"])
    kind = chart["type"]
    if kind == "kpi":
        value = df.iloc[0, 0]
        st.metric(chart["columns"][0], f"{value:,.2f}" if isinstance(value, float) else value)
    elif kind == "line" and len(df.columns) == 2:
        st.line_chart(df.set_index(df.columns[0]))
    elif kind == "bar" and len(df.columns) == 2:
        label, value = df.columns
        # sort=None mantém a ordem da consulta (o ranking); o bar_chart reordenaria por nome
        bars = alt.Chart(df).mark_bar().encode(
            x=alt.X(f"{value}:Q", title=value),
            y=alt.Y(f"{label}:N", sort=None, title=None, axis=alt.Axis(labelLimit=260)),
            tooltip=[label, value],
        )
        st.altair_chart(bars, use_container_width=True)
    else:
        st.dataframe(df, use_container_width=True)


def render_result(result: dict) -> None:
    status = result["status"]
    if status == "pending_approval":
        st.warning("O modelo escreveu um SQL livre. Aprove antes de executar:")
        st.code(result["pending"]["sql"], language="sql")
        col1, col2 = st.columns(2)
        if col1.button("Aprovar e executar", key="approve_yes"):
            st.session_state.result = api("post", "/approve",
                                          {"thread_id": result["thread_id"], "approve": True})
            st.rerun()
        if col2.button("Rejeitar", key="approve_no"):
            st.session_state.result = api("post", "/approve",
                                          {"thread_id": result["thread_id"], "approve": False})
            st.rerun()
        return

    if status != "answered":
        st.warning(result["answer"] or "Não foi possível responder.")
        return

    st.success(result["answer"])
    st.caption(
        f"Estratégia: {result['plan']['strategy']}"
        + (f" ({result['plan']['metric']})" if result["plan"].get("metric") else "")
        + f" · tentativas: {result['attempts']} · cache: {'sim' if result.get('cache_hit') else 'não'}"
    )
    if result["chart"]:
        render_chart(result["chart"])
    with st.expander("SQL executado"):
        st.code(result["sql"], language="sql")
    with st.expander("Trace (nós do grafo)"):
        if result["trace"]:
            st.dataframe(pd.DataFrame(result["trace"]), use_container_width=True)


def main() -> None:
    st.set_page_config(page_title="Trusted Analytics Agent", layout="wide")
    st.title("Trusted Analytics Agent")
    st.caption("Perguntas de negócio sobre o e-commerce Olist, com métricas oficiais, validação e rastreio.")

    try:
        info = api("get", "/status")
        examples = api("get", "/examples")["examples"]
    except Exception as exc:  # noqa: BLE001  qualquer falha vira mensagem na tela
        st.error(f"API indisponível em {API_URL}: {exc}")
        return

    st.sidebar.markdown(f"**Provedor:** {info['provider']}  \n**Memória:** {info['memory_backend']}")
    example = st.sidebar.selectbox("Exemplos", [""] + examples, key="example")
    question = st.text_input("Sua pergunta", value=example, key="question")
    hitl = st.checkbox("Exigir aprovação para SQL livre", key="hitl")

    if st.button("Perguntar", key="ask") and question.strip():
        with st.spinner("Pensando..."):
            st.session_state.result = api(
                "post", "/ask", {"question": question, "require_approval": hitl}
            )

    if "result" in st.session_state:
        render_result(st.session_state.result)


main()
