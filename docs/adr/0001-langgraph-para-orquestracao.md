# ADR-0001: LangGraph para orquestração dos agentes

**Status:** aceito

## Contexto
O fluxo tem etapas bem definidas, um loop de correção (critic → sql agent), necessidade de pausar para aprovação humana e de retomar conversas.

## Decisão
Usar **LangGraph**: grafo explícito com estado tipado, checkpointer (Redis), `interrupt` para human-in-the-loop e boa integração com Langfuse.

## Alternativas
- Claude Agent SDK: ótimo para agentes autônomos com ferramentas, mas o fluxo aqui é mais determinístico e o grafo explícito é mais fácil de explicar e testar.
- Framework próprio: mais controle, menos valor de portfólio e mais código para manter.

## Consequências
+ Fluxo visível e testável por nó; padrão conhecido no mercado.
- Curva de aprendizado de estado/reducers; cuidar para não superengenheirar.
