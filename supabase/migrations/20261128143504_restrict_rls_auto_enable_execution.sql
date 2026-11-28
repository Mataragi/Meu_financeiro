-- A função é executada pelo event trigger PostgreSQL, não pela Data API.
-- Mantém a execução com o proprietário e remove o acesso direto aos papéis da API.
revoke all on function public.rls_auto_enable()
    from public, anon, authenticated, service_role;
