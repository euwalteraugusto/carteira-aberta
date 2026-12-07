# Roadmap e estado do projeto

## Objetivo

Um agente de analytics confiável, de ponta a ponta, que demonstra arquitetura multi-agente, memória, guardrails em camadas, observabilidade e um harness de avaliação.

## Estado atual

| Componente | Estado | Observação |
|---|---|---|
| Dados e semantic layer | pronto | dbt + DuckDB, 9 métricas; validado com dados sintéticos |
| Agentes (LangGraph) | pronto | 10 nós; testado com LLM roteirizado |
| Segurança em camadas | pronto | ver ADR-0006, com limites documentados |
| Memória e cache | pronto com ressalvas | Redis testado com `fakeredis`; recall por palavras; mem0 planejado |
| Eval harness e CI | pronto com ressalvas | o gate offline mede o pipeline, não um LLM |
| API e interface | pronto | verificados no modo demo |

## Próximos passos

1. **Dados reais:** carregar o Olist, rodar o `dbt build` e conferir os nomes de colunas.
2. **LLM real:** rodar o harness com Claude Haiku, registrar acurácia, custo e latência; ampliar o golden set (hoje 23 casos) e incluir paráfrases.
3. **Publicar:** criar o repositório remoto, abrir PR e ver o CI rodar; configurar o segredo `ANTHROPIC_API_KEY` para o workflow `evals-llm`.
4. **Langfuse:** criar um projeto no plano gratuito, definir as chaves e validar os traces; enviar scores dos evals.
5. **Redis real:** validar com um servidor (WSL, Docker ou serviço gerenciado) e avaliar um checkpointer persistente.
6. **Busca semântica:** trocar o recall por palavras por embeddings (mem0 ou Redis Stack), o que também permitiria cache semântico.
7. **Banco restrito para o agente:** expor apenas as tabelas de fatos (ver limites da ADR-0006).
8. **Benchmark local:** comparar um modelo via Ollama com a API (ver ADR-0004).
9. **Licença:** escolher a licença do repositório e confirmar a do dataset (CC BY-NC-SA 4.0, a confirmar).

## Custos

- Software: tudo open source ou com plano gratuito.
- LLM: a estimativa de poucos dólares para o desenvolvimento ainda não foi medida; o harness registra tokens por caso para medir de verdade.

## Riscos

| Risco | Mitigação |
|---|---|
| Resultados com LLM real piores que o esperado | O harness mede; ajustar prompts e o critic com os números |
| Golden set pequeno | Ampliar antes de divulgar números |
| Langfuse self-host é pesado | Usar o Cloud no plano gratuito |
| Sem Docker no ambiente de desenvolvimento | Redis via WSL, serviço gerenciado ou fallback em processo |
| Ollama pode não rodar bem em hardware modesto | Abstração de provedor; benchmark em outra máquina |
| Dataset com licença não comercial | Não versionar os dados; confirmar a licença antes de publicar derivados |
