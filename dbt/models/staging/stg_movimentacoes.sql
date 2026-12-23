-- Uma linha por movimentação, com códigos traduzidos.
-- `peso` implementa o ajuste oficial: MOV + FOR (fora do prazo) - EXC (exclusões).
select
    m.competencia,
    make_date(m.competencia // 100, m.competencia % 100, 1)      as mes,
    m.competencia // 100                                         as ano,
    m.arquivo,
    case when m.arquivo = 'EXC' then -1 else 1 end               as peso,
    case when m.saldo = 1 then 1 else 0 end                      as is_admissao,
    coalesce(u.uf, 'Não identificada')                           as uf,
    lpad(m.cbo, 6, '0')                                          as cbo,
    coalesce(t.ocupacao_ti, c.ocupacao, 'Não identificada')      as ocupacao,
    t.area_ti,
    case
        when m.idade is null or m.idade < 14 or m.idade > 100 then 'Não identificada'
        when m.idade < 18 then 'Até 17'
        when m.idade < 25 then '18 a 24'
        when m.idade < 30 then '25 a 29'
        when m.idade < 40 then '30 a 39'
        when m.idade < 50 then '40 a 49'
        else '50 ou mais'
    end                                                          as faixa_etaria,
    case m.sexo when 1 then 'Homem' when 3 then 'Mulher' else 'Não identificado' end as sexo,
    case
        when m.instrucao between 1 and 6 then 'Até médio incompleto'
        when m.instrucao = 7 then 'Médio completo'
        when m.instrucao = 8 then 'Superior incompleto'
        when m.instrucao = 9 then 'Superior completo'
        when m.instrucao in (10, 11, 80) then 'Pós-graduação'
        else 'Não identificada'
    end                                                          as escolaridade,
    -- Regra oficial do salário de admissão: exclui intermitentes e valores fora de 0,3 a 150
    -- salários mínimos. Conferida com o número publicado para 10/2026 (R$ 2.420,63).
    case
        when m.saldo = 1 and m.intermitente = 0
            and m.salario between 0.3 * i.salario_minimo and 150 * i.salario_minimo
        then m.salario
    end                                                          as salario_admissao,
    i.fator_real
from {{ source('caged', 'movimentacoes') }} as m
inner join {{ ref('indices_mensais') }} as i using (competencia)
left join {{ ref('ufs') }}            as u on u.codigo_uf = m.uf
left join {{ ref('cbo_ocupacoes') }}  as c on c.cbo = lpad(m.cbo, 6, '0')
left join {{ ref('ocupacoes_ti') }}   as t on t.cbo = lpad(m.cbo, 6, '0')
where m.competencia >= {{ var('competencia_inicial') }}
