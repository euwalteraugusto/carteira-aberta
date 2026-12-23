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
    S -->|prompts| L[(LLM: Claude, Ollama ou demo)]
    S -->|consultas read-only| D[(Warehouse DuckDB)]
    S -.->|traces, opcional| O[Langfuse]
```

## Nível 2 - Containers

```mermaid
flowchart TB
    UI[Streamlit] --> API[FastAPI<br/>+ cache de respostas]
    API --> AG[Serviço de agentes<br/>LangGraph]
    AG --> T[AnalyticsTools]
    MCP[MCP Server<br/>clientes externos] --> T
    T --> DB[(DuckDB + dbt)]
    AG --> RD[(Redis<br/>fallback em processo)]
    API --> RD
    AG -.-> LF[Langfuse opcional]
    EVAL[Eval harness] --> AG
```

O grafo usa `AnalyticsTools` em processo; o MCP server é uma segunda porta de entrada para as mesmas ferramentas. mem0 e Redis Stack com embeddings são evolução planejada (ver [ADR-0005](adr/0005-memoria-redis-e-cache.md)).

## Nível 3 - Componentes (o grafo)

Ver o diagrama principal no [README](../README.md). Onde ver cada nó no código: `src/trusted_analytics/agents/nodes.py` (nós e roteadores) e `graph.py` (montagem). Pontos de atenção:

- **Nem todo nó usa LLM.** Só planner, SQL agent (quando é SQL livre), critic (revisão semântica de SQL livre) e narrative chamam o modelo. Guardrail, recall, schema, escrita de memória e viz são determinísticos. No caminho "métrica do catálogo", o SQL é gerado sem LLM e só planner e narrative gastam tokens. Usar LLM só onde ele agrega reduz custo e erro.
- **O critic executa a consulta**, em modo somente leitura, antes de aprovar. Erro de SQL, resultado vazio e revisão semântica reprovada voltam ao SQL agent com o motivo.
- **Loop critic → SQL agent** tem limite de 3 tentativas para evitar loop infinito e custo descontrolado; ao estourar, o narrative responde honestamente que não conseguiu.
- **Guardrail de entrada** roda antes de qualquer LLM.
- **`interrupt` do LangGraph** (portão de aprovação, opcional) pausa o fluxo antes de executar SQL livre escrito pelo modelo. Métricas do catálogo não pausam.
- **Escrita de memória** só acontece depois do critic aprovar, para não memorizar respostas erradas.
- **Defesa em camadas** para SQL: guardrail textual, parser do DuckDB e banco somente leitura sem acesso externo, com limite de memória e timeout (ver [ADR-0006](adr/0006-seguranca-em-camadas.md)).

## Como usar o Excalidraw

1. Abra [excalidraw.com](https://excalidraw.com).
2. Menu (☰) → *Open* → selecione `docs/diagramas/arquitetura.excalidraw`.
3. Edite à vontade. Para salvar de volta: *Save to...* e sobrescreva o arquivo.
4. Para o LinkedIn: *Export image* → PNG com fundo e escala 2x.

Dicas: organize por camadas (faixas horizontais), use poucas cores (um acento para o que importa), borda tracejada para o que é opcional ou planejado, e rótulos nas setas que dizem o que trafega. Mantenha no máximo ~12 caixas por diagrama.

O arquivo foi gerado por script (JSON do Excalidraw), mas é totalmente editável na interface.
