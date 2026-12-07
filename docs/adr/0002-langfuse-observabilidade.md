# ADR-0002: Langfuse para observabilidade e datasets de eval

**Status:** aceito (hospedagem a confirmar na Fase 4)

## Decisão
Usar **Langfuse** para traces, custo/latência por nó e datasets de avaliação.

## Hospedagem
- Desenvolvimento: **Langfuse Cloud, plano hobby gratuito** (zero infraestrutura).
- Opcional no fim: self-host via Docker. A versão atual exige vários serviços (Postgres, ClickHouse, Redis, armazenamento de objetos), então é pesada para rodar junto do resto.

## Consequências
+ Traces prontos para prints nos posts.
- Dados de teste saem da máquina no Cloud: usar apenas dados públicos/sintéticos.
