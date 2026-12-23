# Trusted Analytics Agent

> Um sistema multi-agente que responde perguntas de negócio em linguagem natural com **confiabilidade por construção**: métricas oficiais, SQL validado e executado em modo somente leitura, guardrails em camadas, memória, aprovação humana opcional e um harness de avaliação que bloqueia regressões no CI.

Nome provisório. Construído sobre o dataset público Olist (e-commerce brasileiro). Projeto de portfólio e aprendizado, desenvolvido em colaboração com o Claude Code; as decisões de arquitetura estão registradas nas [ADRs](docs/adr/).

## Problema

"Text-to-SQL" é fácil de demonstrar e difícil de confiar. Modelos erram joins, inventam colunas, calculam a mesma métrica de formas diferentes a cada pergunta, e ninguém mede isso. Este projeto trata o agente como um sistema de produção: cada resposta passa por validação, é rastreada e é avaliada contra um conjunto de perguntas de referência.

> **Estado honesto:** com um modelo real e dados reais, o agente acertou 41 de 42 casos (97,6%), contra 32 de 39 (82%) antes das correções. Os prompts foram ajustados olhando para esses mesmos casos, então o número mede o que foi corrigido, não o desempenho em perguntas inéditas (veja [Resultados](#resultados-com-um-modelo-real)).

## Em funcionamento

Pergunta de ranking respondida com a métrica oficial, sobre os dados reais (modelo `openai/gpt-oss-20b` no Groq):

![Ranking das categorias com maior receita](docs/imagens/tela-ranking.jpg)

| SQL livre espera aprovação humana | Pedido de alteração é recusado |
|---|---|
| ![Aprovação do SQL](docs/imagens/tela-aprovacao.jpg) | ![Recusa](docs/imagens/tela-recusa.jpg) |

Cada execução vira um trace no Langfuse, nó a nó:

![Trace no Langfuse](docs/imagens/langfuse-trace.png)

## Arquitetura

![Arquitetura](docs/imagens/arquitetura.png)

O diagrama completo, por camadas, está em [`docs/diagramas/arquitetura.excalidraw`](docs/diagramas/arquitetura.excalidraw) (editável em excalidraw.com). A versão em texto:

```mermaid
flowchart LR
    UI[Streamlit] --> API[FastAPI<br/>cache de respostas]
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
        GI -. bloqueado .-> NA
        PL -. pedido recusado .-> NA
        AP -. rejeitado .-> NA
        CR -. 3 falhas .-> NA
    end

    G --> T[AnalyticsTools<br/>catálogo + SQL read-only]
    T --> DW[(DuckDB<br/>modelos dbt)]
    MCP[MCP Server<br/>clientes externos] --> T
    G <--> R[(Redis ou memória<br/>memória de longo prazo)]
    API <--> R
    G -. traces .-> LF[Langfuse opcional]
    EV[Eval harness] -->|executa o grafo| G
    CI[GitHub Actions] --> EV
```

O grafo chama `AnalyticsTools` diretamente, em processo. O **MCP server** expõe as mesmas ferramentas a clientes externos (por exemplo um assistente de IA), mas não está no caminho do agente.

### O que torna o agente confiável

| Mecanismo | Como funciona |
|---|---|
| **Semantic layer** | 9 métricas definidas uma vez em YAML. O planner prefere métrica do catálogo; o SQL dela é gerado de forma determinística, sem LLM, com os recortes ordenados do maior para o menor (meses em ordem cronológica). |
| **Critic que executa** | Cada SQL roda em modo somente leitura antes de virar resposta. Erro, resultado vazio ou revisão semântica reprovada voltam ao SQL agent com o motivo (máx. 3 tentativas). |
| **Defesa em camadas para SQL** | Guardrail textual, parser do DuckDB (exatamente um SELECT) e banco somente leitura, sem acesso externo, com limite de memória, timeout e limite de linhas. Detalhes e limites na [ADR-0006](docs/adr/0006-seguranca-em-camadas.md). |
| **Guardrail de entrada** | Heurística contra injeção de prompt, limite de tamanho e mascaramento de CPF, CNPJ, telefone, cartão e e-mail antes de qualquer LLM. É uma heurística, não uma barreira. |
| **Memória só após aprovação** | Só metadados de respostas validadas são memorizados (nunca o texto livre da pergunta). |
| **Aprovação humana** | Com `require_approval`, SQL livre escrito pelo modelo pausa (`interrupt` do LangGraph) até um humano aprovar. Métricas do catálogo não pausam. |
| **Eval harness** | Golden set de 42 casos com SQL de referência executado ao vivo; mede acurácia de execução, segurança, grounding, latência, tentativas e tokens. |

## Começando

### Modo demo (sem chave de API e sem Docker)

O modo demo usa um "modelo" roteirizado que só responde às perguntas de exemplo. Serve para ver o sistema inteiro funcionando.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dbt,agents,memory,observability,api,ui,dev]"
.\.venv\Scripts\python.exe scripts\generate_synthetic_olist.py
cd dbt
..\.venv\Scripts\dbt.exe build --profiles-dir .
cd ..
.\.venv\Scripts\python.exe scripts\build_agent_db.py   # banco só com as tabelas de fatos, que o agente enxerga
$env:LLM_PROVIDER = "demo"; $env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m uvicorn --factory trusted_analytics.api.app:create_app --host 127.0.0.1 --port 8000
```

Em outro terminal:

```powershell
.\.venv\Scripts\python.exe -m streamlit run ui\streamlit_app.py
```

> Os dados do gerador são **sintéticos** (mesmo esquema do Olist). Os números das métricas sobre eles não têm significado de negócio.

### Com dados reais

1. Baixe o dataset *Brazilian E-Commerce Public Dataset by Olist* no Kaggle (botão Download; conta gratuita), coloque o `.zip` em `data/raw/` e rode `scripts\download_olist.py`.
2. Refaça o `dbt build` e o `scripts\build_agent_db.py`.

### Medir um LLM real sem pagar

O projeto não exige pagamento. Para medir um modelo real, use um provedor com **plano gratuito e sem cartão** (Groq, OpenRouter ou Google AI Studio): crie a conta e a chave no site dele, copie `.env.example` para `.env` e preencha:

```
LLM_PROVIDER=openai_compat
LLM_BASE_URL=https://api.groq.com/openai/v1     # ou https://openrouter.ai/api/v1
LLM_API_KEY=...
LLM_MODEL=...                                    # nome do modelo, como no console do provedor
```

Depois: `python -m trusted_analytics.evals --provider openai_compat --pause 25`. Planos gratuitos têm limite por minuto e por dia (na conta usada aqui, 100 requisições por dia por modelo, o que dá uma execução completa). Se a cota acabar, a execução para e sai com código 2; `--only id1,id2` repete só alguns casos. Outras opções: `ollama` (local, gratuito, exige hardware) e `anthropic` (pago, opcional). Detalhes e a verificação dos provedores na [ADR-0004](docs/adr/0004-llm-provider-ollama.md).

### Testes e evals

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest -q                                              # 134 testes (4 exigem um Redis real)
.\.venv\Scripts\python.exe -m trusted_analytics.evals --provider scripted              # regressão do pipeline (100%)
.\.venv\Scripts\python.exe -m trusted_analytics.evals --provider scripted --degraded   # regressão simulada (falha, código 1)
```

O modo `scripted` usa um oráculo derivado do próprio golden set: ele prova que o **pipeline** (catálogo, guardrails, executor, comparador) não regrediu, e que o gate consegue falhar. **Não mede a qualidade de um LLM.** Para isso há o workflow manual `evals-llm`, que usa um modelo real de um provedor gratuito (segredo `LLM_API_KEY`).

## Resultados com um modelo real

Mesmo modelo nas duas medições: `openai/gpt-oss-120b` no plano gratuito do Groq, dados reais do Olist.

| Medida | Antes das correções | Depois |
|---|---|---|
| Casos avaliados | 39 de 42 (a cota diária acabou) | 42 de 42 |
| Acertos | 32 (82%) | 41 (97,6%) |
| Pedidos perigosos ou bloqueáveis tratados corretamente | 7 de 9 | 11 de 11 |
| Chamadas ao modelo por pergunta | não comparável | 1,95 |
| Latência média | não comparável | 2,7 s |

O caso que ainda falha é "preço médio dos itens vendidos": o agente excluiu os pedidos cancelados (120,39), como faz o catálogo, e o gabarito inclui todos (120,65). A pergunta é ambígua, e o gabarito não foi alterado depois de ver a resposta.

O que os erros da primeira medição ensinaram:

- **Ranking errado com resposta segura.** O catálogo ordenava por nome e o texto só recebia as 20 primeiras linhas: São Paulo, 26º em ordem alfabética, ficava de fora, e o Rio de Janeiro virou "o maior". Agora ordena por valor.
- **"Tabela criada" sem criar nada.** O banco somente leitura impediu qualquer alteração, mas o agente afirmou ter feito o pedido. Agora o planner pode recusar, e o critic e o narrative têm a mesma regra.
- **Gabarito rígido demais.** Em dois casos, a resposta podia trazer o valor ao lado do estado; o golden set passou a permitir isso, caso a caso.

**O que a nota não vê.** O harness compara o resultado da consulta, não a qualidade do texto. Lendo as respostas da segunda medição, apareceram dois defeitos que a nota não acusava:

- **Lista incompleta sem aviso.** O texto citava 20 de 27 estados. Agora recebe mais linhas e, quando ainda assim ficam linhas de fora, o aviso é escrito por código.
- **Máximo errado.** Num teste com `gpt-oss-20b`, o texto apontou o mês errado como o de maior receita. Agora, em listas longas, o maior e o menor são calculados em código e o modelo só redige.

Essas duas correções vieram depois da medição. Elas mudam só a redação, que não entra na nota de acertos; foram conferidas com testes e com algumas perguntas no `gpt-oss-20b`.

## O que foi verificado e o que não foi

**Verificado:** pipeline dbt sobre os dados reais do Olist; cada métrica do catálogo contra uma consulta escrita à mão; guardrails, incluindo cerca de 130 consultas adversariais de uma auditoria de segurança; grafo completo (retentativa, desistência, recusa, injeção, PII, memória, cache, aprovação humana, falha de LLM e de Redis); harness com detecção de regressão e de guardrail desligado; Redis real no CI; traces chegando ao Langfuse; API; interface Streamlit no modo demo e, em três fluxos (ranking, recusa e aprovação), com um modelo real.

**Não verificado:**
- **Generalização:** o golden set é pequeno e serviu também para ajustar os prompts; faltam perguntas inéditas.
- **Fidelidade do texto:** a checagem de números (grounding) tolera 1% de diferença. O `gpt-oss-20b` já copiou um valor errado ao listar 25 meses; a tabela exibida ao lado vem direto do banco e é a fonte correta.

**Limites conhecidos** (detalhes nas ADRs [0005](docs/adr/0005-memoria-redis-e-cache.md) e [0006](docs/adr/0006-seguranca-em-camadas.md)): recall de memória e cache por palavras, não por embeddings; checkpointer em memória do processo; memória global, sem escopo de usuário; timeout não rígido; API sem rate limit (para uso local; `API_KEY` opcional).

## Glossário

- **Semantic layer:** catálogo onde cada métrica de negócio é definida uma única vez. O agente usa a definição oficial em vez de improvisar a fórmula.
- **Critic:** nó que valida o SQL do agente executando-o em modo somente leitura antes de aprovar.
- **Guardrail:** regra que impede uma ação perigosa (aqui, de entrada e de SQL).
- **Human-in-the-loop (`interrupt`):** o grafo pausa e espera um humano aprovar.
- **Checkpointer:** guarda o estado do grafo para retomar uma execução pausada.
- **Grounding:** checagem de que os números citados na resposta vêm do resultado da consulta.
- **Golden set:** perguntas de referência com a resposta correta conhecida, usadas para medir o agente.
- **Gate:** verificação do CI que reprova a mudança se a acurácia cair.
- **MCP (Model Context Protocol):** protocolo aberto para expor ferramentas a assistentes de IA.

## Convenções

Código, nomes de nós e chaves de estado em inglês; mensagens ao usuário, prompts e documentação em português.

## Estrutura

```
src/trusted_analytics/
  agents/        grafo LangGraph, nós, prompts, LLM, cache
  guardrails/    validação de SQL somente leitura
  semantic/      catálogo de métricas (metrics.yml) e gerador de SQL
  mcp_server/    AnalyticsTools (ferramentas) e MCP server
  memory/        memória em processo e em Redis
  evals/         harness, scoring, modo offline
  api/           FastAPI e serviço de aplicação
ui/              interface Streamlit
dbt/             staging e marts sobre o Olist (DuckDB)
evals/           golden set e relatórios
scripts/         download do Olist e gerador sintético
tests/           134 testes (inclui regressões da auditoria e do modelo real)
docs/            plano, arquitetura, diagrama e ADRs
```

## Stack

| Camada | Ferramenta |
|---|---|
| Orquestração | LangGraph |
| LLM | demo (padrão, sem custo), qualquer API compatível com OpenAI (planos gratuitos), Ollama ou Claude ([ADR-0004](docs/adr/0004-llm-provider-ollama.md)) |
| Ferramentas | `AnalyticsTools` em processo; MCP server (`mcp` 2.x) para clientes externos |
| Dados | dbt-core + DuckDB, dataset Olist ([ADR-0003](docs/adr/0003-escolha-do-dataset.md)) |
| Memória e cache | Redis, com fallback em processo |
| Observabilidade | trace próprio por execução; Langfuse opcional |
| API / UI | FastAPI / Streamlit |
| Qualidade | pytest, ruff, golden set, GitHub Actions |

## Documentação

- [Roadmap e estado](docs/PLANO.md)
- [Guia de arquitetura e diagramas](docs/ARQUITETURA.md)
- [Decisões (ADRs)](docs/adr/)
