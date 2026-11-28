-- Fecha os privilégios diretos da Data API.
-- O Financeiro Pro não usa Supabase Auth nem possui ownership por usuário.
-- Toda leitura/escrita ocorre no backend Streamlit com service_role.
-- RLS permanece habilitado e sem policies para os papéis públicos.

begin;

alter table public.transacoes enable row level security;
alter table public.usuarios enable row level security;
alter table public.dividas_informais enable row level security;
alter table public.recorrencias enable row level security;
alter table public.configuracao_disponibilidade enable row level security;

revoke all on table
    public.transacoes,
    public.usuarios,
    public.dividas_informais,
    public.recorrencias,
    public.configuracao_disponibilidade
from public, anon, authenticated;

grant select, insert, update, delete on table
    public.transacoes,
    public.usuarios,
    public.dividas_informais
to service_role;

revoke all on table
    public.recorrencias,
    public.configuracao_disponibilidade
from service_role;

grant select, insert, update on table
    public.recorrencias,
    public.configuracao_disponibilidade
to service_role;

revoke all on all sequences in schema public from public, anon, authenticated;
grant usage, select on all sequences in schema public to service_role;

revoke all on function public.liquidar_transacoes(bigint[], date, jsonb)
    from public, anon, authenticated;
grant execute on function public.liquidar_transacoes(bigint[], date, jsonb)
    to service_role;

commit;
