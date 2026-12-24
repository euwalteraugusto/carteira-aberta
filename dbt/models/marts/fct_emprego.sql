-- Todas as profissões. Grão: mês x UF x ocupação x faixa etária x sexo.
-- As médias saem de soma / quantidade, para continuarem corretas em qualquer recorte.
select
    mes,
    ano,
    uf,
    cbo,
    ocupacao,
    coalesce(area_ti, 'Fora de TI')                              as area_ti,
    case when area_ti is null then 'Não' else 'Sim' end          as em_ti,
    case when month(mes) <= 10 then 'Sim' else 'Não' end         as jan_a_out,
    faixa_etaria,
    sexo,
    sum(peso * is_admissao)::integer                             as admissoes,
    sum(peso * (1 - is_admissao))::integer                       as desligamentos,
    sum(peso * (2 * is_admissao - 1))::integer                   as saldo,
    coalesce(sum(peso * salario_admissao), 0)                    as salario_soma,
    coalesce(sum(peso * salario_admissao * fator_real), 0)       as salario_real_soma,
    coalesce(sum(peso) filter (where salario_admissao is not null), 0)::integer as salario_n
from {{ ref('stg_movimentacoes') }}
group by all
