import logging
from io import StringIO

import pytest

from services.logging_config import obter_logger
from services.performance import medir_execucao


@pytest.fixture
def logs_performance():
    stream = StringIO()
    logger = obter_logger("services.performance")
    handler = logging.StreamHandler(stream)
    nivel_anterior = logger.level
    propagacao_anterior = logger.propagate
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    try:
        yield stream
    finally:
        logger.removeHandler(handler)
        handler.close()
        logger.setLevel(nivel_anterior)
        logger.propagate = propagacao_anterior


def test_medir_execucao_preserva_retorno_e_registra_duracao(logs_performance):
    @medir_execucao("teste.operacao")
    def operacao(valor):
        return valor * 2

    assert operacao(21) == 42
    saida = logs_performance.getvalue()

    assert "[PERF] etapa=teste.operacao" in saida
    assert "duracao_ms=" in saida
    assert "resultado=ok" in saida
    assert "21" not in saida


def test_medir_execucao_registra_erro_e_preserva_excecao(logs_performance):
    @medir_execucao("teste.falha")
    def operacao():
        raise ValueError("falha esperada")

    with pytest.raises(ValueError, match="falha esperada"):
        operacao()

    saida = logs_performance.getvalue()
    assert "etapa=teste.falha" in saida
    assert "resultado=erro" in saida


def test_medir_execucao_preserva_clear_do_cache():
    chamadas = []

    def funcao_cacheada():
        return "ok"

    funcao_cacheada.clear = lambda: chamadas.append("clear")
    instrumentada = medir_execucao("teste.cache")(funcao_cacheada)

    instrumentada.clear()

    assert chamadas == ["clear"]


def test_medir_interacao_registra_consultas_reais_e_duracao(logs_performance):
    from services.performance import medir_interacao, registrar_consulta_supabase

    @medir_interacao("teste_interacao")
    def interacao():
        registrar_consulta_supabase()
        registrar_consulta_supabase()
        return "ok"

    assert interacao() == "ok"
    saida = logs_performance.getvalue()

    assert "interacao=teste_interacao" in saida
    assert "consultas_supabase=2" in saida
    assert "calculos=0" in saida
    assert "duracao_ms=" in saida
    assert "resultado=ok" in saida


def test_medir_interacao_compartilha_contador_em_chamadas_aninhadas(logs_performance):
    from services.performance import medir_interacao, registrar_consulta_supabase

    @medir_interacao("externa")
    def externa():
        @medir_interacao("interna")
        def interna():
            registrar_consulta_supabase()

        interna()
        registrar_consulta_supabase()

    externa()
    saida = logs_performance.getvalue()

    assert saida.count("interacao=") == 1
    assert "interacao=externa" in saida
    assert "consultas_supabase=2" in saida
    assert "calculos=0" in saida


def test_medir_calculo_contabiliza_calculos_por_nome(logs_performance):
    from services.performance import medir_calculo, medir_interacao

    @medir_calculo("timeline")
    def preparar():
        return [1, 2, 3]

    @medir_interacao("calculos")
    def interacao():
        preparar()
        preparar()

    interacao()
    saida = logs_performance.getvalue()
    assert "calculos=2" in saida
    assert "detalhe_calculos={'timeline': 2}" in saida


def test_proxy_supabase_conta_execute_em_table_e_rpc(monkeypatch, logs_performance):
    from services import supabase_client
    from services.performance import medir_interacao

    class Query:
        def select(self, *_args, **_kwargs):
            return self

        def eq(self, *_args, **_kwargs):
            return self

        def execute(self):
            return {"data": []}

    class Client:
        def table(self, *_args, **_kwargs):
            return Query()

        def rpc(self, *_args, **_kwargs):
            return Query()

    monkeypatch.setattr(supabase_client, "init_supabase", lambda: Client())

    @medir_interacao("proxy_supabase")
    def interacao():
        supabase_client.supabase.table("transacoes").select("id").eq("id", 1).execute()
        supabase_client.supabase.rpc("funcao_teste", {}).execute()

    interacao()
    saida = logs_performance.getvalue()

    assert "interacao=proxy_supabase" in saida
    assert "consultas_supabase=2" in saida
