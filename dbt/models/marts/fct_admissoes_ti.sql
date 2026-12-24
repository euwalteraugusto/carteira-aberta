-- Só tecnologia. Grão: 1 linha por contratação, o que permite mediana (a média é puxada por
-- poucos salários altos). Não desconta as exclusões (EXC), que não identificam a linha original.
select
    mes,
    ano,
    uf,
    cbo,
    ocupacao,
    area_ti,
    case when month(mes) <= 10 then 'Sim' else 'Não' end         as jan_a_out,
    faixa_etaria,
    sexo,
    escolaridade,
    salario_admissao                                             as salario,
    round(salario_admissao * fator_real, 2)                      as salario_real
from {{ ref('stg_movimentacoes') }}
where area_ti is not null
    and is_admissao = 1
    and arquivo <> 'EXC'
