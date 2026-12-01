-- Restringe a execução da função auxiliar de RLS,
-- caso ela exista nesta instalação.
DO $$
BEGIN
    IF to_regprocedure('public.rls_auto_enable()') IS NOT NULL THEN
        EXECUTE '
            REVOKE ALL ON FUNCTION public.rls_auto_enable()
            FROM PUBLIC, anon, authenticated, service_role
        ';
    END IF;
END;
$$;
