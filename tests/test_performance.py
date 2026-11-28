import logging

import pytest

from services.performance import medir_execucao


def test_medir_execucao_preserva_retorno_e_registra_duracao(caplog):
    @medir_execucao("teste.operacao")
    def operacao(valor):
        return valor * 2

    with caplog.at_level(logging.INFO, logger="financeiro_pro.performance"):
        assert operacao(21) == 42

    assert "[PERF] etapa=teste.operacao" in caplog.text
    assert "duracao_ms=" in caplog.text
    assert "resultado=ok" in caplog.text
    assert "21" not in caplog.text


def test_medir_execucao_registra_erro_e_preserva_excecao(caplog):
    @medir_execucao("teste.falha")
    def operacao():
        raise ValueError("falha esperada")

    with caplog.at_level(logging.INFO, logger="financeiro_pro.performance"):
        with pytest.raises(ValueError, match="falha esperada"):
            operacao()

    assert "etapa=teste.falha" in caplog.text
    assert "resultado=erro" in caplog.text


def test_medir_execucao_preserva_clear_do_cache():
    chamadas = []

    def funcao_cacheada():
        return "ok"

    funcao_cacheada.clear = lambda: chamadas.append("clear")
    instrumentada = medir_execucao("teste.cache")(funcao_cacheada)

    instrumentada.clear()

    assert chamadas == ["clear"]


def test_logger_de_performance_habilita_nivel_info():
    from services.performance import LOGGER

    assert LOGGER.level == logging.INFO
