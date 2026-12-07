# Guia de arquitetura e diagramas

Este documento explica **como pensar e desenhar** a arquitetura, usando este projeto como exemplo.

## Como desenhar uma arquitetura (método)

1. **Comece pelo contexto.** Quem usa o sistema e com o que ele conversa por fora? (Usuário, LLM, banco de dados.) É o diagrama mais simples e o que você mostra primeiro.
2. **Desça um nível: containers.** Que processos e serviços existem? (API, grafo de agentes, MCP server, Redis, Langfuse.) Cada caixa é algo que roda.
3. **Desça mais um nível: componentes.** Dentro do serviço que importa (aqui, o grafo LangGraph), quais são os nós e como o fluxo decide o caminho.
4. **Desenhe os fluxos, não só as caixas.** Seta com rótulo ("SQL", "traces", "retry") vale mais que caixa bonita.
5. **Um diagrama, uma pergunta.** Se o diagrama responde duas perguntas, divida em dois.

Isso é uma versão simplificada do modelo **C4** (Contexto, Containers, Componentes), padrão da indústria. Vale pesquisar depois.

## Nível 1 - Contexto

```mermaid
flowchart LR
    U([Analista / Gestor]) -->|pergunta em linguagem natural| S[Trusted Analytics Agent]
    S -->|resposta, gráfico, SQL usado| U
    S -->|prompts| L[(API do LLM - Claude)]
    S -->|consultas read-only| D[(Warehouse DuckDB)]
    S -->|traces e avaliações| O[Langfuse]
```

## Nível 2 - Containers

```mermaid
flowchart TB
    UI[Streamlit] --> API[FastAPI]
    API --> AG[Serviço de agentes<br/>LangGraph]
    AG --> MCP[MCP Server]
    MCP --> DB[(DuckDB + dbt)]
    AG --> RD[(Redis Stack)]
    AG --> MEM[mem0]
    MEM --> RD
    AG -.-> LF[Langfuse]
    EVAL[Eval harness] --> AG
```

## Nível 3 - Componentes (o grafo)

Ver o diagrama principal no [README](../README.md). Pontos de atenção:

- **Loop critic → sql agent** tem limite de tentativas (ex.: 3) para evitar loop infinito e custo descontrolado.
- **Guardrail de entrada** roda antes de qualquer LLM caro.
- **`interrupt` do LangGraph** pausa o fluxo para aprovação humana em consultas acima de um custo estimado.
- **Escrita de memória** só acontece depois do critic aprovar, para não memorizar respostas erradas.

## Como usar o Excalidraw

1. Abra [excalidraw.com](https://excalidraw.com).
2. Menu (☰) → *Open* → selecione `docs/diagramas/arquitetura.excalidraw`.
3. Edite à vontade. Para salvar de volta: *Save to...* e sobrescreva o arquivo.
4. Para o LinkedIn: *Export image* → PNG com fundo e escala 2x.

Dicas: use cores por camada (agentes, dados, infra, observabilidade), alinhe com `Ctrl+Shift+A`/`D` e mantenha no máximo ~12 caixas por diagrama.
