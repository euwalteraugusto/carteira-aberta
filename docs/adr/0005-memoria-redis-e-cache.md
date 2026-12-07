# ADR-0005: Memória em Redis, cache por pergunta normalizada e aprovação humana

**Status:** aceito

## Contexto
A Fase 3 pedia memória de curto e longo prazo (Redis e/ou mem0), cache e human-in-the-loop. Restrições do ambiente: sem Docker/Redis server na máquina de desenvolvimento e sem chave de API de LLM/embeddings.

## Decisões
1. **Memória de longo prazo em Redis** (`RedisMemoryStore`): índice invertido por palavra, persistente entre sessões. Funciona com qualquer cliente redis-py; os testes usam `fakeredis`, então rodam sem servidor.
2. **mem0 fica como evolução opcional**, não como dependência. Ele precisa de um LLM e de um modelo de embeddings para extrair e buscar memórias, o que exige chaves e custo. O contrato `MemoryStore` (recall/remember) permite plugar mem0 ou Redis Stack (RediSearch, com embeddings) sem mexer nos agentes.
3. **Cache por pergunta normalizada** (`RedisAnswerCache`/`InMemoryAnswerCache`): minúsculas, sem acento nem pontuação, chave versionada pelo warehouse. **Não é cache semântico por embeddings**: perguntas parafraseadas não dão hit. Só respostas aprovadas entram no cache.
4. **Escrita de memória só após aprovação do critic**, para não memorizar respostas erradas.
5. **Aprovação humana opcional** (`require_sql_approval=True`) via `interrupt` do LangGraph: SQL livre escrito pelo modelo pausa antes de executar; métricas do catálogo (fórmulas oficiais) não pausam.
6. **Timeout de consulta** (padrão 15 s) no warehouse, além do limite de linhas e do banco read-only.
7. **Checkpointer em memória do processo** (`InMemorySaver`). Um checkpointer persistente em Redis exige Redis Stack (módulos de busca) e foi adiado.

## Consequências
+ Tudo testado offline e de forma determinística.
- Recall por palavras é grosseiro (sem sinônimos). Um upgrade para embeddings melhoraria o recall e permitiria cache semântico de verdade.
- Retomar execuções pausadas após reiniciar o processo exige o checkpointer persistente (pendente).
