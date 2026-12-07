# ADR-0004: Camada de abstração de LLM (Claude, Ollama e demo)

**Status:** aceito (modelo local ainda não medido)

## Contexto
O objetivo é manter o custo baixo. O Ollama é gratuito e roda modelos localmente, mas depende de hardware. A máquina de desenvolvimento tem pouca RAM, não tem GPU dedicada e não tem Docker.

## Decisão
1. O código acessa o modelo por **uma camada de abstração** (`LLM_PROVIDER=anthropic|ollama|demo`), usando as classes de chat do LangChain (`ChatAnthropic`, `ChatOllama`). Trocar de provedor não toca nos agentes.
2. **Desenvolvimento:** Claude Haiku via API (custo estimado em centavos por sessão, ainda sem medição), com cache de respostas por pergunta normalizada para não pagar duas vezes pela mesma pergunta.
3. **Ollama como provedor suportado**, para rodar em máquina com mais recursos.
4. **`demo`:** um modelo roteirizado que só responde ao golden set, para ver o sistema funcionando sem chave de API.
5. **O harness de evals compara provedores** no mesmo golden set (acurácia, custo e latência). Isso permite responder "quanto se perde em acurácia de SQL com um modelo local?".

## Por que o Ollama não é o padrão agora
- Com pouca RAM e sem GPU, modelos úteis para SQL (7B ou mais) ficam lentos demais para iterar. CPUs muito antigas podem nem ser suportadas pelo binário (depende de instruções AVX). Isso precisa ser testado, não assumido.
- Modelos locais pequenos erram mais em SQL e em chamada de ferramentas, o que atrapalharia a depuração dos agentes.

## Pendências
- Instalar o Ollama e baixar modelos (espaço em disco e tempo de download).
- Uma máquina com mais recursos para o benchmark local.

## Consequências
+ Custo baixo e projeto portável entre provedores.
- Mais um eixo de teste; mitigado rodando o provedor local sob demanda.
