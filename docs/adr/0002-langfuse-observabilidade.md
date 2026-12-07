# ADR-0002: Langfuse para observabilidade e datasets de eval

**Status:** aceito (integração pronta e opcional; ainda não validada com chaves reais)

## Decisão
Usar **Langfuse** para traces, custo e latência por nó. A integração (`observability.py`) só liga quando `LANGFUSE_PUBLIC_KEY` e `LANGFUSE_SECRET_KEY` existem; sem elas, nada muda. O sistema já tem um `trace` próprio por execução (nó, tempo, detalhes), que funciona sem Langfuse.

## Hospedagem
- Desenvolvimento: **Langfuse Cloud, plano hobby gratuito** (zero infraestrutura).
- Opcional: self-host via Docker. A versão atual exige vários serviços (Postgres, ClickHouse, Redis, armazenamento de objetos), então é pesada para rodar junto do resto.

## Consequências
+ Traces prontos para análise de custo e latência por nó.
- No Cloud, os dados de teste saem da máquina: usar apenas dados públicos ou sintéticos.
- Hoje o harness de evals envia traces, mas não envia scores ao Langfuse.
