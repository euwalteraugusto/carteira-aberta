# ADR-0004: Camada de abstração de LLM (custo zero por padrão)

**Status:** aceito (nenhum modelo real foi medido ainda)

## Princípio: custo zero
O projeto não deve exigir pagamento. A ordem de preferência é: `demo` (nada a configurar) > `openai_compat` com plano gratuito > `ollama` local > `anthropic` (pago, opcional).

## Verificação dos provedores gratuitos (dezembro de 2026)
- **GitHub Models:** testado e **descartado**. O endpoint `models.github.ai` responde `200 OK` com o texto "OK" até para o catálogo de modelos, o que indica serviço desativado, e fontes públicas dizem que foi encerrado em 2026.
- **Groq, OpenRouter e Google AI Studio:** oferecem plano gratuito sem cartão, com limite de requisições (os valores mudam com frequência e as fontes divergem; consulte o console de cada provedor). Todos exigem criar conta e chave. Por isso o provedor `openai_compat` é genérico (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`) e não prende o projeto a nenhum deles.
- Planos gratuitos devolvem erros 429 (limite de taxa): o cliente tenta de novo até 6 vezes e o harness aceita `--pause` entre casos.
- Planos gratuitos de alguns provedores podem usar os dados enviados para treinar modelos: use apenas dados públicos ou sintéticos (é o caso deste projeto).

## Contexto original

## Contexto
O objetivo é manter o custo baixo. O Ollama é gratuito e roda modelos localmente, mas depende de hardware. A máquina de desenvolvimento tem pouca RAM, não tem GPU dedicada e não tem Docker.

## Decisão
1. O código acessa o modelo por **uma camada de abstração** (`LLM_PROVIDER=demo|openai_compat|ollama|anthropic`), usando as classes de chat do LangChain (`ChatAnthropic`, `ChatOllama`). Trocar de provedor não toca nos agentes.
2. **Medição de um modelo real:** via `openai_compat` com um plano gratuito, com cache de respostas por pergunta normalizada para repetir perguntas sem gastar a cota.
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
