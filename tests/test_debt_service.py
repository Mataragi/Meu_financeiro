import pandas as pd
import pytest

from services import debt_service


@pytest.fixture
def repository(monkeypatch):
    dados = {
        "inseridos": [],
        "atualizacoes": [],
        "exclusoes": [],
        "cache": [],
    }
    monkeypatch.setattr(
        debt_service.database,
        "inserir_divida_informal",
        lambda itens: dados["inseridos"].append(itens),
    )
    monkeypatch.setattr(
        debt_service.database,
        "atualizar_divida_informal",
        lambda identificador, payload: dados["atualizacoes"].append(
            (identificador, payload)
        ),
    )
    monkeypatch.setattr(
        debt_service.database,
        "excluir_divida_informal",
        lambda identificador: dados["exclusoes"].append(identificador),
    )
    monkeypatch.setattr(
        debt_service,
        "invalidar_cache",
        lambda funcao: dados["cache"].append(funcao),
    )
    return dados


def _divida(**alteracoes):
    dados = {
        "pessoa": "Ana",
        "descricao": "Empréstimo",
        "valor": 150.00,
        "tipo": "Eu devo",
        "status": "Pendente",
        "observacao": "",
    }
    dados.update(alteracoes)
    return dados


def test_insercao_normaliza_status_e_arredonda_centavos(repository):
    debt_service.inserir_divida_informal([_divida(valor="10.555", status="pago")])

    assert repository["inseridos"] == [[{
        "pessoa": "Ana",
        "descricao": "Empréstimo",
        "valor": 10.56,
        "tipo": "Eu devo",
        "status": "Pago",
        "observacao": "",
    }]]
    assert repository["cache"] == [debt_service.carregar_dividas_informais]


@pytest.mark.parametrize("valor", [0, -1, True, None, float("nan"), float("inf")])
def test_insercao_rejeita_valor_invalido_sem_escrever(repository, valor):
    with pytest.raises(ValueError, match="valor da dívida|Valor da dívida"):
        debt_service.inserir_divida_informal([_divida(valor=valor)])

    assert repository["inseridos"] == []


@pytest.mark.parametrize("alteracao", [
    {"pessoa": ""},
    {"descricao": "   "},
    {"tipo": "Emprestaram"},
    {"status": "Em análise"},
])
def test_insercao_rejeita_dados_obrigatorios_invalidos(repository, alteracao):
    with pytest.raises(ValueError):
        debt_service.inserir_divida_informal([_divida(**alteracao)])

    assert repository["inseridos"] == []


def test_insercao_valida_todo_lote_antes_de_gravar(repository):
    with pytest.raises(ValueError, match="maior que zero"):
        debt_service.inserir_divida_informal([
            _divida(pessoa="Ana"),
            _divida(pessoa="Bruno", valor=-50),
        ])

    assert repository["inseridos"] == []


def test_edicao_parcial_normaliza_status_e_impede_campos_de_sistema(repository):
    debt_service.atualizar_divida_informal(12, {"status": "pago"})

    assert repository["atualizacoes"] == [(12, {"status": "Pago"})]

    with pytest.raises(ValueError, match="Campos não permitidos"):
        debt_service.atualizar_divida_informal(12, {"id": 99})

    assert len(repository["atualizacoes"]) == 1


def test_edicao_rejeita_valor_invalido_sem_escrever(repository):
    with pytest.raises(ValueError, match="maior que zero"):
        debt_service.atualizar_divida_informal(12, {"valor": 0})

    assert repository["atualizacoes"] == []


def test_edicao_exige_ao_menos_um_campo(repository):
    with pytest.raises(ValueError, match="ao menos um campo"):
        debt_service.atualizar_divida_informal(12, {})

    assert repository["atualizacoes"] == []


def test_exclusao_requer_identificador(repository):
    with pytest.raises(ValueError, match="Identificador"):
        debt_service.excluir_divida_informal(None)

    debt_service.excluir_divida_informal(12)
    assert repository["exclusoes"] == [12]


def test_dataframe_normaliza_status(repository):
    df = pd.DataFrame([{"status": "pago"}, {"status": "pendente"}])

    resultado = debt_service._normalizar_status_dataframe(df)

    assert resultado["status"].tolist() == ["Pago", "Pendente"]
