-- Auditoria somente de leitura de pagamentos legados sem data_liquidacao.
-- Executar no SQL Editor do projeto correto. Este arquivo contém apenas SELECT.
-- Não atualizar data_liquidacao com data_transacao, criado_em ou competência.

-- 1. Resumo geral por ano.
select
    ano,
    count(*) as quantidade,
    round(coalesce(sum(valor), 0)::numeric, 2) as valor_total,
    count(*) filter (where forma_pagamento = 'Crédito') as credito_quantidade,
    round(coalesce(sum(valor) filter (where forma_pagamento = 'Crédito'), 0)::numeric, 2) as credito_total,
    count(*) filter (where forma_pagamento is null or btrim(forma_pagamento) = '') as forma_pagamento_ausente
from public.transacoes
where status = 'Pago'
  and data_liquidacao is null
group by ano
order by ano;

-- 2. Segmentação por competência, incluindo Crédito e campos ausentes.
select
    ano,
    upper(mes) as competencia,
    count(*) as quantidade,
    round(coalesce(sum(valor), 0)::numeric, 2) as valor_total,
    count(*) filter (where forma_pagamento = 'Crédito') as credito_quantidade,
    round(coalesce(sum(valor) filter (where forma_pagamento = 'Crédito'), 0)::numeric, 2) as credito_total,
    count(*) filter (where forma_pagamento is null or btrim(forma_pagamento) = '') as forma_pagamento_ausente,
    count(*) filter (where data_transacao is null) as data_operacao_ausente
from public.transacoes
where status = 'Pago'
  and data_liquidacao is null
group by ano, upper(mes)
order by ano,
    min(case upper(mes)
        when 'JANEIRO' then 1 when 'FEVEREIRO' then 2
        when 'MARÇO' then 3 when 'ABRIL' then 4
        when 'MAIO' then 5 when 'JUNHO' then 6
        when 'JULHO' then 7 when 'AGOSTO' then 8
        when 'SETEMBRO' then 9 when 'OUTUBRO' then 10
        when 'NOVEMBRO' then 11 when 'DEZEMBRO' then 12
    end);

-- 3. Qualidade dos campos dos registros legados.
select
    count(*) as quantidade,
    count(*) filter (where data_transacao is null) as sem_data_transacao,
    count(*) filter (where criado_em is null) as sem_criado_em,
    count(*) filter (where forma_pagamento is null or btrim(forma_pagamento) = '') as sem_forma_pagamento,
    count(*) filter (where tipo is null or btrim(tipo) = '') as sem_tipo,
    count(*) filter (where valor is null) as sem_valor,
    count(*) filter (where data_transacao is not null and criado_em is not null) as com_data_operacao_e_cadastro
from public.transacoes
where status = 'Pago'
  and data_liquidacao is null;

-- 4. Detalhe para reconciliação manual. Não contém UPDATE/DELETE.
-- Compartilhe/baixe este resultado somente em local privado.
select
    id,
    ano,
    upper(mes) as competencia,
    descricao,
    tipo,
    categoria,
    forma_pagamento,
    valor,
    data_transacao,
    criado_em,
    parcela_atual,
    total_parcelas,
    grupo_parcelamento,
    recorrencia_id
from public.transacoes
where status = 'Pago'
  and data_liquidacao is null
order by ano, upper(mes), id;
