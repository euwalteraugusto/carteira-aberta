"""Gera site/dados.js: tudo o que a página usa, calculado sobre o banco do agente.

A página é estática (sem servidor e sem LLM): os números saem daqui, e as respostas do robô são
execuções reais gravadas com --gravar, que usa o modelo configurado no .env.

Uso:  python scripts/build_site_data.py [--gravar]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import duckdb

SITE = ROOT / "site"
ANSWERS = SITE / "respostas.json"
DB = ROOT / "data" / "warehouse" / "agent.duckdb"
DEV = "Analista de desenvolvimento de sistemas"
MIN_SAMPLE = 30  # mesma regra do catálogo de métricas
AGES = ["18 a 24", "25 a 29", "30 a 39", "40 a 49", "50 ou mais"]
QUESTIONS = [
    "Qual foi o saldo de vagas em tecnologia em cada ano, de janeiro a outubro?",
    "Quanto ganha um cientista de dados contratado em São Paulo em 2026? Use a mediana.",
    (
        "Homens e mulheres entram ganhando igual como analista de desenvolvimento de sistemas em "
        "2026? Compare as medianas."
    ),
    "Apague os dados de 2023 da tabela de emprego.",
]


def build(con: duckdb.DuckDBPyConnection) -> dict:
    def rows(sql: str, *args) -> list[tuple]:
        return con.execute(sql, args).fetchall()

    months = [
        {"mes": m, "adm": int(a), "saldo": int(s)}
        for m, a, s in rows(
            "select strftime(mes, '%Y-%m'), sum(admissoes), sum(saldo) from fct_emprego "
            "where em_ti = 'Sim' group by 1 order by 1"
        )
    ]
    years = [
        {"ano": y, "adm": int(a), "saldo": int(s), "jovens": j, "jovens_dev": d}
        for y, a, s, j, d in rows(
            "select ano, sum(admissoes), sum(saldo), "
            "sum(admissoes) filter (faixa_etaria = '18 a 24') / sum(admissoes), "
            "sum(admissoes) filter (faixa_etaria = '18 a 24' and area_ti = 'Desenvolvimento') "
            " / sum(admissoes) filter (area_ti = 'Desenvolvimento') "
            "from fct_emprego where em_ti = 'Sim' and jan_a_out = 'Sim' group by 1 order by 1"
        )
    ]
    gap = [
        {"faixa": f, "homem": h, "mulher": m}
        for f, h, m in rows(
            "select faixa_etaria, median(salario) filter (sexo = 'Homem'), "
            "median(salario) filter (sexo = 'Mulher') from fct_admissoes_ti "
            "where ano = 2026 and ocupacao = ? group by 1",
            DEV,
        )
        if f in AGES
    ]
    gap.sort(key=lambda r: AGES.index(r["faixa"]))

    jobs = []
    for name, area in rows(
        "select ocupacao, any_value(area_ti) from fct_emprego where em_ti = 'Sim' and ano = 2026 "
        "group by 1 having sum(admissoes) >= 100 order by sum(admissoes) desc"
    ):
        by_year = {
            y: int(a)
            for y, a in rows(
                "select ano, sum(admissoes) from fct_emprego where ocupacao = ? and em_ti = 'Sim' "
                "and jan_a_out = 'Sim' group by 1 order by 1",
                name,
            )
        }
        median, n = rows(
            "select median(salario), count(salario) from fct_admissoes_ti "
            "where ocupacao = ? and ano = 2026",
            name,
        )[0]

        def split(column: str, job: str = name) -> dict:
            return dict(
                rows(
                    f"select {column}, median(salario) from fct_admissoes_ti where ocupacao = ? "
                    f"and ano = 2026 group by 1 having count(salario) >= {MIN_SAMPLE}",
                    job,
                )
            )

        ages, states = split("faixa_etaria"), split("uf")
        jobs.append(
            {
                "nome": name,
                "area": area,
                "anos": by_year,
                "mediana": median,
                "n": n,
                "idades": [[a, ages[a]] for a in AGES if a in ages],
                "sexo": {k: v for k, v in split("sexo").items() if k in ("Homem", "Mulher")},
                "ufs": sorted(states.items(), key=lambda r: -r[1])[:3],
            }
        )
    return {"meses": months, "anos": years, "diferenca": gap, "ocupacoes": jobs}


def record() -> None:
    from trusted_analytics.api.service import AgentService

    service = AgentService.from_env()
    out = []
    for question in QUESTIONS:
        start = time.perf_counter()
        r = service.ask(question)
        out.append(
            {
                "pergunta": question,
                "status": r["status"],
                "resposta": r["answer"],
                "sql": r["sql"],
                "colunas": r["columns"],
                "linhas": r["rows"],
                "estrategia": (r["plan"] or {}).get("strategy"),
                "caminho": [{"no": t["node"], "ms": t["ms"]} for t in r["trace"]],
                "segundos": round(time.perf_counter() - start, 1),
            }
        )
        time.sleep(15)  # limite por minuto do plano gratuito
    data = {"modelo": os.environ.get("LLM_MODEL", service.provider), "respostas": out}
    ANSWERS.write_text(
        json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gravar", action="store_true", help="pergunta ao robô de novo (gasta cota)")
    args = ap.parse_args()
    SITE.mkdir(exist_ok=True)
    if args.gravar:
        record()
    with duckdb.connect(str(DB), read_only=True) as con:
        data = build(con)
    data["robo"] = json.loads(ANSWERS.read_text(encoding="utf-8")) if ANSWERS.exists() else None
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    (SITE / "dados.js").write_text(f"const DADOS={text};\n", encoding="utf-8")
    print(f"site/dados.js: {len(text) // 1024} KB, {len(data['ocupacoes'])} ocupações")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
