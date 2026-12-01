import importlib
import sys
import types
from datetime import date, datetime

import pandas as pd
import pytest
import numpy as np

from utils.status import STATUS_PAGO, STATUS_PENDENTE, normalizar_status


@pytest.fixture
def transaction_service(monkeypatch):
    repository = types.SimpleNamespace(
        inseridos=[],
        restauracoes=[],
        atualizacoes=[],
        baixas=[],
        status_multiplos=[],
        liquidacoes=[],
        credito_permitido=[],
        cache_invalidations=[],
        exclusoes=[],
        transacoes=[
            {
                "id": 42,
                "valor": 100.0,
                "tipo": "Despesa",
                "status": STATUS_PENDENTE,
                "mes": "SETEMBRO",
                "ano": 2026,
                "forma_pagamento": "PIX",
                "data_liquidacao": None,
                "recorrencia_id": None,
                "competencia_ocorrencia": None,
            }
        ],
    )
    repository.inserir_dados = lambda dados: repository.inseridos.append(dados)
    repository.inserir_transacao_recorrencia = lambda dados: (
        repository.inseridos.append([dados])
        or types.SimpleNamespace(data=[dados])
    )
    repository.atualizar_registro = lambda registro_id, dados: repository.atualizacoes.append(
        (registro_id, dados)
    )
    repository.atualizar_status_registro = lambda registro_id, status: repository.baixas.append(
        (registro_id, status)
    )
    repository.atualizar_status_multiplos = lambda ids, status: repository.status_multiplos.append(
        (ids, status)
    )
    def liquidar_transacoes(
        ids, data_liquidacao, dados_adicionais=None, *, permitir_credito=False
    ):
        atualizados = []
        for registro in repository.transacoes:
            if (
                registro["id"] in ids
                and registro.get("status") == STATUS_PENDENTE
                and registro.get("data_liquidacao") is None
            ):
                registro.update({
                    "status": STATUS_PAGO,
                    "data_liquidacao": data_liquidacao,
                    **(dados_adicionais or {}),
                })
                atualizados.append(dict(registro))
        repository.liquidacoes.append((list(ids), data_liquidacao, dados_adicionais))
        repository.credito_permitido.append(permitir_credito)
        return atualizados
    repository.liquidar_transacoes = liquidar_transacoes
    repository.excluir_registro = lambda registro_id: repository.exclusoes.append(
        ("individual", registro_id)
    )
    repository.excluir_multiplos = lambda ids: repository.exclusoes.append(
        ("multiplos", ids)
    )
    repository.excluir_multiplos_do_mes = lambda ids, mes: repository.exclusoes.append(
        ("mes", ids, mes)
    )
    repository.excluir_grupo_parcelamento = lambda grupo_id: repository.exclusoes.append(
        ("grupo", grupo_id)
    )
    repository.excluir_mes = lambda mes, ano: repository.exclusoes.append(
        ("competencia", mes, ano)
    )
    repository.carregar_transacoes_por_ids = lambda ids: [
        dict(registro)
        for registro in repository.transacoes
        if registro["id"] in ids
    ]
    repository.carregar_transacoes_por_grupo_parcelamento = lambda grupo_id: []
    repository.carregar_dados = lambda mes, ano=None: pd.DataFrame(repository.transacoes)
    repository.carregar_historico_completo = lambda: pd.DataFrame()
    repository.restaurar_backup_transacoes = lambda dados: (
        repository.restauracoes.append(dados) or len(dados)
    )

    cache = types.ModuleType("services.cache")
    cache.cache_data = lambda **_kwargs: lambda func: func
    cache.invalidar_cache = lambda *_args: repository.cache_invalidations.append(_args)

    import services

    monkeypatch.setitem(sys.modules, "services.database", repository)
    monkeypatch.setitem(sys.modules, "services.cache", cache)
    monkeypatch.setattr(services, "database", repository, raising=False)
    sys.modules.pop("services.transaction_service", None)

    service = importlib.import_module("services.transaction_service")
    yield service, repository

    sys.modules.pop("services.transaction_service", None)


def test_parcelamento_cria_registros_com_competencia_e_grupo(transaction_service):
    service, repository = transaction_service

    service.inserir_parcelado(
        ano=2026,
        mes="NOVEMBRO",
        descricao="Notebook",
        valor_total=300.0,
        tipo="Saída",
        status=STATUS_PENDENTE,
        categoria="Tecnologia",
        total_parcelas=3,
        vencimento=10,
        forma_pagamento="Crédito",
        data_transacao=date(2026, 11, 1),
    )

    parcelas = repository.inseridos[0]

    assert len(parcelas) == 3
    assert [parcela["parcela_atual"] for parcela in parcelas] == [1, 2, 3]
    assert {parcela["total_parcelas"] for parcela in parcelas} == {3}
    assert [parcela["valor"] for parcela in parcelas] == [100.0, 100.0, 100.0]
    assert [parcela["mes"] for parcela in parcelas] == ["NOVEMBRO", "DEZEMBRO", "JANEIRO"]
    assert [parcela["ano"] for parcela in parcelas] == [2026, 2026, 2027]
    assert {parcela["status"] for parcela in parcelas} == {STATUS_PENDENTE}
    assert {parcela["forma_pagamento"] for parcela in parcelas} == {"Crédito"}
    assert {parcela["data_transacao"] for parcela in parcelas} == {"2026-11-01"}
    assert len({parcela["grupo_parcelamento"] for parcela in parcelas}) == 1
    assert parcelas[0]["grupo_parcelamento"] is not None


def test_competencia_avanca_para_janeiro_do_ano_seguinte(transaction_service):
    service, _ = transaction_service

    assert service.calcular_mes_ano_parcela("NOVEMBRO", 2026, 2) == ("JANEIRO", 2027)


def test_competencia_rejeita_mes_invalido(transaction_service):
    service, _ = transaction_service

    with pytest.raises(ValueError, match="Mês inválido"):
        service.calcular_mes_ano_parcela("MES_INVALIDO", 2026, 1)


@pytest.mark.parametrize("valor", [-1, float("nan"), float("inf"), True])
def test_novo_lancamento_rejeita_valor_negativo_ou_nao_finito(
    transaction_service, valor
):
    service, repository = transaction_service

    with pytest.raises(ValueError, match="Valor da transação"):
        service.inserir_dados([{
            "ano": 2026, "mes": "SETEMBRO", "descricao": "Valor inválido",
            "valor": valor, "tipo": "Despesa", "status": STATUS_PENDENTE,
        }])

    assert repository.inseridos == []


def test_edicao_rejeita_valor_negativo_sem_persistir(transaction_service):
    service, repository = transaction_service

    with pytest.raises(ValueError, match="não negativo"):
        service.atualizar_registro(42, {"valor": -10})

    assert repository.atualizacoes == []


def test_novo_lancamento_credito_sempre_pendente_e_recalcula_competencia(
    transaction_service,
):
    service, repository = transaction_service

    service.inserir_dados([{
        "ano": 2026,
        "mes": "SETEMBRO",
        "descricao": "Compra no cartão",
        "valor": 125.50,
        "tipo": "Despesa",
        "status": STATUS_PAGO,
        "categoria": "Mercado",
        "forma_pagamento": "Crédito",
        "data_transacao": "2026-09-05",
    }])

    registro = repository.inseridos[0][0]
    assert registro["status"] == STATUS_PENDENTE
    assert registro["mes"] == "OUTUBRO"
    assert registro["ano"] == 2026
    assert "data_liquidacao" not in registro


def test_novo_lancamento_nao_aceita_receita_no_credito(transaction_service):
    service, repository = transaction_service

    with pytest.raises(ValueError, match="Crédito.*Despesas"):
        service.inserir_dados([{
            "ano": 2026, "mes": "SETEMBRO", "descricao": "Receita no cartão",
            "valor": 125.50, "tipo": "Receita", "status": STATUS_PENDENTE,
            "categoria": "Outros", "forma_pagamento": "Crédito",
            "data_transacao": "2026-09-05",
        }])

    assert repository.inseridos == []


def test_novo_lancamento_credito_rejeita_data_de_liquidacao(
    transaction_service,
):
    service, repository = transaction_service

    with pytest.raises(ValueError, match="Crédito.*pendentes|Crédito.*baixa da fatura"):
        service.inserir_dados([{
            "ano": 2026, "mes": "SETEMBRO", "descricao": "Compra no cartão",
            "valor": 125.50, "tipo": "Despesa", "status": STATUS_PAGO,
            "forma_pagamento": "Crédito", "data_transacao": "2026-09-05",
            "data_liquidacao": "2026-10-15",
        }])

    assert repository.inseridos == []


def test_ocorrencia_recorrente_credito_aplica_invariante_central(
    transaction_service,
):
    service, repository = transaction_service

    service.inserir_ocorrencia_recorrencia({
        "recorrencia_id": 12,
        "competencia_ocorrencia": "2026-09-05",
        "ano": 2026,
        "mes": "SETEMBRO",
        "descricao": "Assinatura no cartão",
        "valor": 45.90,
        "tipo": "Despesa",
        "status": STATUS_PAGO,
        "categoria": "Assinaturas",
        "forma_pagamento": "Crédito",
        "data_transacao": "2026-09-05",
    })

    registro = repository.inseridos[0][0]
    assert registro["status"] == STATUS_PENDENTE
    assert registro["mes"] == "OUTUBRO"
    assert registro["ano"] == 2026
    assert registro["recorrencia_id"] == 12


def test_ocorrencia_recorrente_existente_nao_invalida_cache_de_transacoes(
    transaction_service,
):
    service, repository = transaction_service
    repository.inserir_transacao_recorrencia = lambda _dados: types.SimpleNamespace(
        data=[]
    )

    service.inserir_ocorrencia_recorrencia({
        "recorrencia_id": 12,
        "competencia_ocorrencia": "2026-09-01",
        "ano": 2026,
        "mes": "SETEMBRO",
        "descricao": "Internet",
        "valor": 100.0,
        "tipo": "Despesa",
        "status": STATUS_PENDENTE,
        "categoria": "Utilidades",
        "forma_pagamento": "PIX",
        "data_transacao": "2026-09-10",
    })

    assert repository.cache_invalidations == []


def test_normalizacao_rejeita_pendente_com_data_de_liquidacao(transaction_service):
    service, _ = transaction_service

    with pytest.raises(ValueError, match="pendente não pode possuir"):
        service.normalizar_dados_transacao(
            {"status": STATUS_PENDENTE, "data_liquidacao": "2026-10-10"}
        )


def test_duplicar_registro_cria_copia_pendente(transaction_service):
    service, repository = transaction_service

    registro = {
        "id": 10,
        "ano": 2026,
        "mes": "SETEMBRO",
        "descricao": "Mercado",
        "valor": 150.5,
        "tipo": "Despesa",
        "status": STATUS_PAGO,
        "categoria": "Mercado",
        "vencimento": 10,
        "forma_pagamento": "Débito",
        "data_transacao": "2026-09-10",
        "parcela_atual": 2,
        "total_parcelas": 3,
        "grupo_parcelamento": "grupo-original",
    }

    novo = service.duplicar_registro(registro, "OUTUBRO", 2026)

    assert novo == {
        "ano": 2026,
        "mes": "OUTUBRO",
        "descricao": "Mercado",
        "valor": 150.5,
        "tipo": "Despesa",
        "status": STATUS_PENDENTE,
        "categoria": "Mercado",
        "vencimento": 10,
        "forma_pagamento": "Débito",
        "data_transacao": "2026-09-10",
    }
    assert repository.inseridos == [[novo]]


def test_duplicar_compra_credito_nao_copia_data_da_compra_original(
    transaction_service,
):
    service, repository = transaction_service
    registro = {
        "ano": 2026, "mes": "OUTUBRO", "descricao": "Compra no cartão",
        "valor": 150.0, "tipo": "Despesa", "status": STATUS_PAGO,
        "categoria": "Mercado", "forma_pagamento": "Crédito",
        "data_transacao": "2026-10-05",
    }

    novo = service.duplicar_registro(registro, "DEZEMBRO", 2026)

    assert novo["mes"] == "DEZEMBRO"
    assert novo["ano"] == 2026
    assert novo["status"] == STATUS_PENDENTE
    assert "data_transacao" not in novo
    assert "data_transacao" not in repository.inseridos[0][0]


def test_duplicar_registro_preserva_vencimento_ausente(transaction_service):
    service, repository = transaction_service

    registro = {
        "ano": 2026,
        "mes": "SETEMBRO",
        "descricao": "Compra PIX",
        "valor": 80.0,
        "tipo": "Despesa",
        "status": STATUS_PAGO,
        "categoria": "Mercado",
        "vencimento": None,
    }

    novo = service.duplicar_registro(registro, "OUTUBRO", 2026)

    assert novo["vencimento"] is None
    assert repository.inseridos == [[novo]]


@pytest.mark.parametrize("vencimento", [1, 5, 31, 5.0, np.float64(5.0), "5", "5.0"])
def test_duplicar_registro_normaliza_vencimento_inteiro(
    transaction_service, vencimento
):
    service, repository = transaction_service
    registro = {
        "descricao": "Registro com vencimento",
        "valor": 100.0,
        "tipo": "Despesa",
        "status": STATUS_PAGO,
        "categoria": "Outros",
        "vencimento": vencimento,
    }

    novo = service.duplicar_registro(registro, "OUTUBRO", 2026)

    esperado = int(float(vencimento))
    assert novo["vencimento"] == esperado
    assert isinstance(novo["vencimento"], int)
    assert repository.inseridos == [[novo]]
    assert registro["vencimento"] == vencimento


@pytest.mark.parametrize("vencimento", [0, 32, "dia", 5.5, np.float64(5.5)])
def test_duplicar_registro_rejeita_vencimento_invalido(
    transaction_service, vencimento
):
    service, repository = transaction_service
    registro = {
        "descricao": "Registro com vencimento inválido",
        "valor": 100.0,
        "tipo": "Despesa",
        "status": STATUS_PAGO,
        "categoria": "Outros",
        "vencimento": vencimento,
    }

    with pytest.raises(ValueError, match="Vencimento inválido"):
        service.duplicar_registro(registro, "OUTUBRO", 2026)

    assert repository.inseridos == []
    assert registro["vencimento"] == vencimento


def test_duplicar_registro_sem_vencimento_nao_inventa_valor(transaction_service):
    service, repository = transaction_service

    novo = service.duplicar_registro(
        {
            "descricao": "Registro sem vencimento",
            "valor": 100.0,
            "tipo": "Despesa",
            "status": STATUS_PAGO,
            "categoria": "Outros",
        },
        "OUTUBRO",
        2026,
    )

    assert novo["vencimento"] is None
    assert repository.inseridos == [[novo]]


def test_duplicar_registro_omite_forma_pagamento_historica_invalida(transaction_service):
    service, repository = transaction_service

    registro = {
        "id": 1729,
        "descricao": "Salário",
        "valor": 1959.58,
        "tipo": "Entrada",
        "status": STATUS_PAGO,
        "categoria": "Outros",
        "vencimento": None,
        "forma_pagamento": "Transferência",
        "data_transacao": "2026-09-30",
    }

    novo = service.duplicar_registro(registro, "OUTUBRO", 2026)

    assert "forma_pagamento" not in novo
    assert novo["status"] == STATUS_PENDENTE
    assert novo["categoria"] == registro["categoria"]
    assert novo["vencimento"] == registro["vencimento"]
    assert novo["data_transacao"] == registro["data_transacao"]
    assert repository.inseridos == [[{**novo, "tipo": "Receita"}]]
    assert registro["forma_pagamento"] == "Transferência"


@pytest.mark.parametrize(
    ("data_transacao", "data_esperada"),
    [
        ("2026-09-30", "2026-09-30"),
        (date(2026, 9, 30), "2026-09-30"),
        (datetime(2026, 9, 30, 15, 45), "2026-09-30"),
        (pd.Timestamp("2026-09-30"), "2026-09-30"),
    ],
)
def test_duplicar_registro_normaliza_data_transacao(
    transaction_service, data_transacao, data_esperada
):
    service, repository = transaction_service
    registro = {
        "descricao": "Receita com data",
        "valor": 100.0,
        "tipo": "Entrada",
        "status": STATUS_PAGO,
        "categoria": "Outros",
        "vencimento": None,
        "forma_pagamento": "PIX",
        "data_transacao": data_transacao,
    }

    novo = service.duplicar_registro(registro, "OUTUBRO", 2026)

    assert novo["data_transacao"] == data_esperada
    assert repository.inseridos == [[{**novo, "tipo": "Receita"}]]
    assert registro["data_transacao"] == data_transacao


@pytest.mark.parametrize("data_transacao", [None, "", float("nan"), pd.NaT])
def test_duplicar_registro_sem_data_nao_inventa_data(
    transaction_service, data_transacao
):
    service, repository = transaction_service
    registro = {
        "descricao": "Registro histórico",
        "valor": 100.0,
        "tipo": "Despesa",
        "status": STATUS_PAGO,
        "categoria": "Outros",
        "data_transacao": data_transacao,
    }

    novo = service.duplicar_registro(registro, "OUTUBRO", 2026)

    assert "data_transacao" not in novo
    assert repository.inseridos == [[novo]]
    if data_transacao != data_transacao:
        assert registro["data_transacao"] is data_transacao
    else:
        assert registro["data_transacao"] == data_transacao


@pytest.mark.parametrize(
    "data_transacao", ["30/09/2026", "data inválida", 12345]
)
def test_duplicar_registro_rejeita_data_transacao_invalida(
    transaction_service, data_transacao
):
    service, repository = transaction_service
    registro = {
        "descricao": "Registro inválido",
        "valor": 100.0,
        "tipo": "Despesa",
        "status": STATUS_PAGO,
        "categoria": "Outros",
        "data_transacao": data_transacao,
    }

    with pytest.raises(ValueError, match="Data da transação inválida"):
        service.duplicar_registro(registro, "OUTUBRO", 2026)

    assert repository.inseridos == []
    assert registro["data_transacao"] == data_transacao


def test_duplicar_registro_rejeita_mes_invalido(transaction_service):
    service, repository = transaction_service

    with pytest.raises(ValueError, match="Mês inválido"):
        service.duplicar_registro({"descricao": "Teste"}, "INVALIDO", 2026)

    assert repository.inseridos == []


def test_normaliza_data_transacao(transaction_service):
    service, _ = transaction_service

    assert service.normalizar_data_transacao("2026-09-07") == "2026-09-07"
    assert service.normalizar_data_transacao(date(2026, 9, 7)) == "2026-09-07"


def test_parcelamento_credito_inicia_na_competencia_calculada(transaction_service):
    service, repository = transaction_service

    service.inserir_parcelado(
        ano=2026,
        mes="SETEMBRO",
        descricao="Compra Crédito",
        valor_total=300.0,
        tipo="Despesa",
        status=STATUS_PAGO,
        categoria="Mercado",
        total_parcelas=3,
        forma_pagamento="Crédito",
        data_transacao="2026-09-09",
    )

    assert [registro["mes"] for registro in repository.inseridos[0]] == [
        "OUTUBRO", "NOVEMBRO", "DEZEMBRO"
    ]
    assert all(registro["ano"] == 2026 for registro in repository.inseridos[0])
    assert all(registro["status"] == STATUS_PENDENTE for registro in repository.inseridos[0])
    assert all(registro["data_transacao"] == "2026-09-09" for registro in repository.inseridos[0])


def test_parcelamento_credito_antes_do_fechamento_inicia_no_mes_atual(transaction_service):
    service, repository = transaction_service

    service.inserir_parcelado(
        ano=2026,
        mes="SETEMBRO",
        descricao="Compra Crédito antes do fechamento",
        valor_total=300.0,
        tipo="Despesa",
        status=STATUS_PAGO,
        categoria="Mercado",
        total_parcelas=3,
        forma_pagamento="Crédito",
        data_transacao="2026-09-04",
    )

    assert [registro["mes"] for registro in repository.inseridos[0]] == [
        "SETEMBRO", "OUTUBRO", "NOVEMBRO"
    ]
    assert all(registro["ano"] == 2026 for registro in repository.inseridos[0])


def test_parcelamento_credito_preserva_competencia_sem_data_da_compra(transaction_service):
    service, repository = transaction_service

    service.inserir_parcelado(
        ano=2026,
        mes="SETEMBRO",
        descricao="Compra histórica",
        valor_total=80.0,
        tipo="Despesa",
        status=STATUS_PAGO,
        categoria="Mercado",
        total_parcelas=1,
        forma_pagamento="Crédito",
        data_transacao=None,
    )

    registro = repository.inseridos[0][0]
    assert (registro["mes"], registro["ano"]) == ("SETEMBRO", 2026)
    assert registro["data_transacao"] is None
    assert registro["status"] == STATUS_PENDENTE


def test_parcelamento_nao_credito_preserva_mes_e_ano_informados(transaction_service):
    service, repository = transaction_service

    service.inserir_parcelado(
        ano=2026,
        mes="SETEMBRO",
        descricao="Compra PIX",
        valor_total=80.0,
        tipo="Despesa",
        status=STATUS_PAGO,
        categoria="Mercado",
        total_parcelas=1,
        forma_pagamento="PIX",
        data_transacao="2026-09-09",
        data_liquidacao="2026-09-09",
    )

    registro = repository.inseridos[0][0]
    assert (registro["mes"], registro["ano"]) == ("SETEMBRO", 2026)
    assert registro["data_liquidacao"] == "2026-09-09"
    assert registro["status"] == STATUS_PAGO


def test_rejeita_data_transacao_invalida(transaction_service):
    service, _ = transaction_service

    with pytest.raises(ValueError, match="Data da transação inválida"):
        service.normalizar_data_transacao("07/09/2026")


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("pago", STATUS_PAGO),
        ("PAGO", STATUS_PAGO),
        ("pendente", STATUS_PENDENTE),
    ],
)
def test_normaliza_status_legado(valor, esperado):
    assert normalizar_status(valor) == esperado


def test_persistencia_recebe_status_padronizado(transaction_service):
    service, repository = transaction_service

    service.inserir_dados([{
        "descricao": "Teste",
        "valor": 10.0,
        "tipo": "Despesa",
        "status": "pago",
        "data_liquidacao": "2026-09-10",
    }])

    assert repository.inseridos == [[{
        "descricao": "Teste",
        "valor": 10.0,
        "tipo": "Despesa",
        "status": STATUS_PAGO,
        "data_liquidacao": "2026-09-10",
    }]]


def test_baixa_persiste_status_pago(transaction_service):
    service, repository = transaction_service

    service.dar_baixa_registro(42, "2026-10-12")

    assert repository.liquidacoes == [([42], "2026-10-12", {})]
    assert repository.transacoes[0]["status"] == STATUS_PAGO
    assert repository.transacoes[0]["data_liquidacao"] == "2026-10-12"


def test_baixa_exige_data_efetiva_de_liquidacao(transaction_service):
    service, repository = transaction_service

    with pytest.raises(ValueError, match="exige data efetiva"):
        service.dar_baixa_registro(42)

    assert repository.liquidacoes == []


def test_baixa_rejeita_data_efetiva_invalida(transaction_service):
    service, repository = transaction_service

    with pytest.raises(ValueError, match="Data de liquidação inválida"):
        service.dar_baixa_registro(42, "12/10/2026")

    assert repository.liquidacoes == []


def test_baixa_em_lote_preserva_competencia_e_invalida_caches(transaction_service):
    service, repository = transaction_service
    repository.transacoes = [
        {
            "id": 7,
            "valor": 100.0,
            "status": STATUS_PENDENTE,
            "mes": "SETEMBRO",
            "ano": 2026,
            "forma_pagamento": "PIX",
            "data_liquidacao": None,
        },
        {
            "id": 8,
            "valor": 200.0,
            "status": STATUS_PENDENTE,
            "mes": "OUTUBRO",
            "ano": 2026,
            "forma_pagamento": "PIX",
            "data_liquidacao": None,
        },
    ]

    service.dar_baixa_multiplos([7, 8], "2026-11-10")

    assert [(item["mes"], item["ano"]) for item in repository.transacoes] == [
        ("SETEMBRO", 2026),
        ("OUTUBRO", 2026),
    ]
    assert {item["data_liquidacao"] for item in repository.transacoes} == {
        "2026-11-10"
    }
    assert len(repository.cache_invalidations) == 2


def test_baixa_multipla_rejeita_identificadores_duplicados(transaction_service):
    service, repository = transaction_service

    with pytest.raises(ValueError, match="identificadores duplicados"):
        service.dar_baixa_multiplos([42, 42], "2026-10-12")

    assert repository.liquidacoes == []
    assert repository.cache_invalidations == []


def test_liquidacao_rejeita_alteracao_de_valor_ou_campos_arbitrarios(
    transaction_service,
):
    service, repository = transaction_service

    with pytest.raises(ValueError, match="campos não permitidos"):
        service.liquidar_transacoes(
            [42],
            "2026-10-12",
            {"valor": 999.0},
        )

    with pytest.raises(ValueError, match="campos não permitidos"):
        service.liquidar_transacoes(
            [42],
            "2026-10-12",
            {"campo_inventado": "valor"},
        )

    assert repository.liquidacoes == []
    assert repository.cache_invalidations == []


def test_falha_na_persistencia_nao_invalida_caches(transaction_service):
    service, repository = transaction_service

    def falhar_persistencia(*_args, **_kwargs):
        raise RuntimeError("falha simulada no banco")

    repository.liquidar_transacoes = falhar_persistencia

    with pytest.raises(RuntimeError, match="falha simulada"):
        service.dar_baixa_registro(42, "2026-10-12")

    assert repository.cache_invalidations == []


def test_baixa_duplicada_e_rejeitada_sem_nova_escrita(transaction_service):
    service, repository = transaction_service

    service.dar_baixa_registro(42, "2026-10-12")
    with pytest.raises(ValueError, match="já foi liquidada"):
        service.dar_baixa_registro(42, "2026-10-12")

    assert len(repository.liquidacoes) == 1


def test_edicao_da_data_da_compra_recalcula_competencia_do_credito(
    transaction_service,
):
    service, repository = transaction_service
    repository.transacoes = [{
        "id": 42, "valor": 100.0, "tipo": "Despesa", "status": STATUS_PENDENTE,
        "mes": "OUTUBRO", "ano": 2026, "forma_pagamento": "Crédito",
        "data_transacao": "2026-10-04", "data_liquidacao": None,
        "recorrencia_id": None,
    }]

    service.atualizar_registro(42, {"data_transacao": "2026-10-05"})

    dados = repository.atualizacoes[0][1]
    assert dados["data_transacao"] == "2026-10-05"
    assert dados["mes"] == "NOVEMBRO"
    assert dados["ano"] == 2026


def test_edicao_de_credito_sem_data_de_compra_nao_recalcula_competencia(
    transaction_service,
):
    service, repository = transaction_service
    repository.transacoes = [{
        "id": 42, "valor": 100.0, "tipo": "Despesa", "status": STATUS_PENDENTE,
        "mes": "OUTUBRO", "ano": 2026, "forma_pagamento": "Crédito",
        "data_transacao": "2026-10-05", "data_liquidacao": None,
        "recorrencia_id": None,
    }]

    with pytest.raises(ValueError, match="data da compra"):
        service.atualizar_registro(42, {"data_transacao": None})

    assert repository.atualizacoes == []


def test_edicao_nao_converte_compra_credito_pendente_em_receita(
    transaction_service,
):
    service, repository = transaction_service
    repository.transacoes = [{
        "id": 42, "valor": 100.0, "status": STATUS_PENDENTE,
        "mes": "NOVEMBRO", "ano": 2026, "tipo": "Despesa",
        "forma_pagamento": "Crédito", "data_transacao": "2026-10-05",
        "data_liquidacao": None, "recorrencia_id": None,
    }]

    with pytest.raises(ValueError, match="Crédito.*Despesas"):
        service.atualizar_registro(42, {"tipo": "Receita"})

    assert repository.atualizacoes == []


def test_correcao_da_forma_em_registro_pago_preserva_competencia(transaction_service):
    service, repository = transaction_service
    repository.transacoes = [{
        "id": 42, "valor": 100.0, "tipo": "Despesa", "status": STATUS_PAGO,
        "mes": "NOVEMBRO", "ano": 2026, "forma_pagamento": "PIX",
        "data_transacao": "2026-10-05", "data_liquidacao": "2026-11-20",
        "recorrencia_id": None,
    }]

    service.atualizar_registro(42, {"forma_pagamento": "Crédito"})

    dados = repository.atualizacoes[0][1]
    assert dados["forma_pagamento"] == "Crédito"
    assert "mes" not in dados
    assert "ano" not in dados
    assert repository.transacoes[0]["data_liquidacao"] == "2026-11-20"


def test_edicao_generica_nao_altera_data_de_liquidacao_do_credito_pago(
    transaction_service,
):
    service, repository = transaction_service
    repository.transacoes = [{
        "id": 42, "valor": 100.0, "tipo": "Despesa", "status": STATUS_PAGO,
        "mes": "NOVEMBRO", "ano": 2026, "forma_pagamento": "Crédito",
        "data_transacao": "2026-10-05", "data_liquidacao": "2026-11-20",
        "recorrencia_id": None,
    }]

    with pytest.raises(ValueError, match="fluxo de pagamento da fatura"):
        service.atualizar_registro(42, {"data_liquidacao": "2026-11-21"})

    assert repository.atualizacoes == []


def test_edicao_nao_liquida_credito_fora_do_fluxo_de_fatura(transaction_service):
    service, repository = transaction_service
    repository.transacoes = [{
        "id": 42, "valor": 100.0, "tipo": "Despesa", "status": STATUS_PENDENTE,
        "mes": "NOVEMBRO", "ano": 2026, "forma_pagamento": "Crédito",
        "data_transacao": "2026-10-05", "data_liquidacao": None,
        "recorrencia_id": None,
    }]

    with pytest.raises(ValueError, match="pagamento da fatura"):
        service.atualizar_registro(42, {
            "status": STATUS_PAGO, "data_liquidacao": "2026-11-20"
        })

    assert repository.atualizacoes == []
    assert repository.liquidacoes == []


def test_edicao_de_status_para_pago_delega_para_liquidacao_centralizada(
    transaction_service,
):
    service, repository = transaction_service

    service.atualizar_registro(
        42,
        {
            "descricao": "Registro liquidado",
            "status": STATUS_PAGO,
            "data_liquidacao": "2026-10-12",
        },
    )

    assert repository.liquidacoes == [(
        [42],
        "2026-10-12",
        {"descricao": "Registro liquidado"},
    )]
    assert repository.atualizacoes == []


def test_pagamento_de_fatura_liquida_compras_sem_criar_outra_despesa(
    transaction_service,
):
    service, repository = transaction_service
    repository.transacoes = [
        {
            "id": 10,
            "valor": 90.0,
            "status": STATUS_PENDENTE,
            "mes": "NOVEMBRO",
            "ano": 2026,
            "tipo": "Despesa",
            "forma_pagamento": "Crédito",
            "data_liquidacao": None,
            "grupo_parcelamento": "fatura-2026-11",
            "parcela_atual": 1,
            "total_parcelas": 2,
        },
        {
            "id": 11,
            "valor": 60.0,
            "status": STATUS_PENDENTE,
            "mes": "NOVEMBRO",
            "ano": 2026,
            "tipo": "Despesa",
            "forma_pagamento": "Crédito",
            "data_liquidacao": None,
            "grupo_parcelamento": "fatura-2026-11",
            "parcela_atual": 2,
            "total_parcelas": 2,
        },
    ]

    service.liquidar_fatura_cartao([10, 11], "2026-11-15")

    assert repository.inseridos == []
    assert [(item["mes"], item["ano"]) for item in repository.transacoes] == [
        ("NOVEMBRO", 2026),
        ("NOVEMBRO", 2026),
    ]
    assert all(item["status"] == STATUS_PAGO for item in repository.transacoes)
    assert repository.credito_permitido == [True]
    assert {item["data_liquidacao"] for item in repository.transacoes} == {
        "2026-11-15"
    }
    assert [item["grupo_parcelamento"] for item in repository.transacoes] == [
        "fatura-2026-11",
        "fatura-2026-11",
    ]


def test_baixa_generica_rejeita_compra_de_credito(transaction_service):
    service, repository = transaction_service
    repository.transacoes = [{
        "id": 10, "valor": 90.0, "status": STATUS_PENDENTE,
        "mes": "NOVEMBRO", "ano": 2026, "tipo": "Despesa",
        "forma_pagamento": "Crédito", "data_liquidacao": None,
    }]

    with pytest.raises(ValueError, match="pagamento da fatura"):
        service.dar_baixa_multiplos([10], "2026-11-15")

    assert repository.liquidacoes == []


def test_pagamento_de_fatura_rejeita_item_que_nao_e_cartao(transaction_service):
    service, repository = transaction_service

    with pytest.raises(ValueError, match="Crédito"):
        service.liquidar_fatura_cartao([42], "2026-10-12")

    assert repository.liquidacoes == []


def test_pagamento_de_fatura_rejeita_competencias_diferentes(transaction_service):
    service, repository = transaction_service
    repository.transacoes = [
        {"id": 10, "valor": 90, "status": STATUS_PENDENTE, "mes": "OUTUBRO", "ano": 2026,
         "tipo": "Despesa", "forma_pagamento": "Crédito", "data_liquidacao": None},
        {"id": 11, "valor": 60, "status": STATUS_PENDENTE, "mes": "NOVEMBRO", "ano": 2026,
         "tipo": "Despesa", "forma_pagamento": "Crédito", "data_liquidacao": None},
    ]

    with pytest.raises(ValueError, match="única competência"):
        service.liquidar_fatura_cartao([10, 11], "2026-11-15")

    assert repository.liquidacoes == []


def test_pagamento_de_fatura_rejeita_transacao_que_nao_e_despesa(transaction_service):
    service, repository = transaction_service
    repository.transacoes = [{
        "id": 10, "valor": 90, "status": STATUS_PENDENTE, "mes": "NOVEMBRO", "ano": 2026,
        "tipo": "Receita", "forma_pagamento": "Crédito", "data_liquidacao": None,
    }]

    with pytest.raises(ValueError, match="despesas"):
        service.liquidar_fatura_cartao([10], "2026-11-15")

    assert repository.liquidacoes == []


def test_criacao_direta_de_pago_sem_data_e_rejeitada(transaction_service):
    service, repository = transaction_service

    with pytest.raises(ValueError, match="exige data efetiva"):
        service.inserir_dados([{"descricao": "Novo pago", "status": STATUS_PAGO}])

    assert repository.inseridos == []


def test_restauracao_preserva_compra_credito_paga_do_historico(transaction_service):
    service, repository = transaction_service

    service.restaurar_backup_historico([{
        "ano": 2025, "mes": "OUTUBRO", "descricao": "Compra antiga no cartão",
        "valor": 50, "tipo": "Despesa", "status": STATUS_PAGO,
        "forma_pagamento": "Crédito", "data_transacao": "2025-10-02",
        "data_liquidacao": "2025-11-12",
    }])

    registro = repository.restauracoes[0][0]
    assert registro["status"] == STATUS_PAGO
    assert registro["mes"] == "OUTUBRO"
    assert registro["data_liquidacao"] == "2025-11-12"


def test_restauracao_rejeita_base_com_transacoes_sem_escrever(transaction_service):
    service, repository = transaction_service
    def restaurar_em_base_ocupada(_dados):
        raise ValueError(
            "A restauração exige a tabela de transações vazia. "
            "O backup não é mesclado nem substitui dados existentes."
        )

    repository.restaurar_backup_transacoes = restaurar_em_base_ocupada

    with pytest.raises(ValueError, match="tabela de transações vazia"):
        service.restaurar_backup_historico([{
            "ano": 2025, "mes": "OUTUBRO", "descricao": "Compra do backup",
            "valor": 50, "tipo": "Despesa", "status": STATUS_PAGO,
        }])

    assert repository.restauracoes == []


def test_restauracao_desvincula_ocorrencia_recorrente_sem_regra_no_backup(
    transaction_service,
):
    service, repository = transaction_service

    service.restaurar_backup_historico([{
        "ano": 2025, "mes": "OUTUBRO", "descricao": "Internet antiga",
        "valor": 50, "tipo": "Despesa", "status": STATUS_PAGO,
        "recorrencia_id": 123, "competencia_ocorrencia": "2025-10-01",
    }])

    registro = repository.restauracoes[0][0]
    assert "recorrencia_id" not in registro
    assert "competencia_ocorrencia" not in registro
    assert registro["status"] == STATUS_PAGO


def test_restauracao_controlada_preserva_pago_legado_sem_data(transaction_service):
    service, repository = transaction_service
    service.restaurar_backup_historico([{
        "ano": 2025, "mes": "OUTUBRO", "descricao": "Compra antiga",
        "valor": 50, "tipo": "Despesa", "status": STATUS_PAGO,
    }])

    assert repository.restauracoes == [[{
        "ano": 2025, "mes": "OUTUBRO", "descricao": "Compra antiga",
        "valor": 50, "tipo": "Despesa", "status": STATUS_PAGO,
    }]]


def test_restauracao_csv_preserva_nan_de_data_como_ausencia_legada(transaction_service):
    service, repository = transaction_service
    service.restaurar_backup_historico([{
        "ano": 2025, "mes": "OUTUBRO", "descricao": "Compra antiga",
        "valor": 50, "tipo": "Despesa", "status": STATUS_PAGO,
        "data_liquidacao": float("nan"), "data_transacao": float("nan"),
    }])

    restaurado = repository.restauracoes[0][0]
    assert restaurado["status"] == STATUS_PAGO
    assert "data_liquidacao" not in restaurado


def test_restauracao_valida_todo_lote_antes_de_inserir(transaction_service):
    service, repository = transaction_service
    with pytest.raises(ValueError, match="Mês do backup inválido"):
        service.restaurar_backup_historico([
            {"ano": 2025, "mes": "OUTUBRO", "descricao": "Válido", "valor": 50,
             "tipo": "Despesa", "status": STATUS_PAGO},
            {"ano": 2025, "mes": "INVÁLIDO", "descricao": "Inválido", "valor": 10,
             "tipo": "Despesa", "status": STATUS_PENDENTE},
        ])

    assert repository.restauracoes == []


def test_baixa_rejeita_transacao_sem_valor(transaction_service):
    service, repository = transaction_service
    repository.transacoes = [
        {
            "id": 7,
            "valor": None,
            "status": STATUS_PENDENTE,
            "recorrencia_id": 11,
        }
    ]

    with pytest.raises(ValueError, match="sem valor"):
        service.dar_baixa_registro(7, "2026-10-12")

    assert repository.liquidacoes == []


def test_baixa_multipla_rejeita_lote_com_valor_nulo(transaction_service):
    service, repository = transaction_service
    repository.transacoes = [
        {"id": 7, "valor": 100.0, "status": STATUS_PENDENTE, "data_liquidacao": None, "recorrencia_id": None},
        {"id": 8, "valor": None, "status": STATUS_PENDENTE, "data_liquidacao": None, "recorrencia_id": 11},
    ]

    with pytest.raises(ValueError, match="sem valor"):
        service.dar_baixa_multiplos([7, 8], "2026-10-12")

    assert repository.liquidacoes == []


def test_atualizacao_status_multipla_rejeita_valor_nulo(transaction_service):
    service, repository = transaction_service
    repository.transacoes = [
        {"id": 8, "valor": None, "status": STATUS_PENDENTE, "data_liquidacao": None, "recorrencia_id": 11}
    ]

    with pytest.raises(ValueError, match="sem valor"):
        service.atualizar_status_multiplos([8], STATUS_PAGO, "2026-10-12")

    assert repository.liquidacoes == []


def test_baixa_multipla_continua_funcionando_com_valor_conhecido(
    transaction_service,
):
    service, repository = transaction_service
    repository.transacoes = [
        {"id": 8, "valor": 100.0, "status": STATUS_PENDENTE, "data_liquidacao": None, "recorrencia_id": None}
    ]

    service.atualizar_status_multiplos([8], STATUS_PAGO, "2026-10-12")

    assert repository.liquidacoes == [([8], "2026-10-12", {})]


def test_atualizacao_direta_rejeita_pago_com_valor_nulo(transaction_service):
    service, repository = transaction_service
    repository.transacoes = [
        {
            "id": 7,
            "valor": None,
            "status": STATUS_PENDENTE,
            "recorrencia_id": 11,
        }
    ]

    with pytest.raises(ValueError, match="sem valor"):
        service.atualizar_registro(7, {"status": STATUS_PAGO})

    assert repository.atualizacoes == []


def test_edicao_de_ocorrencia_nula_preserva_identidade_e_status(transaction_service):
    service, repository = transaction_service
    repository.transacoes = [
        {
            "id": 7,
            "valor": None,
            "status": STATUS_PENDENTE,
            "recorrencia_id": 11,
            "competencia_ocorrencia": "2026-10-01",
        }
    ]

    service.atualizar_registro(
        7,
        {
            "descricao": "Internet",
            "valor": 125.0,
            "status": STATUS_PENDENTE,
        },
    )

    assert repository.atualizacoes == [
        (
            7,
            {
                "descricao": "Internet",
                "valor": 125.0,
                "status": STATUS_PENDENTE,
            },
        )
    ]
    assert repository.transacoes[0]["recorrencia_id"] == 11
    assert repository.transacoes[0]["competencia_ocorrencia"] == "2026-10-01"


def test_edicao_de_ocorrencia_nula_nao_permite_pagar_ao_preencher_valor(
    transaction_service,
):
    service, repository = transaction_service
    repository.transacoes = [
        {
            "id": 7,
            "valor": None,
            "status": STATUS_PENDENTE,
            "recorrencia_id": 11,
        }
    ]

    with pytest.raises(ValueError, match="permanecer pendentes"):
        service.atualizar_registro(
            7,
            {
                "valor": 125.0,
                "status": STATUS_PAGO,
                "data_liquidacao": "2026-10-12",
            },
        )

    assert repository.atualizacoes == []


def test_edicao_nao_permite_alterar_identidade_da_ocorrencia(transaction_service):
    service, repository = transaction_service

    with pytest.raises(ValueError, match="identidade"):
        service.atualizar_registro(
            42,
            {"recorrencia_id": 99},
        )

    assert repository.atualizacoes == []


def test_exclusao_individual_rejeita_ocorrencia_recorrente(transaction_service):
    service, repository = transaction_service
    repository.transacoes = [
        {"id": 7, "valor": 100.0, "recorrencia_id": 11}
    ]

    with pytest.raises(ValueError, match="recorrentes"):
        service.excluir_registro(7)

    assert repository.exclusoes == []


def test_exclusao_em_lote_rejeita_lote_misto_sem_exclusao_parcial(
    transaction_service,
):
    service, repository = transaction_service
    repository.transacoes = [
        {"id": 7, "valor": 100.0, "recorrencia_id": None},
        {"id": 8, "valor": 100.0, "recorrencia_id": 11},
    ]

    with pytest.raises(ValueError, match="recorrentes"):
        service.excluir_multiplos([7, 8])

    assert repository.exclusoes == []


def test_exclusao_manual_continua_funcionando(transaction_service):
    service, repository = transaction_service
    repository.transacoes = [
        {"id": 7, "valor": 100.0, "recorrencia_id": None}
    ]

    service.excluir_registro(7)

    assert repository.exclusoes == [("individual", 7)]


def test_prever_parcelas_distribui_residuo_de_centavos_na_ultima(transaction_service):
    service, _ = transaction_service

    previsao = service.prever_parcelas(
        ano=2030,
        mes="JANEIRO",
        valor_total=250.00,
        total_parcelas=3,
        forma_pagamento="PIX",
        data_transacao="2026-11-14",
    )

    assert [item["valor"] for item in previsao] == [83.33, 83.33, 83.34]
    assert round(sum(item["valor"] for item in previsao), 2) == 250.00
    assert [(item["mes"], item["ano"]) for item in previsao] == [
        ("JANEIRO", 2030),
        ("FEVEREIRO", 2030),
        ("MARÇO", 2030),
    ]


def test_prever_parcelas_credito_usa_competencia_calculada_pela_data(transaction_service):
    service, _ = transaction_service

    previsao = service.prever_parcelas(
        ano=2030,
        mes="JANEIRO",
        valor_total=100.00,
        total_parcelas=3,
        forma_pagamento="Crédito",
        data_transacao="2030-01-14",
    )

    assert [(item["mes"], item["ano"]) for item in previsao] == [
        ("FEVEREIRO", 2030),
        ("MARÇO", 2030),
        ("ABRIL", 2030),
    ]


def test_inserir_parcelado_persiste_os_mesmos_valores_da_previa(transaction_service):
    service, repository = transaction_service

    previsao = service.prever_parcelas(
        ano=2030,
        mes="JANEIRO",
        valor_total=250.00,
        total_parcelas=3,
        forma_pagamento="PIX",
        data_transacao="2030-01-10",
    )
    service.inserir_parcelado(
        ano=2030,
        mes="JANEIRO",
        descricao="Compra parcelada",
        valor_total=250.00,
        tipo="Despesa",
        status=STATUS_PENDENTE,
        categoria="Mercado",
        total_parcelas=3,
        forma_pagamento="PIX",
        data_transacao="2030-01-10",
    )

    registros = repository.inseridos[0]
    assert [item["valor"] for item in registros] == [
        item["valor"] for item in previsao
    ]
    assert [(item["mes"], item["ano"]) for item in registros] == [
        (item["mes"], item["ano"]) for item in previsao
    ]
    assert round(sum(item["valor"] for item in registros), 2) == 250.00


@pytest.mark.parametrize(
    ("valor", "parcelas", "mensagem"),
    [
        (0, 2, "maior que zero"),
        (0.01, 2, "parcelas mínimas"),
        (100, 0, "inteiro entre 1 e 60"),
        (100, 61, "inteiro entre 1 e 60"),
    ],
)
def test_prever_parcelas_rejeita_valores_ou_quantidades_invalidos(
    transaction_service, valor, parcelas, mensagem
):
    service, _ = transaction_service

    with pytest.raises(ValueError, match=mensagem):
        service.prever_parcelas(
            ano=2030,
            mes="JANEIRO",
            valor_total=valor,
            total_parcelas=parcelas,
            forma_pagamento="PIX",
        )


def test_prever_parcelas_distribui_residuo_sem_concentrar_centavos_na_ultima(
    transaction_service,
):
    service, _ = transaction_service

    previsao = service.prever_parcelas(
        ano=2030,
        mes="JANEIRO",
        valor_total=5.00,
        total_parcelas=3,
        forma_pagamento="PIX",
    )

    assert [item["valor"] for item in previsao] == [1.66, 1.67, 1.67]
    assert round(sum(item["valor"] for item in previsao), 2) == 5.00


def test_backup_csv_versionado_faz_round_trip_sem_perder_dados_financeiros(
    transaction_service,
):
    service, repository = transaction_service
    origem = [
        {
            "id": 101,
            "criado_em": "2026-10-01T10:00:00+00:00",
            "mes": "OUTUBRO",
            "descricao": "00001234",
            "valor": 0.1,
            "tipo": "Despesa",
            "status": STATUS_PENDENTE,
            "ano": 2026,
            "categoria": None,
            "parcela_atual": None,
            "total_parcelas": None,
            "grupo_parcelamento": None,
            "vencimento": None,
            "forma_pagamento": None,
            "data_transacao": None,
            "data_liquidacao": None,
            "recorrencia_id": None,
            "competencia_ocorrencia": None,
        },
        {
            "id": 102,
            "criado_em": "2026-10-02T11:30:00+00:00",
            "mes": "NOVEMBRO",
            "descricao": "Compra parcelada, com vírgula, e acentuação",
            "valor": 1234.56,
            "tipo": "Despesa",
            "status": STATUS_PAGO,
            "ano": 2026,
            "categoria": "Casa",
            "parcela_atual": 1,
            "total_parcelas": 3,
            "grupo_parcelamento": "grupo-backup-123",
            "vencimento": 10,
            "forma_pagamento": "Crédito",
            "data_transacao": "2026-10-03",
            "data_liquidacao": "2026-11-12",
            "recorrencia_id": 77,
            "competencia_ocorrencia": "2026-11-01",
        },
    ]
    repository.carregar_historico_completo = lambda: pd.DataFrame(origem)

    arquivo = service.gerar_backup_transacoes()
    assert arquivo.startswith(b"backup_format_version,")

    registros = service.validar_backup_csv(arquivo)
    assert len(registros) == 2
    assert registros[0]["descricao"] == "00001234"
    assert registros[0]["valor"] == "0.1"
    assert registros[0]["categoria"] is None
    assert registros[0]["vencimento"] is None
    assert registros[0]["parcela_atual"] is None
    assert registros[1]["descricao"] == origem[1]["descricao"]
    assert registros[1]["valor"] == "1234.56"
    assert registros[1]["parcela_atual"] == 1
    assert registros[1]["total_parcelas"] == 3
    assert registros[1]["vencimento"] == 10
    assert registros[1]["grupo_parcelamento"] == "grupo-backup-123"
    assert registros[1]["data_transacao"] == "2026-10-03"
    assert registros[1]["data_liquidacao"] == "2026-11-12"
    assert "id" not in registros[0]
    assert "criado_em" not in registros[0]
    assert "recorrencia_id" not in registros[1]
    assert "competencia_ocorrencia" not in registros[1]

    assert service.restaurar_backup_historico(registros) == 2
    assert repository.restauracoes == [registros]


def test_backup_csv_legado_sem_versao_continua_compativel(transaction_service):
    service, _ = transaction_service
    csv_legado = (
        "mes,descricao,valor,tipo,status,ano,categoria,vencimento\n"
        "OUTUBRO,000045,80.00,Saída,Pendente,2025,,10.0\n"
    )

    registros = service.validar_backup_csv(csv_legado.encode("utf-8"))

    assert registros == [{
        "mes": "OUTUBRO",
        "descricao": "000045",
        "valor": "80.00",
        "tipo": "Despesa",
        "status": STATUS_PENDENTE,
        "ano": 2025,
        "categoria": None,
        "vencimento": 10,
    }]


@pytest.mark.parametrize(
    "conteudo, mensagem",
    [
        (b"", "vazio"),
        (b"mes,descricao\nOUTUBRO,Conta\n", "colunas obrigatórias"),
        (
            b"backup_format_version,mes,descricao,valor,tipo,status,ano\n"
            b"99,OUTUBRO,Conta,10,Despesa,Pendente,2025\n",
            "Versão de backup não suportada",
        ),
        (
            b"mes,descricao,valor,tipo,status,ano,campo_novo\n"
            b"OUTUBRO,Conta,10,Despesa,Pendente,2025,x\n",
            "colunas não reconhecidas",
        ),
        (
            b"mes,descricao,valor,tipo,status,ano\n"
            b"OUTUBRO,Conta,10,Despesa,Pendente\n",
            "incompleta",
        ),
    ],
)
def test_backup_csv_rejeita_arquivo_invalido_sem_persistir(
    transaction_service, conteudo, mensagem
):
    service, repository = transaction_service

    with pytest.raises(ValueError, match=mensagem):
        service.validar_backup_csv(conteudo)

    assert repository.restauracoes == []


def test_backup_csv_rejeita_vencimento_fracionario(transaction_service):
    service, repository = transaction_service
    csv_invalido = (
        "mes,descricao,valor,tipo,status,ano,vencimento\n"
        "OUTUBRO,Conta,10,Despesa,Pendente,2025,10.5\n"
    )

    with pytest.raises(ValueError, match="vencimento deve ser um número inteiro"):
        service.validar_backup_csv(csv_invalido)

    assert repository.restauracoes == []


def test_backup_versionado_detecta_alteracao_de_conteudo(transaction_service):
    service, repository = transaction_service
    origem = [{
        "id": 501, "criado_em": "2026-10-01T10:00:00+00:00",
        "mes": "OUTUBRO", "descricao": "Internet", "valor": 99.9,
        "tipo": "Despesa", "status": STATUS_PENDENTE, "ano": 2026,
        "categoria": "Casa", "parcela_atual": None, "total_parcelas": None,
        "grupo_parcelamento": None, "vencimento": None,
        "forma_pagamento": "PIX", "data_transacao": "2026-10-01",
        "data_liquidacao": None, "recorrencia_id": None,
        "competencia_ocorrencia": None,
    }]
    repository.carregar_historico_completo = lambda: pd.DataFrame(origem)
    arquivo = service.gerar_backup_transacoes()
    alterado = arquivo.replace(b"99.9", b"199.9", 1)

    with pytest.raises(ValueError, match="integridade do backup"):
        service.validar_backup_csv(alterado)
    assert repository.restauracoes == []


def test_backup_versionado_detecta_arquivo_truncado(transaction_service):
    service, repository = transaction_service
    origem = [{
        "id": 601, "criado_em": "2026-10-01T10:00:00+00:00",
        "mes": "OUTUBRO", "descricao": "Luz", "valor": 120,
        "tipo": "Despesa", "status": STATUS_PENDENTE, "ano": 2026,
        "categoria": None, "parcela_atual": None, "total_parcelas": None,
        "grupo_parcelamento": None, "vencimento": None,
        "forma_pagamento": None, "data_transacao": None,
        "data_liquidacao": None, "recorrencia_id": None,
        "competencia_ocorrencia": None,
    }, {
        "id": 602, "criado_em": "2026-10-02T10:00:00+00:00",
        "mes": "OUTUBRO", "descricao": "Água", "valor": 80,
        "tipo": "Despesa", "status": STATUS_PENDENTE, "ano": 2026,
        "categoria": None, "parcela_atual": None, "total_parcelas": None,
        "grupo_parcelamento": None, "vencimento": None,
        "forma_pagamento": None, "data_transacao": None,
        "data_liquidacao": None, "recorrencia_id": None,
        "competencia_ocorrencia": None,
    }]
    repository.carregar_historico_completo = lambda: pd.DataFrame(origem)
    arquivo = service.gerar_backup_transacoes()
    truncado = b"\n".join(arquivo.splitlines()[:-1]) + b"\n"

    with pytest.raises(ValueError, match="Backup incompleto"):
        service.validar_backup_csv(truncado)
    assert repository.restauracoes == []


def test_backup_versionado_rejeita_identificadores_duplicados(transaction_service):
    service, repository = transaction_service
    origem = [{
        "id": 701, "criado_em": "2026-10-01T10:00:00+00:00",
        "mes": "OUTUBRO", "descricao": "Energia", "valor": 100,
        "tipo": "Despesa", "status": STATUS_PENDENTE, "ano": 2026,
        "categoria": None, "parcela_atual": None, "total_parcelas": None,
        "grupo_parcelamento": None, "vencimento": None,
        "forma_pagamento": None, "data_transacao": None,
        "data_liquidacao": None, "recorrencia_id": None,
        "competencia_ocorrencia": None,
    }]
    repository.carregar_historico_completo = lambda: pd.DataFrame(origem)
    arquivo = service.gerar_backup_transacoes()
    linhas = arquivo.decode("utf-8").splitlines()
    linhas.append(linhas[1])
    duplicado = "\n".join(linhas) + "\n"

    # A repetição também viola a contagem declarada; o arquivo nunca chega ao RPC.
    with pytest.raises(ValueError, match="quantidade de registros"):
        service.validar_backup_csv(duplicado)
    assert repository.restauracoes == []


@pytest.mark.parametrize(
    "forma_pagamento",
    ["Transferência", "Débito automático", "PIX Automático", "Rendimento"],
)
def test_restauracao_preserva_formas_de_pagamento_historicas(transaction_service, forma_pagamento):
    service, repository = transaction_service

    service.restaurar_backup_historico([{
        "ano": 2026, "mes": "OUTUBRO", "descricao": "Registro legado",
        "valor": 25, "tipo": "Despesa", "status": STATUS_PENDENTE,
        "forma_pagamento": forma_pagamento,
    }])

    assert repository.restauracoes[0][0]["forma_pagamento"] == forma_pagamento


def test_backup_exporta_pandas_nat_como_campo_vazio(transaction_service):
    service, repository = transaction_service
    origem = [{
        "id": 801, "criado_em": pd.Timestamp("2026-10-01T10:00:00Z"),
        "mes": "OUTUBRO", "descricao": "Sem data da compra", "valor": 10.0,
        "tipo": "Despesa", "status": STATUS_PENDENTE, "ano": 2026,
        "categoria": None, "parcela_atual": None, "total_parcelas": None,
        "grupo_parcelamento": None, "vencimento": None,
        "forma_pagamento": None, "data_transacao": pd.NaT,
        "data_liquidacao": pd.NaT, "recorrencia_id": None,
        "competencia_ocorrencia": None,
    }]
    repository.carregar_historico_completo = lambda: pd.DataFrame(origem)

    arquivo = service.gerar_backup_transacoes()
    restaurados = service.validar_backup_csv(arquivo)

    assert restaurados[0]["data_transacao"] is None
    assert restaurados[0].get("data_liquidacao") is None


def test_backup_exporta_pandas_na_como_campo_vazio(transaction_service):
    service, repository = transaction_service
    origem = [{
        "id": 802, "criado_em": pd.Timestamp("2026-10-01T10:00:00Z"),
        "mes": "OUTUBRO", "descricao": "Sem categoria", "valor": 10.0,
        "tipo": "Despesa", "status": STATUS_PENDENTE, "ano": 2026,
        "categoria": pd.NA, "parcela_atual": pd.NA, "total_parcelas": pd.NA,
        "grupo_parcelamento": pd.NA, "vencimento": pd.NA,
        "forma_pagamento": pd.NA, "data_transacao": pd.NA,
        "data_liquidacao": pd.NA, "recorrencia_id": pd.NA,
        "competencia_ocorrencia": pd.NA,
    }]
    repository.carregar_historico_completo = lambda: pd.DataFrame(origem)

    arquivo = service.gerar_backup_transacoes()
    restaurados = service.validar_backup_csv(arquivo)

    assert restaurados[0]["categoria"] is None
    assert restaurados[0]["vencimento"] is None
    assert restaurados[0].get("forma_pagamento") is None
    assert restaurados[0]["data_transacao"] is None


def test_backup_legado_rejeita_id_duplicado(transaction_service):
    service, repository = transaction_service
    csv_legado = (
        "id,mes,descricao,valor,tipo,status,ano\n"
        "10,OUTUBRO,Conta,10,Despesa,Pendente,2025\n"
        "10,NOVEMBRO,Outra conta,20,Despesa,Pendente,2025\n"
    )

    with pytest.raises(ValueError, match="identificadores.*duplicados"):
        service.validar_backup_csv(csv_legado)
    assert repository.restauracoes == []
