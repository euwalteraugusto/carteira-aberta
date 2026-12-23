# ADR-0005: Memória em Redis, cache por pergunta normalizada e aprovação humana

**Status:** aceito

## Contexto
O projeto precisa de memória de longo prazo, cache de respostas e human-in-the-loop. Restrições do ambiente de desenvolvimento: sem servidor Redis (nem Docker) e sem chave de API de LLM ou de embeddings.

## Decisões
1. **Memória de longo prazo em Redis** (`RedisMemoryStore`): índice invertido por palavra, persistente entre sessões, com fallback em processo. Funciona com qualquer cliente redis-py; os testes usam `fakeredis`, então rodam sem servidor.
2. **Só metadados estruturados viram memória** ("a métrica X com dimensões Y respondeu bem" ou o SQL validado), nunca o texto livre da pergunta. A memória é reinjetada em prompts futuros; texto de usuário ali seria um vetor de injeção. A pergunta (já com PII mascarada) serve só como chave de busca. No prompt, as memórias são marcadas como dados, não instruções.
3. **mem0 fica como evolução opcional.** Ele precisa de um LLM e de embeddings para extrair e buscar memórias, o que exige chaves e custo. O contrato `MemoryStore` (recall e remember) permite plugá-lo, ou Redis Stack com embeddings, sem mexer nos agentes.
4. **Cache de respostas por pergunta normalizada**, no nível da API (antes do grafo): minúsculas, sem acento, espaços colapsados, sem pontuação final. A pontuação interna é preservada ("> 100" e "< 100" são perguntas diferentes). A chave inclui a versão do warehouse, do catálogo de métricas e do provedor de LLM. Só respostas aprovadas entram, sem a pergunta original nem o `thread_id`. **Não é cache semântico por embeddings.** Em memória, é limitado a 256 itens; no Redis, tem TTL de 1 hora.
5. **Escrita de memória só após aprovação do critic**, para não memorizar respostas erradas.
6. **Aprovação humana opcional** (`require_sql_approval`) via `interrupt` do LangGraph: SQL livre escrito pelo modelo pausa antes de executar; métricas do catálogo não pausam. Execuções concluídas têm o estado apagado, e aprovações simultâneas da mesma execução são serializadas.
7. **Degradação graciosa:** se o Redis falhar durante a execução, a memória e o cache deixam de ajudar, mas a resposta não falha.
8. **Checkpointer em memória do processo** (`InMemorySaver`). Um checkpointer persistente em Redis exige Redis Stack e foi adiado.

## Limites conhecidos
- A memória é global, sem escopo por usuário.
- O recall por palavras é grosseiro (sem sinônimos). Embeddings melhorariam o recall e permitiriam cache semântico de verdade.
- Retomar execuções pausadas após reiniciar o processo exige o checkpointer persistente.
