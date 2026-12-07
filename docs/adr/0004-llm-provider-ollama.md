# ADR-0004: Camada de abstração de LLM (Claude + Ollama)

**Status:** aceito (modelo local a validar)

## Contexto
O objetivo é manter o custo próximo de zero. O Ollama é gratuito e roda modelos localmente, mas depende de hardware.

Hardware da máquina de desenvolvimento (verificado em 2026-12-07): Intel Core i5 M 540 (2 núcleos, 2010), 7,7 GB de RAM, sem GPU dedicada, sem Docker instalado.

## Decisão
1. O código acessa o modelo por **uma camada de abstração** (`LLM_PROVIDER=anthropic|ollama` via variável de ambiente), usando as classes de chat do LangChain (`ChatAnthropic`, `ChatOllama`). Trocar de provedor não toca nos agentes.
2. **Desenvolvimento nesta máquina:** Claude Haiku via API (custo estimado de centavos por sessão), com cache semântico no Redis para repetir perguntas sem pagar de novo.
3. **Ollama como provedor suportado**, para rodar em máquina mais potente (ou nesta, só com modelos minúsculos para teste de fumaça).
4. **O harness de evals compara os provedores** no mesmo golden set: acurácia de execução × custo × latência. Isso vira conteúdo do projeto ("modelo local vs API: quanto você perde em acurácia de SQL?").

## Por que não Ollama como padrão agora
- 7,7 GB de RAM e CPU sem GPU: modelos úteis para SQL (7B+) ficam lentos demais para iterar, e CPUs muito antigas podem nem ser suportadas pelo binário do Ollama (que depende de instruções AVX). Isso precisa ser testado, não assumido.
- Modelos locais pequenos erram bem mais em SQL e em chamada de ferramentas (tool calling), o que atrapalharia a depuração dos agentes.

## O que precisa de confirmação do Walter
- Instalar o Ollama e baixar modelos (espaço em disco e tempo de download).
- Existir outra máquina (ou GPU) disponível para o benchmark local.

## Consequências
+ Custo mínimo e projeto portável entre provedores; ótimo ponto de arquitetura para o portfólio.
- Mais um eixo de teste (dois provedores) no CI; mitigado rodando o provedor local apenas sob demanda.
