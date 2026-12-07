# Trusted Analytics Agent

> Um sistema multi-agente que responde perguntas de negócio em linguagem natural **com confiabilidade verificável**: semantic layer, validação com execução somente leitura, guardrails, memória, aprovação humana opcional e um eval harness que bloqueia regressões no CI.

Nome provisório. Construído sobre o dataset público Olist (e-commerce brasileiro).

## Problema

"Text-to-SQL" é fácil de demonstrar e difícil de confiar. Modelos erram joins, inventam colunas, calculam a mesma métrica de formas diferentes a cada pergunta, e ninguém mede isso. Este projeto trata o agente como um **sistema de produção**: toda resposta passa por validação, é rastreada, tem custo medido e é avaliada contra um conjunto de perguntas de referência.

## Arquitetura

O diagrama completo, por camadas, está em [`docs/diagramas/arquitetura.excalidraw`](docs/diagramas/arquitetura.excalidraw) (abra em excalidraw.com e exporte como PNG para usar em posts). A versão em texto, abaixo, renderiza direto no GitHub.

```mermaid
flowchart LR
    UI[Streamlit] --> API[FastAPI]
    API --> G

    subgraph G[LangGraph - 10 nós]
        direction TB
        GI[1 Guardrail de entrada] --> MR[2 Recall de memória]
        MR --> PL[3 Planner]
        PL --> SC[4 Schema agent]
        SC --> SQ[5 SQL agent]
        SQ --> AP[6 Aprovação humana<br/>opcional, só SQL livre]
        AP --> CR{7 Critic<br/>valida + executa}
        CR -- reprovado, retry --> SQ
        CR -- aprovado --> MW[8 Escrita de memória]
        MW --> VZ[9 Viz agent]
        VZ --> NA[10 Narrative agent]
    end

    G <-->|tools| MCP[MCP Server<br/>read-only + catálogo de métricas]
    MCP --> DW[(DuckDB<br/>modelos dbt)]
    G <--> R[(Redis<br/>memória + cache)]
    G -. traces .-> LF[Langfuse opcional]
    EV[Eval harness] -->|executa o grafo| G
    CI[GitHub Actions] --> EV
```

### O que torna o agente confiável

| Mecanismo | Como funciona |
|---|---|
| **Semantic layer** | 9 métricas definidas uma vez em YAML. O planner prefere métrica do catálogo; o SQL é gerado de forma determinística, sem LLM. |
| **Critic que executa** | Cada SQL roda em modo somente leitura antes de virar resposta. Erro, resultado vazio ou revisão semântica reprovada voltam ao SQL agent com o motivo (máx. 3 tentativas). |
| **Defesa em duas camadas** | Guardrail de SQL (só `SELECT`/`WITH`, uma instrução, sem leitura de arquivos) **e** DuckDB em modo read-only sem acesso externo, com timeout e limite de linhas. |
| **Guardrail de entrada** | Barra injeção de prompt, perguntas vazias ou longas, e mascara CPF/e-mail antes de qualquer LLM. |
| **Memória só após aprovação** | Só respostas validadas viram memória, evitando memorizar erros. |
| **Aprovação humana** | Com `require_approval`, SQL livre escrito pelo modelo pausa (`interrupt` do LangGraph) até um humano aprovar. Métricas do catálogo não pausam. |
| **Eval harness** | Golden set com SQL de referência executado ao vivo; mede acurácia de execução, segurança, grounding, latência, tentativas e tokens. O CI falha se a acurácia cair. |

## Começando

### Modo demo (sem chave de API, sem Docker)

O modo demo usa um "modelo" roteirizado que só responde às perguntas de exemplo. Serve para ver o sistema inteiro funcionando.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dbt,agents,memory,observability,api,ui,dev]"
.\.venv\Scripts\python.exe scripts\generate_synthetic_olist.py
cd dbt
..\.venv\Scripts\dbt.exe build --profiles-dir .
cd ..
$env:LLM_PROVIDER = "demo"; $env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m uvicorn --factory trusted_analytics.api.app:create_app --port 8000
```

Em outro terminal:

```powershell
.\.venv\Scripts\python.exe -m streamlit run ui\streamlit_app.py
```

> Os dados do gerador são **sintéticos** (mesmo esquema do Olist). Os números das métricas sobre eles não têm significado de negócio.

### Com dados reais e LLM real

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[data]"
.\.venv\Scripts\python.exe scripts\download_olist.py      # requer credenciais do Kaggle
# refaça o dbt build; depois:
$env:LLM_PROVIDER = "anthropic"; $env:ANTHROPIC_API_KEY = "..."   # ou LLM_PROVIDER=ollama e OLLAMA_MODEL
.\.venv\Scripts\python.exe -m trusted_analytics.evals --provider anthropic
```

### Testes e evals

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest -q                                          # 76 testes
.\.venv\Scripts\python.exe -m trusted_analytics.evals --provider scripted          # gate offline (100%)
.\.venv\Scripts\python.exe -m trusted_analytics.evals --provider scripted --degraded   # regressão simulada (falha, código 1)
```

## O que foi verificado e o que não foi

**Verificado (testes automatizados e execução):** pipeline dbt sobre dados sintéticos; catálogo de métricas contra o DuckDB; guardrails (incluindo escrita e `read_csv` recusados pelo próprio banco); grafo completo com retentativa, desistência, injeção, PII, memória, cache e aprovação humana; eval harness com detecção de regressão; API HTTP; interface Streamlit exercitada de ponta a ponta e vista no navegador.

**Ainda não verificado:**
- **Qualidade com um LLM real.** Os testes usam um LLM roteirizado e determinístico. A acurácia com Claude ou Ollama ainda precisa ser medida com o harness (e o golden set deve crescer de 16 para 40-60 casos).
- **Dados reais do Olist.** Os modelos dbt foram validados só com dados sintéticos de mesmo esquema.
- **Redis de verdade.** Testado com `fakeredis`; o fallback em memória é o que roda sem servidor.
- **Langfuse.** A integração é opcional e só o caminho "desligado" é testado; falta rodar com chaves reais.
- **CI no GitHub.** O workflow existe, mas o repositório ainda não foi publicado.

**Limites conhecidos:** o recall de memória e o cache usam correspondência por palavras, não embeddings (ver [ADR-0005](docs/adr/0005-memoria-redis-e-cache.md)); o checkpointer do LangGraph é em memória do processo; mem0 é evolução planejada.

## Estrutura

```
src/trusted_analytics/
  agents/        grafo LangGraph, nós, prompts, LLM, cache
  guardrails/    validação de SQL somente leitura
  semantic/      catálogo de métricas (metrics.yml) e gerador de SQL
  mcp_server/    tools (AnalyticsTools) e MCP server
  memory/        memória em processo e em Redis
  evals/         harness, scoring, modo offline
  api/           FastAPI e serviço de aplicação
ui/              interface Streamlit
dbt/             staging e marts sobre o Olist (DuckDB)
evals/           golden set e relatórios
scripts/         download do Olist e gerador sintético
tests/           76 testes
docs/            plano, arquitetura, diagrama e ADRs
```

## Stack

| Camada | Ferramenta |
|---|---|
| Orquestração | LangGraph |
| LLM | Camada de abstração: Claude (`langchain-anthropic`), Ollama (`langchain-ollama`), demo ([ADR-0004](docs/adr/0004-llm-provider-ollama.md)) |
| Ferramentas | MCP server (`mcp` 2.x) |
| Dados | dbt-core + DuckDB, dataset Olist ([ADR-0003](docs/adr/0003-escolha-do-dataset.md)) |
| Memória e cache | Redis (fallback em processo) |
| Observabilidade | Langfuse (opcional) |
| API / UI | FastAPI / Streamlit |
| Qualidade | pytest, ruff, golden set, GitHub Actions |

## Documentação

- [Plano e fases](docs/PLANO.md)
- [Guia de arquitetura e diagramas](docs/ARQUITETURA.md)
- [Decisões (ADRs)](docs/adr/)
