-- Dados 100% fictícios para demonstração e homologação.
-- Este arquivo é executado em resets locais e deve ser aplicado somente ao
-- projeto financeiro-pro-demo (ref: rikafinyvhivkilnsyxf).
-- Reexecutar este seed restaura os registros identificados pelos IDs abaixo.
-- Nunca use este arquivo em produção.

begin;

with periodo as (
    select
        date_trunc('month', (timezone('America/Sao_Paulo', now())::date))::date as inicio,
        extract(year from (timezone('America/Sao_Paulo', now())::date))::integer as ano,
        case extract(month from (timezone('America/Sao_Paulo', now())::date))::integer
            when 1 then 'JANEIRO'
            when 2 then 'FEVEREIRO'
            when 3 then 'MARÇO'
            when 4 then 'ABRIL'
            when 5 then 'MAIO'
            when 6 then 'JUNHO'
            when 7 then 'JULHO'
            when 8 then 'AGOSTO'
            when 9 then 'SETEMBRO'
            when 10 then 'OUTUBRO'
            when 11 then 'NOVEMBRO'
            else 'DEZEMBRO'
        end as mes
)
insert into public.configuracao_disponibilidade
    (id, saldo_inicial, data_base)
select 1, 3600.00, inicio from periodo
on conflict (id) do update
set saldo_inicial = excluded.saldo_inicial,
    data_base = excluded.data_base,
    atualizado_em = now();

insert into public.recorrencias (
    id, descricao, valor, tipo, categoria, forma_pagamento,
    vencimento, periodicidade, dia_programado, data_inicio, data_fim,
    status_recorrencia
)
select
    900001,
    'Assinatura de streaming',
    39.90,
    'Despesa',
    'Lazer & Presentes',
    'PIX',
    least(15, extract(day from (timezone('America/Sao_Paulo', now())::date))::integer),
    'Mensal',
    least(15, extract(day from (timezone('America/Sao_Paulo', now())::date))::integer),
    date_trunc('month', (timezone('America/Sao_Paulo', now())::date))::date,
    null,
    'Ativa'
on conflict (id) do update
set descricao = excluded.descricao,
    valor = excluded.valor,
    tipo = excluded.tipo,
    categoria = excluded.categoria,
    forma_pagamento = excluded.forma_pagamento,
    vencimento = excluded.vencimento,
    periodicidade = excluded.periodicidade,
    dia_programado = excluded.dia_programado,
    data_inicio = excluded.data_inicio,
    data_fim = excluded.data_fim,
    status_recorrencia = excluded.status_recorrencia,
    atualizado_em = now();

with periodo as (
    select
        date_trunc('month', (timezone('America/Sao_Paulo', now())::date))::date as inicio,
        (date_trunc('month', (timezone('America/Sao_Paulo', now())::date)) + interval '1 month')::date as proximo_inicio,
        extract(year from (timezone('America/Sao_Paulo', now())::date))::integer as ano,
        extract(year from ((timezone('America/Sao_Paulo', now())::date) + interval '1 month'))::integer as proximo_ano,
        extract(day from (timezone('America/Sao_Paulo', now())::date))::integer as dia_atual,
        case extract(month from (timezone('America/Sao_Paulo', now())::date))::integer
            when 1 then 'JANEIRO'
            when 2 then 'FEVEREIRO'
            when 3 then 'MARÇO'
            when 4 then 'ABRIL'
            when 5 then 'MAIO'
            when 6 then 'JUNHO'
            when 7 then 'JULHO'
            when 8 then 'AGOSTO'
            when 9 then 'SETEMBRO'
            when 10 then 'OUTUBRO'
            when 11 then 'NOVEMBRO'
            else 'DEZEMBRO'
        end as mes,
        case extract(month from ((timezone('America/Sao_Paulo', now())::date) + interval '1 month'))::integer
            when 1 then 'JANEIRO'
            when 2 then 'FEVEREIRO'
            when 3 then 'MARÇO'
            when 4 then 'ABRIL'
            when 5 then 'MAIO'
            when 6 then 'JUNHO'
            when 7 then 'JULHO'
            when 8 then 'AGOSTO'
            when 9 then 'SETEMBRO'
            when 10 then 'OUTUBRO'
            when 11 then 'NOVEMBRO'
            else 'DEZEMBRO'
        end as proximo_mes,
        least(15, extract(day from (timezone('America/Sao_Paulo', now())::date))::integer) as dia_recorrencia
),
registros as (
    select
        910001::integer as id, p.mes, p.ano, 'Salário'::text as descricao,
        6200.00::double precision as valor, 'Receita'::text as tipo,
        'Pago'::text as status, 'Outros'::text as categoria,
        null::integer as parcela_atual, null::integer as total_parcelas,
        null::text as grupo_parcelamento, null::integer as vencimento,
        'PIX'::text as forma_pagamento,
        p.inicio + least(4, greatest(0, p.dia_atual - 1)) as data_transacao,
        p.inicio + least(4, greatest(0, p.dia_atual - 1)) as data_liquidacao,
        null::bigint as recorrencia_id,
        null::date as competencia_ocorrencia
    from periodo p

    union all
    select 910002, p.mes, p.ano, 'Aluguel', 1750.00, 'Despesa',
        'Pago', 'Moradia', null, null, null, 5, 'PIX',
        p.inicio + least(6, greatest(0, p.dia_atual - 1)),
        p.inicio + least(6, greatest(0, p.dia_atual - 1)), null, null
    from periodo p

    union all
    select 910003, p.mes, p.ano, 'Mercado do mês', 680.35, 'Despesa',
        'Pago', 'Mercado', null, null, null, 10, 'Crédito',
        p.inicio + least(9, greatest(0, p.dia_atual - 1)),
        p.inicio + least(9, greatest(0, p.dia_atual - 1)), null, null
    from periodo p

    union all
    select 910004, p.mes, p.ano, 'Combustível', 245.00, 'Despesa',
        'Pago', 'Transporte', null, null, null, 13, 'Débito',
        p.inicio + least(12, greatest(0, p.dia_atual - 1)),
        p.inicio + least(12, greatest(0, p.dia_atual - 1)), null, null
    from periodo p

    union all
    select 910005, p.mes, p.ano, 'Conta de energia', 218.70, 'Despesa',
        'Pendente', 'Utilidades', null, null, null, 20, 'PIX',
        null, null, null, null
    from periodo p

    union all
    select 910006, p.mes, p.ano, 'Internet residencial', 119.90, 'Despesa',
        'Pendente', 'Utilidades', null, null, null, 25, 'PIX',
        null, null, null, null
    from periodo p

    union all
    select 910007, p.mes, p.ano, 'Smartphone 3/10', 279.90, 'Despesa',
        'Pendente', 'Outros', 3, 10,
        '90000000-0000-0000-0000-000000000001', 12, 'Crédito',
        p.inicio + least(9, greatest(0, p.dia_atual - 1)), null, null, null
    from periodo p

    union all
    select 910008, p.proximo_mes, p.proximo_ano, 'Smartphone 4/10',
        279.90, 'Despesa', 'Pendente', 'Outros', 4, 10,
        '90000000-0000-0000-0000-000000000001', 12, 'Crédito',
        p.inicio + least(9, greatest(0, p.dia_atual - 1)), null, null, null
    from periodo p

    union all
    select 910009, p.mes, p.ano, 'Assinatura de streaming',
        39.90, 'Despesa', 'Pendente', 'Lazer & Presentes',
        null, null, null, p.dia_recorrencia, 'PIX',
        p.inicio + (p.dia_recorrencia - 1), null, 900001,
        p.inicio
    from periodo p
)
insert into public.transacoes (
    id, mes, ano, descricao, valor, tipo, status, categoria,
    parcela_atual, total_parcelas, grupo_parcelamento, vencimento,
    forma_pagamento, data_transacao, data_liquidacao,
    recorrencia_id, competencia_ocorrencia
)
select
    id, mes, ano, descricao, valor, tipo, status, categoria,
    parcela_atual, total_parcelas, grupo_parcelamento, vencimento,
    forma_pagamento, data_transacao, data_liquidacao,
    recorrencia_id, competencia_ocorrencia
from registros
on conflict (id) do update
set mes = excluded.mes,
    ano = excluded.ano,
    descricao = excluded.descricao,
    valor = excluded.valor,
    tipo = excluded.tipo,
    status = excluded.status,
    categoria = excluded.categoria,
    parcela_atual = excluded.parcela_atual,
    total_parcelas = excluded.total_parcelas,
    grupo_parcelamento = excluded.grupo_parcelamento,
    vencimento = excluded.vencimento,
    forma_pagamento = excluded.forma_pagamento,
    data_transacao = excluded.data_transacao,
    data_liquidacao = excluded.data_liquidacao,
    recorrencia_id = excluded.recorrencia_id,
    competencia_ocorrencia = excluded.competencia_ocorrencia;

-- O seed usa IDs fixos altos para ser reaplicável. Ajustamos as sequências
-- para que os próximos INSERTs sem ID continuem a partir do maior registro.
select setval(
    pg_get_serial_sequence('public.transacoes', 'id'),
    greatest(coalesce((select max(id) from public.transacoes), 1), 1),
    true
);
select setval(
    pg_get_serial_sequence('public.recorrencias', 'id'),
    greatest(coalesce((select max(id) from public.recorrencias), 1), 1),
    true
);
select setval(
    pg_get_serial_sequence('public.dividas_informais', 'id'),
    greatest(coalesce((select max(id) from public.dividas_informais), 1), 1),
    true
);

insert into public.dividas_informais
    (id, pessoa, descricao, valor, tipo, status, observacao)
values
    (920001, 'Mariana', 'Divisão da hospedagem', 180.00,
     'Eu devo', 'Pendente', 'Dado fictício de demonstração.'),
    (920002, 'Rafael', 'Reembolso de ingresso', 95.00,
     'Me devem', 'Pendente', 'Dado fictício de demonstração.')
on conflict (id) do update
set pessoa = excluded.pessoa,
    descricao = excluded.descricao,
    valor = excluded.valor,
    tipo = excluded.tipo,
    status = excluded.status,
    observacao = excluded.observacao;

select setval(
    pg_get_serial_sequence('public.dividas_informais', 'id'),
    greatest(coalesce((select max(id) from public.dividas_informais), 1), 1),
    true
);

commit;
