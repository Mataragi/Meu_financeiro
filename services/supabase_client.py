import os
from urllib.parse import urlsplit

import streamlit as st

from services.performance import registrar_consulta_supabase
from supabase import create_client


def _configuracao_supabase():
    ambiente = os.getenv("FINANCEIRO_PRO_ENV", "production").strip().lower()

    if ambiente == "local":
        # O ambiente local nunca consulta st.secrets nem usa credenciais remotas.
        url = os.getenv("FINANCEIRO_PRO_LOCAL_SUPABASE_URL", "").strip()
        chave = os.getenv("FINANCEIRO_PRO_LOCAL_SUPABASE_KEY", "").strip()
        if not url or not chave:
            raise RuntimeError(
                "Ambiente local selecionado. Configure "
                "FINANCEIRO_PRO_LOCAL_SUPABASE_URL e "
                "FINANCEIRO_PRO_LOCAL_SUPABASE_KEY."
            )

        try:
            parsed_url = urlsplit(url)
            host = (parsed_url.hostname or "").casefold()
            porta = parsed_url.port
        except ValueError as exc:
            raise RuntimeError(
                "URL do Supabase local inválida. Use "
                "http://127.0.0.1:54321."
            ) from exc

        if (
            parsed_url.scheme != "http"
            or host not in {"127.0.0.1", "localhost", "::1"}
            or porta != 54321
            or parsed_url.username
            or parsed_url.password
            or parsed_url.path not in {"", "/"}
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise RuntimeError(
                "O ambiente local aceita somente a API Supabase em loopback "
                "na porta 54321 (http://127.0.0.1:54321)."
            )

        return url.rstrip("/"), chave

    if ambiente == "demo":
        # Nunca reutiliza credenciais de produção como fallback.
        configuracao = st.secrets.get("demo", {})
        url = configuracao.get("SUPABASE_URL")
        chave = configuracao.get("SUPABASE_SERVICE_ROLE_KEY")
        if not url or not chave:
            raise RuntimeError(
                "Ambiente demo selecionado, mas faltam [demo].SUPABASE_URL "
                "e [demo].SUPABASE_SERVICE_ROLE_KEY nos secrets do Streamlit. "
                "Configure um projeto Supabase exclusivo para demonstração."
            )

        url_producao = st.secrets.get("SUPABASE_URL")
        host_demo = urlsplit(str(url).strip()).hostname
        host_producao = (
            urlsplit(str(url_producao).strip()).hostname
            if url_producao
            else None
        )
        if (
            host_demo
            and host_producao
            and host_demo.casefold() == host_producao.casefold()
        ):
            raise RuntimeError(
                "O ambiente demo aponta para o mesmo projeto Supabase "
                "configurado em produção. Use um projeto independente."
            )

        return url, chave

    if ambiente != "production":
        raise RuntimeError(
            "FINANCEIRO_PRO_ENV inválido. Use 'production', 'demo' ou 'local'."
        )

    try:
        return (
            st.secrets["SUPABASE_URL"],
            st.secrets["SUPABASE_SERVICE_ROLE_KEY"],
        )
    except KeyError as exc:
        raise RuntimeError(
            "Configure SUPABASE_SERVICE_ROLE_KEY somente nos secrets do "
            "servidor Streamlit. Chaves anon não são autorizadas para este app."
        ) from exc


@st.cache_resource
def init_supabase():
    url, chave = _configuracao_supabase()
    return create_client(url, chave)


class _QuerySupabaseInstrumentada:
    """Proxy transparente que conta chamadas reais ao execute do Supabase."""

    def __init__(self, consulta):
        self._consulta = consulta

    def __getattr__(self, atributo):
        valor = getattr(self._consulta, atributo)
        if not callable(valor):
            return valor

        def executar_metodo(*args, **kwargs):
            if atributo == "execute":
                registrar_consulta_supabase()
                return valor(*args, **kwargs)
            resultado = valor(*args, **kwargs)
            if callable(getattr(resultado, "execute", None)):
                return _QuerySupabaseInstrumentada(resultado)
            return resultado

        return executar_metodo


class _ClienteSupabaseTardio:
    """Inicializa o cliente somente no primeiro acesso ao banco.

    Mantém o fail-closed de credenciais e permite importar serviços puros nos
    testes. Os builders de table/rpc são envolvidos para contar execuções reais.
    """

    def __getattr__(self, atributo):
        valor = getattr(init_supabase(), atributo)
        if atributo not in {"table", "rpc"} or not callable(valor):
            return valor

        def criar_consulta(*args, **kwargs):
            return _QuerySupabaseInstrumentada(valor(*args, **kwargs))

        return criar_consulta


supabase = _ClienteSupabaseTardio()
