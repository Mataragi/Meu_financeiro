-- Exclui uma regra de recorrência sem apagar os lançamentos já gerados.
-- As ocorrências históricas tornam-se transações independentes.

create or replace function public.excluir_recorrencia(
    p_recorrencia_id bigint
)
returns bigint
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_ocorrencias_preservadas bigint;
begin
    if p_recorrencia_id is null or p_recorrencia_id <= 0 then
        raise exception 'ID da recorrência inválido.'
            using errcode = '22023';
    end if;

    perform 1
    from public.recorrencias
    where id = p_recorrencia_id
    for update;

    if not found then
        raise exception 'Recorrência não encontrada.'
            using errcode = 'P0002';
    end if;

    update public.transacoes
    set recorrencia_id = null,
        competencia_ocorrencia = null
    where recorrencia_id = p_recorrencia_id;

    get diagnostics v_ocorrencias_preservadas = row_count;

    delete from public.recorrencias
    where id = p_recorrencia_id;

    if not found then
        raise exception 'Não foi possível excluir a recorrência.'
            using errcode = 'P0002';
    end if;

    return v_ocorrencias_preservadas;
end;
$function$;

revoke all on function public.excluir_recorrencia(bigint)
    from public, anon, authenticated;
grant execute on function public.excluir_recorrencia(bigint)
    to service_role;
