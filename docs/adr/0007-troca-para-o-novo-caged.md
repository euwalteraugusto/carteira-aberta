# ADR-0007: Troca do dataset - Novo CAGED

**Status:** aceito (substitui a [ADR-0003](0003-escolha-do-dataset.md))

## Contexto
A primeira versão usava o Olist. A técnica funcionava, mas o tema (pedidos de 2016 a 2018) não despertava curiosidade, e não havia número oficial externo para conferir as respostas.

## Decisão
Usar os microdados do **Novo CAGED** (Ministério do Trabalho e Emprego), de janeiro de 2022 a outubro de 2026, para perguntar o que mudou no emprego e nos salários, com foco em tecnologia.

## Por que
- **Dá para conferir com o governo.** O teste `reproduz_numeros_oficiais` compara outubro de 2026 com a divulgação oficial: contratações, desligamentos e salário médio de admissão.
- **Tem regra de negócio de verdade.** O número ajustado é `MOV + FOR - EXC` (no prazo, fora do prazo, exclusões), agrupado pelo mês da movimentação. É o tipo de regra que um modelo erra sozinho e que justifica a semantic layer.
- **É público, gratuito e sem identificação de pessoas ou empresas.**

## O que os dados não permitem concluir
- **Causa.** Mostram o que mudou, não o motivo. O prompt do narrative proíbe atribuir mudanças à IA.
- **Todo o mercado.** Só há emprego com carteira assinada: PJ, autônomos e informais ficam fora.
- **Salário de quem já está empregado.** Só o de contratação.
- **Senioridade.** Não existe o campo; a faixa de 18 a 24 anos é uma aproximação.

## Cuidados
- 2026 vai só até outubro: comparações entre anos usam a dimensão `jan_a_out`.
- Meses recentes ainda recebem declarações atrasadas e podem ser revisados.
- O saldo por idade é enviesado (jovens entram mais do que saem); para eles, use contratações.
- CBO 317115 ("programador") é programador de máquina CNC e fica fora de tecnologia.
- Rankings de salário exigem pelo menos 30 contratações por grupo.
- Os microdados não são versionados: `scripts/download_caged.py` baixa do FTP oficial e `scripts/generate_synthetic_caged.py` gera dados fictícios no mesmo formato, usados no CI.

## Consequências
+ Tema atual e verificável.
- O download é lento (o servidor cai com frequência) e a montagem lê centenas de milhões de linhas.
