# Roadmap e estado do projeto

## Objetivo

Um agente de analytics confiável, de ponta a ponta, que demonstra arquitetura multi-agente, memória, guardrails em camadas, observabilidade e um harness de avaliação.

## Estado atual

| Componente | Estado | Observação |
|---|---|---|
| Dados e semantic layer | pronto | dbt + DuckDB, 9 métricas; conferido com o número oficial do Novo CAGED |
| Agentes (LangGraph) | pronto | 10 nós; testado com LLM roteirizado; medição com modelo real: 37 de 42, sendo 10 de 12 nas inéditas |
| Segurança em camadas | pronto | ver ADR-0006, com limites documentados |
| Memória e cache | pronto com ressalvas | Redis real testado no CI; recall por palavras; mem0 planejado |
| Eval harness e CI | pronto com ressalvas | o gate offline mede o pipeline, não um LLM |
| API e interface | pronto | verificados no modo demo e com modelo real |

## Próximos passos

1. **Corrigir os erros da medição** (37 de 42): avisar quando o salário é corrigido pela inflação e respeitar a ocupação exata. Medir de novo exige perguntas inéditas novas.
2. **Publicar o painel** em hospedagem gratuita. O banco do agente tem cerca de 190 MB, acima do limite de 100 MB por arquivo do GitHub: precisa ser reduzido ou distribuído à parte.
3. **Langfuse:** enviar as notas dos evals junto com os traces.
4. **Busca semântica:** trocar o recall por palavras por embeddings.
5. **Benchmark local** com Ollama (ADR-0004).
6. **Atualizar os dados** quando novos meses forem divulgados.

## Custos

- Software: tudo open source ou com plano gratuito.
- LLM: custo zero por princípio. Padrão `demo`; medição real com planos gratuitos de provedores compatíveis com OpenAI (limite de requisições, sem cartão). Anthropic é opcional e pago.

## Riscos

| Risco | Mitigação |
|---|---|
| Resultados com LLM real piores que o esperado | O harness mede; ajustar prompts e o critic com os números |
| Golden set pequeno | Ampliar antes de divulgar números |
| Langfuse self-host é pesado | Usar o Cloud no plano gratuito |
| Sem Docker no ambiente de desenvolvimento | Redis via WSL, serviço gerenciado ou fallback em processo |
| Ollama pode não rodar bem em hardware modesto | Abstração de provedor; benchmark em outra máquina |
| Leitura exagerada dos achados | Dizer no painel, no README e no prompt o que os dados não provam |
