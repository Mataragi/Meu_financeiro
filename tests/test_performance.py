import pytest

from services.performance import medir_execucao


def test_medir_execucao_preserva_retorno_e_registra_duracao(capsys):
    @medir_execucao("teste.operacao")
    def operacao(valor):
        return valor * 2

    assert operacao(21) == 42
    saida = capsys.readouterr().out

    assert "[PERF] etapa=teste.operacao" in saida
    assert "duracao_ms=" in saida
    assert "resultado=ok" in saida
    assert "21" not in saida


def test_medir_execucao_registra_erro_e_preserva_excecao(capsys):
    @medir_execucao("teste.falha")
    def operacao():
        raise ValueError("falha esperada")

    with pytest.raises(ValueError, match="falha esperada"):
        operacao()

    saida = capsys.readouterr().out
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
