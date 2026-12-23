-- Confere a primeira divulgação de outubro de 2026 (MTE, 30/11/2026), só com o arquivo MOV.
-- Retorna linha (falha) se algo divergir; não se aplica a dados sintéticos ou sem esse mês.
with calculado as (
    select
        sum(is_admissao)                                         as admissoes,
        sum(1 - is_admissao)                                     as desligamentos,
        round(avg(salario_admissao), 2)                          as salario_medio
    from {{ ref('stg_movimentacoes') }}
    where competencia = 202610 and arquivo = 'MOV'
)

select *
from calculado
where admissoes > 1000000  -- dados reais
    and (admissoes, desligamentos, salario_medio) is distinct from (2107702, 2104431, 2420.63)
