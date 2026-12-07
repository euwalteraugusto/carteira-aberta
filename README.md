# Trusted Analytics Agent

> Um sistema multi-agente que responde perguntas de negócio em linguagem natural **com confiabilidade verificável**: semantic layer, validação, guardrails, memória, observabilidade e uma suíte de evals que roda no CI.

**Status:** Fase 1 em andamento (dados, semantic layer e MCP server). Nome provisório.

| Fase | Estado |
|---|---|
| 0 - Planejamento | concluída |
| 1 - Dados e semantic layer | estrutura criada; falta rodar com os dados reais (ver abaixo) |
| 2 - Agentes (LangGraph) | pendente |
| 3 - Memória e guardrails | guardrail de SQL pronto; memória pendente |
| 4 - Harness e observabilidade | pendente |

## Problema

"Text-to-SQL" é fácil de demonstrar e difícil de confiar. Modelos erram joins, inventam colunas, interpretam métricas de formas diferentes a cada pergunta e ninguém mede isso. Este projeto trata o agente como um **sistema de produção**: toda resposta passa por validação, é rastreada, tem custo medido e é avaliada contra um conjunto de perguntas de referência.

## Visão geral da arquitetura

```mermaid
flowchart LR
    U[Usuário<br/>Streamlit] --> API[FastAPI]
    API --> G

    subgraph G[LangGraph - Orquestrador]
        direction TB
        GI[Guardrail de entrada] --> MR[Recall de memória]
        MR --> PL[Planner]
        PL --> SC[Schema/Semantic agent]
        SC --> SQ[SQL agent]
        SQ --> CR{Critic / Validator}
        CR -- reprovado, retry --> SQ
        CR -- aprovado --> MW[Escrita de memória]
        MW --> VZ[Viz agent]
        VZ --> NA[Narrative agent]
    end

    G <-->|tools via MCP| MCP[MCP Server<br/>warehouse read-only + catálogo de métricas]
    MCP --> DW[(DuckDB<br/>modelos dbt)]
    G <--> R[(Redis<br/>checkpoints + cache semântico)]
    G <--> M[(mem0<br/>memória de longo prazo)]
    G -. traces .-> LF[Langfuse]
    EV[Eval harness<br/>pytest + LLM-as-judge] -->|roda o grafo| G
    EV --> LF
    CI[GitHub Actions] --> EV
```

## Stack

| Camada | Ferramenta |
|---|---|
| Orquestração de agentes | LangGraph |
| LLM | Camada de abstração: Claude (Haiku em dev) via `langchain-anthropic` e Ollama (opcional) via `langchain-ollama` ([ADR-0004](docs/adr/0004-llm-provider-ollama.md)) |
| Ferramentas | MCP server próprio (Python) |
| Dados | dbt-core + DuckDB, dataset Olist ([ADR-0003](docs/adr/0003-escolha-do-dataset.md)) |
| Memória curta / cache | Redis (checkpointer do LangGraph + cache semântico) |
| Memória longa | mem0 (OSS) |
| Observabilidade | Langfuse |
| Evals | pytest + LLM-as-judge + datasets no Langfuse |
| API / UI | FastAPI / Streamlit |
| Infra local | Docker Compose |
| CI | GitHub Actions |

Tudo open source. O único custo possível é a API do LLM (ver [plano](docs/PLANO.md#custos)).

## Estrutura

```
src/trusted_analytics/
  guardrails/    validação de SQL somente leitura
  semantic/      catálogo de métricas (metrics.yml) e gerador de SQL
  mcp_server/    tools MCP: list_metrics, describe_table, query_metric, run_sql_readonly
dbt/             staging e marts sobre o Olist (DuckDB)
scripts/         download do dataset
tests/           testes unitários
docs/            plano, arquitetura, diagramas e ADRs
```

## Começando (Fase 1)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dbt,data,dev]"
.\.venv\Scripts\python.exe scripts\download_olist.py      # requer credenciais do Kaggle
cd dbt
..\.venv\Scripts\dbt.exe build --profiles-dir .           # gera data/warehouse/olist.duckdb
cd ..
.\.venv\Scripts\python.exe -m trusted_analytics.mcp_server.server
```

Testes (não precisam do warehouse): `$env:PYTHONPATH="src"; python -m unittest discover -s tests`

> Os modelos dbt e o MCP server ainda não foram executados contra os dados reais. Os testes cobrem o guardrail de SQL e o catálogo de métricas.

## Documentação

- [Plano do projeto e fases](docs/PLANO.md)
- [Guia de arquitetura e diagramas](docs/ARQUITETURA.md)
- [Decisões (ADRs)](docs/adr/)
- Diagrama editável: [`docs/diagramas/arquitetura.excalidraw`](docs/diagramas/arquitetura.excalidraw) (abra em excalidraw.com)
