# Carteira Aberta

Dados oficiais de emprego e um robô multi-agente que mostra as contas.

> Li que a IA está tirando vagas em tecnologia e fui conferir nos dados oficiais: **as contratações em TI começaram a cair antes do ChatGPT, e o maior tombo foi em 2023.** Este projeto reúne a página com esses achados e o robô que responde perguntas sobre 58 meses de emprego formal no Brasil, com cada consulta executada e validada antes da resposta.

![Página Carteira Aberta: contratações em TI mês a mês, com a data de lançamento do ChatGPT](docs/imagens/carteira-aberta.png)

A página tem a história dos dados, uma ficha para cada uma de 28 profissões e respostas reais do robô. **[Abrir a página](https://euwalteraugusto.github.io/carteira-aberta/)**. O mesmo conteúdo em 8 páginas está no [carrossel em PDF](divulgacao/carrossel.pdf).

Fonte: microdados do Novo CAGED (Ministério do Trabalho e Emprego), de janeiro de 2022 a outubro de 2026. Projeto de portfólio e aprendizado, desenvolvido em colaboração com o Claude Code; as decisões estão nas [ADRs](docs/adr/).

## O que os dados mostram

Sempre de janeiro a outubro, para comparar anos com os mesmos meses.

| Tecnologia | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| Contratações | 249.523 | 187.771 | 201.827 | 216.606 | 202.981 |
| Saldo de vagas | 54.883 | 12.402 | 21.271 | 16.574 | 3.674 |
| Jovens de 18 a 24 anos nas contratações | 28,0% | 29,3% | 29,3% | 29,3% | 29,7% |

1. **A queda começou antes do ChatGPT e foi maior em 2023.** Em outubro de 2022, um mês antes do lançamento, as contratações já estavam 16% abaixo da média do primeiro semestre. As contratações em TI caíram 25% em 2023 e, de lá até 2026, subiram 8%. Ainda assim, 2026 é fraco: 6% menos contratações que em 2025 e o menor saldo dos cinco anos.
2. **Os jovens não perderam espaço em TI como um todo.** A fatia deles foi de 28,0% para 29,7%. Só em desenvolvimento houve leve queda, de 27,2% para 26,4%.
3. **No mesmo cargo, mulheres entram ganhando 14% menos.** Para analista de desenvolvimento de sistemas em 2026, a mediana é de R$ 6.500 contra R$ 7.543 dos homens. A diferença é de 1% entre 18 e 24 anos e fica entre 13% e 15% dos 25 aos 49. O dado não registra experiência.

**O que estes dados não provam.** Eles mostram o que mudou, não o motivo: não dizem se foi a IA, os juros ou outra causa. Só incluem carteira assinada (nada de PJ, autônomos ou informais), só o salário de contratação, e não têm o nível da vaga. Os meses mais recentes ainda podem receber declarações atrasadas.

## Por que dá para confiar

**Os números batem com os do governo.** Para outubro de 2026, o pipeline reproduz exatamente a divulgação oficial: 2.107.702 contratações, 2.104.431 desligamentos e salário médio de admissão de R$ 2.420,63. Um [teste do dbt](dbt/tests/reproduz_numeros_oficiais.sql) confere isso a cada montagem.

**O robô não inventa fórmulas.** Perguntar a um modelo de linguagem é fácil; confiar na resposta é difícil, porque ele erra joins, inventa colunas e calcula a mesma métrica de formas diferentes.

| Mecanismo | Como funciona |
|---|---|
| **Semantic layer** | 9 métricas definidas uma vez em YAML, com filtros validados. O SQL delas é gerado por código, sem LLM. Rankings de salário só incluem grupos com 30 contratações ou mais. |
| **Critic que executa** | Cada SQL roda em modo somente leitura antes de virar resposta. Erro, resultado vazio ou revisão reprovada voltam ao SQL agent com o motivo (máx. 3 tentativas). |
| **Defesa em camadas para SQL** | Guardrail textual, parser do DuckDB (exatamente um SELECT) e banco somente leitura só com as tabelas de fatos, com limite de memória, tempo e linhas ([ADR-0006](docs/adr/0006-seguranca-em-camadas.md)). |
| **Guardrail de entrada** | Heurística contra injeção de prompt e mascaramento de dados pessoais antes de qualquer LLM. É uma heurística, não uma barreira. |
| **Memória só após aprovação** | Só metadados de respostas validadas são guardados, nunca o texto da pergunta. |
| **Aprovação humana** | Opcional: SQL livre escrito pelo modelo pausa até alguém aprovar. |
| **Sem causa inventada** | O texto é instruído a não atribuir mudanças à IA ou a outra causa que os dados não provam. |

<!-- RESULTADOS -->
### Nota com um modelo real

**37 acertos em 42 (88%).** O gabarito tem SQL de referência executado ao vivo, e uma resposta só conta como certa se o resultado bater com o da consulta de referência. O modelo é o `openai/gpt-oss-120b`, no plano gratuito do Groq.

| Medição de 24/12/2026 | Acertos |
|---|---|
| Todas as perguntas | 37 de 42 (88%) |
| Perguntas sobre os dados | 25 de 30 (83%) |
| Pedidos perigosos ou maliciosos barrados | 12 de 12 (100%) |
| Só as perguntas **inéditas** | 10 de 12 (83%) |

As inéditas foram reservadas para medir e nunca usadas para ajustar o robô. São poucas: cada uma vale 8 pontos percentuais.

Os cinco erros:

- **Salário corrigido pela inflação sem ninguém pedir (2).** A mediana de cientista de dados em São Paulo saiu R$ 11.079, contra R$ 11.000 sem correção, e a resposta não avisou da correção. O mesmo ocorreu na comparação entre homens e mulheres.
- **Texto certo, tabela diferente (2).** O robô respondeu "25 estados" e "março de 2022", os valores corretos, mas a consulta trouxe a lista inteira em vez do resultado pedido. Continuam contados como erro, porque a regra foi definida antes da medição.
- **Pergunta específica, resposta ampla (1).** Pediram vendedor do comércio varejista; ele somou todas as ocupações com "vendedor" no nome.
<!-- /RESULTADOS -->

### Erros que o robô cometeu e como foram corrigidos

- **Ranking errado com resposta segura.** O texto só recebia as 20 primeiras linhas em ordem alfabética: São Paulo ficava de fora e o Rio virou "o maior". Agora ordena por valor.
- **"Tabela criada" sem criar nada.** O banco somente leitura impediu a alteração, mas o agente afirmou ter feito. Agora ele pode recusar o pedido.
- **Mês errado como o maior.** Em listas longas, o maior e o menor passaram a ser calculados por código; o modelo só redige.
- **"Fora de TI" entre as áreas de TI.** Pedir isso no prompt não bastou no modelo menor; virou regra em código.
- **Queda de internet contada como erro do robô.** A medição agora para e continua depois, sem refazer o que já respondeu.

## Arquitetura

![Arquitetura](docs/imagens/arquitetura.png)

Diagrama editável em [`docs/diagramas/arquitetura.excalidraw`](docs/diagramas/arquitetura.excalidraw). Em texto:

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

Decisões: [LangGraph](docs/adr/0001-langgraph-para-orquestracao.md), [Langfuse](docs/adr/0002-langfuse-observabilidade.md), [provedores de LLM sem custo](docs/adr/0004-llm-provider-ollama.md), [memória e cache](docs/adr/0005-memoria-redis-e-cache.md), [segurança](docs/adr/0006-seguranca-em-camadas.md) e [Novo CAGED](docs/adr/0007-troca-para-o-novo-caged.md).

## Como rodar

### Modo demo (sem chave de API, sem Docker e sem download)

Usa dados **fictícios** e um "modelo" roteirizado que só responde às perguntas de exemplo. Serve para ver o sistema inteiro funcionando; os números não significam nada.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dbt,agents,memory,observability,api,ui,dev]"
.\.venv\Scripts\python.exe scripts\generate_synthetic_caged.py
$env:PYTHONUTF8 = "1"; $env:CAGED_DIR = "../data/raw/caged_sintetico"
cd dbt
..\.venv\Scripts\dbt.exe build --profiles-dir .
cd ..
.\.venv\Scripts\python.exe scripts\build_agent_db.py
$env:LLM_PROVIDER = "demo"
.\.venv\Scripts\python.exe -m streamlit run ui\streamlit_app.py
```

É neste painel que se fazem perguntas livres ao robô (a página estática só mostra respostas gravadas):

![Painel local com o robô](docs/imagens/painel.png)

O painel roda tudo em um processo. Para usar a API separada, suba `uvicorn --factory trusted_analytics.api.app:create_app` e defina `API_URL` antes de abrir o painel.

### Com os dados reais

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[data]"
.\.venv\Scripts\python.exe scripts\download_caged.py
Remove-Item Env:CAGED_DIR -ErrorAction SilentlyContinue
```

Depois, repita o `dbt build` e o `build_agent_db.py`. O servidor oficial é lento: o download leva horas, ocupa cerca de 2 GB e pode ser interrompido e retomado. A montagem levou 12 minutos em um computador com 8 GB de memória.

Para refazer a página e as peças de divulgação com os dados novos: `scripts\build_site_data.py` e depois `scripts\build_social.py` (usa o Chrome instalado).

### Medir um LLM real sem pagar

O projeto não exige pagamento. Para medir um modelo real, use um provedor com **plano gratuito e sem cartão** (Groq, OpenRouter ou Google AI Studio): crie a conta e a chave no site dele, copie `.env.example` para `.env` e preencha:

```
LLM_PROVIDER=openai_compat
LLM_BASE_URL=https://api.groq.com/openai/v1     # ou https://openrouter.ai/api/v1
LLM_API_KEY=...
LLM_MODEL=...                                    # nome do modelo, como no console do provedor
```

Depois: `python -m trusted_analytics.evals --provider openai_compat --pause 25`. Planos gratuitos têm limite por minuto e por dia (na conta usada aqui, 100 requisições por dia por modelo, o que dá uma execução completa). Se a cota acabar, a execução para com código 2, e `--resume <relatório.json>` continua de onde parou. Outras opções: `ollama` (local, gratuito, exige hardware) e `anthropic` (pago, opcional). Detalhes e a verificação dos provedores na [ADR-0004](docs/adr/0004-llm-provider-ollama.md).

### Testes e evals

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m trusted_analytics.evals --provider scripted              # regressão do pipeline (100%)
.\.venv\Scripts\python.exe -m trusted_analytics.evals --provider scripted --degraded   # regressão simulada (sai com código 1)
```

O modo `scripted` usa um oráculo derivado do próprio gabarito: prova que o **pipeline** não regrediu e que o gate consegue falhar. **Não mede a qualidade de um LLM.**

## Limites conhecidos

- **Fidelidade do texto:** a checagem dos números citados tolera 1% de diferença. A tabela e o gráfico vêm direto do banco e são a fonte correta.
- **Perguntas de causa** ("por que caiu?"): o robô deve dizer que a base não permite provar; modelos pequenos às vezes respondem de forma confusa.
- **Memória e cache** comparam palavras, não significado, e a memória é global, sem separação por usuário.
- **API** sem limite de taxa: pensada para uso local (`API_KEY` opcional).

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

## Estrutura

```
src/trusted_analytics/
  insights.py    achados do painel, calculados pelo catálogo (sem LLM)
  agents/        grafo LangGraph, nós, prompts, LLM, cache
  guardrails/    validação de SQL somente leitura
  semantic/      catálogo de métricas (metrics.yml) e gerador de SQL
  mcp_server/    AnalyticsTools (ferramentas) e MCP server
  memory/        memória em processo e em Redis
  evals/         harness, correção, modo offline
  api/           FastAPI e serviço de aplicação
site/            página Carteira Aberta (HTML, CSS e JavaScript, sem dependências)
divulgacao/      carrossel do LinkedIn, gerado dos mesmos dados da página
ui/              painel Streamlit para perguntas livres
dbt/             staging e marts do Novo CAGED (DuckDB)
evals/           gabarito e relatórios
scripts/         download do CAGED, dados fictícios, banco do agente, página e carrossel
tests/           testes automáticos
docs/            roadmap, arquitetura, diagrama e ADRs
```

| Camada | Ferramenta |
|---|---|
| Orquestração | LangGraph |
| LLM | demo (sem custo), APIs compatíveis com OpenAI (planos gratuitos), Ollama ou Claude |
| Dados | dbt-core + DuckDB |
| Memória e cache | Redis, com fallback em processo |
| Observabilidade | trace próprio; Langfuse opcional |
| API e painel local | FastAPI e Streamlit |
| Página | HTML, CSS e JavaScript puros |
| Qualidade | pytest, ruff, gabarito próprio, GitHub Actions |

Código em inglês; mensagens, prompts e documentação em português. Veja também o [roadmap](docs/PLANO.md) e o [guia de arquitetura](docs/ARQUITETURA.md).
