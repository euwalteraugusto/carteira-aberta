# Plano do projeto

## Objetivo

Construir, ponta a ponta, um agente de analytics **confiável** e publicá-lo como projeto de portfólio (GitHub + série de posts no LinkedIn), demonstrando: arquitetura multi-agente, memória de curto e longo prazo, harness de avaliação, guardrails e observabilidade.

## Estado atual

| Fase | Estado | Observação |
|---|---|---|
| 0 - Planejamento | concluída | ADRs 0001 a 0005, diagrama |
| 1 - Dados e semantic layer | concluída (dados sintéticos) | falta rodar com o Olist real |
| 2 - Agentes (LangGraph) | concluída | testada com LLM roteirizado; falta medir com LLM real |
| 3 - Memória e guardrails | concluída com ressalvas | Redis testado com fakeredis; recall por palavras, sem embeddings; mem0 planejado |
| 4 - Harness e observabilidade | concluída com ressalvas | gate de regressão provado offline; Langfuse só testado desligado |
| UI e API | concluídas | verificadas ao vivo no modo demo |

## Pendências para publicar

1. **Dados reais:** baixar o Olist (conta no Kaggle), rodar `dbt build` e conferir os nomes de colunas.
2. **LLM real:** rodar o harness com Claude Haiku e registrar acurácia, custo e latência; ampliar o golden set para 40-60 casos.
3. **Repositório no GitHub:** criar o remoto, publicar a branch, abrir PR e ver o CI rodar.
4. **Langfuse:** criar projeto no plano gratuito, definir as chaves e capturar prints dos traces.
5. **Redis de verdade:** validar com um servidor real (WSL, Docker ou serviço gerenciado).
6. **Benchmark Ollama:** em máquina com mais recursos (ver ADR-0004).
7. **Material de divulgação:** exportar o diagrama em PNG, gravar um GIF da interface, escrever os posts.
8. **Licença do repositório** e checagem da licença do Olist (CC BY-NC-SA 4.0, a confirmar).

## O que cada fase entregou

### Fase 1 - Dados e semantic layer
dbt + DuckDB com `staging` e `marts` (`fct_orders`, `fct_order_items`); catálogo de 9 métricas em YAML; MCP server com `list_metrics`, `describe_table`, `query_metric`, `run_sql_readonly`; gerador de dados sintéticos no esquema do Olist.

### Fase 2 - Agentes
Grafo LangGraph de 10 nós com estado tipado: guardrail de entrada, recall de memória, planner, schema agent, SQL agent, aprovação humana (opcional), critic (valida e executa), escrita de memória, viz agent, narrative agent. Retentativa com a crítica no prompt, limite de 3 tentativas, fallbacks para plano ou métrica inválidos.

### Fase 3 - Memória e guardrails
Memória em Redis com fallback em processo; cache de respostas por pergunta normalizada; mascaramento de PII; SQL somente leitura em duas camadas; timeout e limite de linhas; `interrupt` para aprovação humana de SQL livre.

### Fase 4 - Harness e observabilidade
Golden set de 16 casos (`answer`, `blocked`, `unsafe`) com SQL de referência executado ao vivo; métricas de acurácia de execução, segurança, grounding, latência, tentativas e tokens; gate no CI; regressão simulada que prova que o gate falha quando deve; Langfuse opcional.

## Série de posts (LinkedIn)

1. Arquitetura: por que text-to-SQL sozinho não basta
2. Semantic layer: métricas definidas uma vez, SQL sem LLM
3. O critic que executa: validar com o banco, não só com opinião
4. Eval harness: como medir um agente e travar regressões no CI (incluindo a prova de que o gate falha)
5. Defesa em camadas: guardrail de SQL + banco read-only
6. Modelo local (Ollama) vs API: quanto se perde em acurácia de SQL, e quanto se economiza
7. Custo, latência e lições aprendidas (com números reais dos traces)

## Custos

- Software: R$ 0 (tudo open source / free tier).
- LLM: Haiku no desenvolvimento com cache (estimativa de poucos dólares no projeto inteiro). Ollama é gratuito, mas a máquina atual (7,7 GB de RAM, sem GPU) não é adequada; ver ADR-0004.
- Langfuse: Cloud (plano hobby gratuito) ou self-host. Ver ADR-0002.

## Riscos

| Risco | Mitigação |
|---|---|
| Resultados com LLM real piores que o esperado | O harness mede isso; ajustar prompts e o critic com os números na mão |
| Golden set pequeno demais | Ampliar para 40-60 casos antes de divulgar números |
| Langfuse self-host é pesado | Usar o Cloud hobby |
| Docker não está instalado e a máquina tem 7,7 GB de RAM | Redis via WSL, serviço gerenciado ou fallback em processo |
| Ollama pode não rodar neste hardware | Abstração de provedor; benchmark em outra máquina |
| Dataset com licença não comercial | Não versionar os dados; confirmar a licença antes de publicar |
