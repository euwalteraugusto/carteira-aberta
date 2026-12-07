# ADR-0001: LangGraph para orquestração dos agentes

**Status:** aceito

## Contexto
O fluxo tem etapas bem definidas, um loop de correção (critic → SQL agent), necessidade de pausar para aprovação humana e de retomar execuções.

## Decisão
Usar **LangGraph**: grafo explícito com estado tipado, `interrupt` para human-in-the-loop e boa integração com Langfuse. O checkpointer atual é em memória do processo (`InMemorySaver`); um checkpointer persistente em Redis é evolução planejada (ver ADR-0005).

## Alternativas
- Claude Agent SDK: ótimo para agentes autônomos com ferramentas, mas o fluxo aqui é mais determinístico, e o grafo explícito é mais fácil de explicar e testar.
- Framework próprio: mais controle, mais código para manter e menos valor didático.

## Consequências
+ Fluxo visível e testável por nó; padrão conhecido no mercado.
- Curva de aprendizado de estado e reducers; é preciso cuidar para não superengenheirar.
- Com checkpointer em memória, execuções pausadas se perdem ao reiniciar o processo.
