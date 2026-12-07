# Plano do projeto

## Objetivo

Construir, ponta a ponta, um agente de analytics **confiável** e publicá-lo como projeto de portfólio (GitHub + série de posts no LinkedIn), demonstrando: arquitetura multi-agente, memória de curto e longo prazo, harness de avaliação, guardrails e observabilidade.

## O que o projeto entrega

1. Pergunta em linguagem natural → resposta com número, gráfico e explicação, citando a métrica e o SQL usados.
2. Métricas definidas **uma vez** numa semantic layer. O agente não improvisa fórmulas.
3. Um critic valida cada SQL (sintaxe, somente leitura, custo, coerência com a pergunta) antes de executar.
4. Memória: lembra definições e correções do usuário entre sessões.
5. Painel de traces (custo, latência, tokens por agente) no Langfuse.
6. Suíte de evals no CI: se uma mudança de prompt piora a acurácia, o build falha.

## Fases

### Fase 0 - Planejamento (atual)
- [x] Visão, stack e arquitetura
- [x] Escolher dataset: Olist (ADR-0003)
- [x] Decidir provedor de LLM: abstração Claude + Ollama (ADR-0004)
- [ ] Criar repositório no GitHub e estrutura de pastas
- [ ] Definir como rodar Redis sem Docker (ver riscos)

### Fase 1 - Dados e semantic layer
- Projeto dbt + DuckDB com camadas `staging` e `marts`
- Catálogo de métricas (YAML): nome, definição, SQL, dimensões permitidas
- MCP server com tools: `list_metrics`, `describe_table`, `run_sql_readonly`
- **Pronto quando:** consigo chamar as tools de um cliente MCP e obter resultados corretos.

### Fase 2 - Agentes (LangGraph)
- Grafo com planner, schema agent, sql agent, critic (com loop de retry limitado), viz, narrative
- Estado tipado (`TypedDict`/Pydantic) e saída estruturada em cada nó
- API FastAPI + UI Streamlit mínima
- **Pronto quando:** 10 perguntas de exemplo respondem ponta a ponta.

### Fase 3 - Memória e guardrails
- Redis: checkpointer do LangGraph (conversas retomáveis) + cache semântico
- mem0: preferências, definições aprendidas, correções
- Guardrails: SQL somente leitura, limite de linhas/custo, mascaramento de PII, aprovação humana (`interrupt` do LangGraph) em consultas caras
- **Pronto quando:** o agente reaproveita uma correção feita em sessão anterior.

### Fase 4 - Harness, observabilidade e publicação
- Langfuse integrado em todos os nós
- Golden set (40-60 perguntas com SQL/resultado esperado), métricas: acurácia de execução, taxa de alucinação de coluna, custo médio, latência p95
- LLM-as-judge para a narrativa
- Benchmark de provedores no mesmo golden set: Claude (API) vs Ollama (local), medindo acurácia, custo e latência
- GitHub Actions rodando o eval em PRs
- README final, GIF de demo, post de lançamento
- **Pronto quando:** CI falha ao degradar o prompt de propósito (prova de que o harness funciona).

## Série de posts (LinkedIn)

1. Arquitetura: por que text-to-SQL sozinho não basta
2. Semantic layer: métricas definidas uma vez
3. Memória curta (Redis) vs longa (mem0) em agentes
4. Eval harness: como medir um agente e travar regressões no CI
5. Modelo local (Ollama) vs API: quanto se perde em acurácia de SQL, e quanto se economiza
6. Custo, latência e lições aprendidas (com números reais dos traces)

## Custos

- Software: R$ 0 (tudo open source / free tier).
- LLM: Haiku no desenvolvimento com cache semântico (estimativa de poucos dólares no projeto inteiro). Ollama é gratuito, mas esta máquina (7,7 GB de RAM, sem GPU) não é adequada para modelos úteis; ver ADR-0004.
- Langfuse: Cloud (plano hobby gratuito) ou self-host. Ver ADR-0002.

## Riscos

| Risco | Mitigação |
|---|---|
| Escopo grande demais | Fases com "pronto quando"; cortar Streamlit ou mem0 antes de cortar evals |
| Langfuse self-host é pesado (várias dependências) | Começar no Cloud hobby |
| mem0 com Redis como vector store precisa de validação | Testar cedo na Fase 3; fallback para Qdrant |
| Custo de LLM nos evals | Haiku por padrão, Sonnet só no run final; cache de respostas |
| Docker não está instalado e a máquina tem 7,7 GB de RAM | Redis via WSL, serviço gerenciado gratuito ou Docker leve; decidir antes da Fase 3 (não instalar nada sem confirmação) |
| Ollama pode não rodar bem (ou não rodar) neste hardware | Abstração de provedor; benchmark local em outra máquina |
