"""Achados fixos do painel. Tudo vem do catálogo de métricas; nenhum LLM participa.

Os títulos são frases com a conclusão, escritas a partir dos números: se os dados mudarem, a
frase muda junto. Comparações entre anos usam só janeiro a outubro, porque 2026 termina ali.
"""

from __future__ import annotations

import itertools
from typing import Any

from .mcp_server.tools import AnalyticsTools

FIRST, LAST = 2022, 2026
TI = {"em_ti": "Sim", "jan_a_out": "Sim"}
NOW = {"ano": LAST}
DEV = "analista de desenvolvimento de sistemas"
AGES = ["18 a 24", "25 a 29", "30 a 39", "40 a 49", "50 ou mais"]


def br(value: float, decimals: int = 0) -> str:
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def change(before: float, after: float) -> float:
    return (after - before) / before * 100


def trend(before: float, after: float) -> str:
    pct = change(before, after)
    if abs(pct) < 1:
        return "ficaram estáveis"
    return f"{'cresceram' if pct > 0 else 'caíram'} {br(abs(pct))}%"


def signed(pct: float) -> str:
    return f"{'+' if pct > 0 else ''}{br(pct)}%"


def hiring_title(hires: dict[int, float]) -> str:
    """Diz quando a queda aconteceu: comparar só o primeiro e o último ano sugeriria uma queda
    contínua mesmo quando ela se concentrou em um único ano."""
    years = sorted(hires)
    drops = {y: change(hires[p], hires[y]) for p, y in itertools.pairwise(years)}
    worst = min(drops, key=drops.get)
    if hires[years[-1]] < hires[years[0]] and drops[worst] <= -10 and worst < years[-1]:
        after = change(hires[worst], hires[years[-1]])
        return (f"As contratações em TI caíram {br(-drops[worst])}% em {worst}; "
                f"desde então, {signed(after)}")
    return f"As contratações em TI {trend(hires[years[0]], hires[years[-1]])} de {years[0]} a {years[-1]}"


class InsightError(RuntimeError):
    pass


def _rows(tools: AnalyticsTools, metric: str, dims: list[str], filters: dict, **kw) -> list[list]:
    res = tools.query_metric(metric, dims, kw.get("limit", 100), filters)
    if "error" in res or not res["rows"]:
        raise InsightError(f"{metric}: {res.get('error', 'sem dados')}")
    return res["rows"]


def _one(tools: AnalyticsTools, metric: str, filters: dict) -> float:
    value = _rows(tools, metric, [], filters)[0][0]
    if value is None:
        raise InsightError(f"{metric}: sem dados para {filters}")
    return value


def occupation_changes(tools: AnalyticsTools, min_share: float = 0.02) -> list[list]:
    """Variação por ocupação, da maior queda para a maior alta. Ignora as que tinham menos de 2%
    das contratações no ano inicial: nelas, poucas vagas viram variações enormes."""
    first, last = (
        dict(_rows(tools, "admissoes", ["ocupacao"], {**TI, "ano": year})) for year in (FIRST, LAST)
    )
    floor = sum(first.values()) * min_share
    changes = [
        [name, round(change(before, last.get(name, 0)), 1)]
        for name, before in first.items()
        if before >= floor
    ]
    return sorted(changes, key=lambda row: row[1])


def build_insights(tools: AnalyticsTools) -> dict[str, Any]:
    hires = {r[0]: r[1] for r in _rows(tools, "admissoes", ["ano"], TI)}
    balance = {r[0]: r[1] for r in _rows(tools, "saldo", ["ano"], TI)}
    young = {r[0]: r[1] for r in _rows(tools, "participacao_jovens", ["ano"], TI)}
    dev_young = dict(
        _rows(tools, "participacao_jovens", ["ano"], {**TI, "area_ti": "Desenvolvimento"}))
    scientist = _one(tools, "salario_mediano_ti", {**NOW, "ocupacao": "cientista de dados"})

    kpis = [
        {"label": "Contratações em TI", "value": br(hires[LAST]),
         "delta": f"{br(change(hires[LAST - 1], hires[LAST]), 1)}% ante {LAST - 1}"},
        {"label": "Saldo de vagas em TI", "value": br(balance[LAST]),
         "delta": f"{br(balance[LAST] - balance[LAST - 1])} ante {LAST - 1}"},
        {"label": "Jovens nas contratações de TI", "value": f"{br(young[LAST] * 100, 1)}%",
         "delta": f"{br((young[LAST] - young[FIRST]) * 100, 1)} p.p. ante {FIRST}", "neutral": True},
        {"label": "Mediana, cientista de dados", "value": f"R$ {br(scientist)}", "delta": None},
    ]

    areas = _rows(tools, "salario_mediano_ti", ["ocupacao"], NOW)
    by_age = dict(_rows(tools, "salario_mediano_ti", ["faixa_etaria"], NOW))
    ages = [[a, by_age[a]] for a in AGES if a in by_age]
    sexes = dict(_rows(tools, "salario_mediano_ti", ["sexo"], {**NOW, "ocupacao": DEV}))

    young_pp = (young[LAST] - young[FIRST]) * 100
    if abs(young_pp) < 1:
        young_title = "A fatia dos jovens nas contratações de TI quase não mudou"
    else:
        verb = "cresceu" if young_pp > 0 else "encolheu"
        young_title = f"A fatia dos jovens em TI {verb} {br(abs(young_pp), 1)} p.p. desde {FIRST}"
    findings = [
        {"id": "contratacoes", "type": "year",
         "title": hiring_title(hires),
         "subtitle": "Contratações em tecnologia, janeiro a outubro de cada ano",
         "columns": ["Ano", "Contratações"], "rows": [[str(k), v] for k, v in hires.items()]},
        {"id": "jovens", "type": "year", "title": young_title,
         "subtitle": "Pessoas de 18 a 24 anos nas contratações de TI (%), janeiro a outubro. Só em "
                     f"desenvolvimento: {br(dev_young[FIRST] * 100, 1)}% em {FIRST} e "
                     f"{br(dev_young[LAST] * 100, 1)}% em {LAST}",
         "columns": ["Ano", "Jovens (%)"],
         "rows": [[str(k), round(v * 100, 1)] for k, v in young.items()]},
        {"id": "salario_idade", "type": "bar",
         "title": f"Em TI, quem entra aos 30 ganha {br(by_age['30 a 39'] / by_age['18 a 24'], 1)} "
                  "vezes o que ganha quem entra aos 20",
         "subtitle": f"Salário mediano de contratação em {LAST} (R$)",
         "columns": ["Faixa etária", "Salário mediano"], "rows": ages},
        {"id": "salario_ocupacao", "type": "bar",
         "title": f"{areas[0][0]} tem o maior salário de contratação em TI",
         "subtitle": f"Salário mediano de contratação em {LAST} (R$), 10 maiores",
         "columns": ["Ocupação", "Salário mediano"], "rows": areas[:10]},
    ]
    changes = occupation_changes(tools)
    if changes:
        name, pct = changes[0]
        by_year = dict(_rows(tools, "admissoes", ["ano"], {**TI, "ocupacao": name}))
        middle = FIRST + 1
        findings.insert(2, {
            "id": "ocupacoes", "type": "bar",
            "title": f"{name}: contratações {'caíram' if pct < 0 else 'cresceram'} {br(abs(pct))}%",
            "subtitle": f"Variação das contratações de {FIRST} a {LAST} (%), janeiro a outubro, nas "
                        f"ocupações de TI que mais contratam. {name}: "
                        f"{signed(change(by_year[FIRST], by_year[middle]))} até {middle} e "
                        f"{signed(change(by_year[middle], by_year[LAST]))} depois",
            "columns": ["Ocupação", "Variação (%)"], "rows": changes})
    if {"Homem", "Mulher"} <= sexes.keys():
        gap = (1 - sexes["Mulher"] / sexes["Homem"]) * 100
        title = (
            "Homens e mulheres entram ganhando praticamente igual como dev"
            if abs(gap) < 1
            else f"No mesmo cargo de dev, mulheres entram ganhando {br(abs(gap))}% "
                 f"{'menos' if gap > 0 else 'mais'}"
        )
        findings.append(
            {"id": "salario_sexo", "type": "bar", "title": title,
             "subtitle": f"Mediana na contratação de {DEV}, {LAST} (R$). Não considera experiência",
             "columns": ["Sexo", "Salário mediano"],
             "rows": [["Homem", sexes["Homem"]], ["Mulher", sexes["Mulher"]]]})
    return {"period": f"janeiro a outubro de {LAST}", "kpis": kpis, "findings": findings}
