from copy import deepcopy
from datetime import date
from decimal import Decimal

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from components import mobile_transactions
from services import financial_service, transaction_service
from utils.status import STATUS_PAGO, STATUS_PENDENTE


class FakeFinancialRepository:
    """Repositório em memória com o contrato usado pelos fluxos financeiros."""

    def __init__(self):
        self.transacoes = []
        self.proxima_id = 1
        self.liquidacoes = []
        self.exclusoes_de_grupo = []

    def inserir_dados(self, dados):
        for item in dados:
            registro = deepcopy(item)
            registro["id"] = self.proxima_id
            self.proxima_id += 1
            self.transacoes.append(registro)

    def carregar_transacoes_por_ids(self, ids):
        ids = set(ids)
        return [
            deepcopy(registro)
            for registro in self.transacoes
            if registro["id"] in ids
        ]

    def liquidar_transacoes(
        self, ids, data_liquidacao, dados_adicionais=None, *, permitir_credito=False
    ):
        ids = set(ids)
        atualizados = []
        for registro in self.transacoes:
            if registro["id"] not in ids:
                continue
            if registro.get("status") != STATUS_PENDENTE:
                continue
            if registro.get("data_liquidacao") is not None:
                continue
            if registro.get("forma_pagamento") == "Crédito" and not permitir_credito:
                continue

            registro.update(
                {
                    "status": STATUS_PAGO,
                    "data_liquidacao": data_liquidacao,
                    **(dados_adicionais or {}),
                }
            )
            atualizados.append(deepcopy(registro))

        self.liquidacoes.append(
            (sorted(ids), data_liquidacao, bool(permitir_credito))
        )
        return atualizados

    def carregar_transacoes_por_grupo_parcelamento(self, grupo_id):
        return [
            deepcopy(registro)
            for registro in self.transacoes
            if registro.get("grupo_parcelamento") == grupo_id
        ]

    def excluir_grupo_parcelamento(self, grupo_id):
        self.exclusoes_de_grupo.append(grupo_id)
        self.transacoes = [
            registro
            for registro in self.transacoes
            if registro.get("grupo_parcelamento") != grupo_id
        ]

    def carregar_historico_completo(self):
        return pd.DataFrame(deepcopy(self.transacoes))


@pytest.fixture
def repositorio_financeiro(monkeypatch):
    repositorio = FakeFinancialRepository()
    monkeypatch.setattr(transaction_service, "database", repositorio)
    transaction_service.carregar_dados.clear()
    transaction_service.carregar_historico_completo.clear()
    yield repositorio
    transaction_service.carregar_dados.clear()
    transaction_service.carregar_historico_completo.clear()


def _app_formulario():
    # AppTest.from_string evita linecache/UNC path do callable aninhado no WSL.
    script = (
        "from components.mobile_transactions import render_mobile_transaction_form"
        + chr(10)
        + "render_mobile_transaction_form(2026, 'OUTUBRO')"
    )
    return AppTest.from_string(script)


def _selecionar(app, rotulo, valor):
    controle = next(item for item in app.selectbox if item.label == rotulo)
    controle.set_value(valor).run()


def _criar_transacao_pela_interface(
    *, descricao, valor, tipo, forma_pagamento, data_transacao,
    status=None, data_liquidacao=None,
):
    app = _app_formulario().run()
    app.button[0].click().run()
    app.text_input[0].set_value(descricao).run()
    app.number_input[0].set_value(float(valor)).run()
    _selecionar(app, "Tipo", tipo)
    _selecionar(app, "Categoria", "Outros")
    _selecionar(app, "Forma de pagamento", forma_pagamento)
    if status is not None:
        _selecionar(app, "Status", status)

    campo_data = next(item for item in app.date_input if item.label == "Data da transação")
    campo_data.set_value(data_transacao).run()
    if data_liquidacao is not None:
        campo_liquidacao = next(
            item for item in app.date_input
            if item.label == "Data efetiva do pagamento"
        )
        campo_liquidacao.set_value(data_liquidacao).run()

    next(item for item in app.button if item.label == "💾 Salvar transação").click().run()
    assert not app.exception
    return app


def _posicao(repositorio, referencia, saldo_inicial=1000):
    return financial_service.calcular_posicao_financeira(
        repositorio.carregar_historico_completo(),
        referencia,
        financial_service.criar_saldo_inicial(
            saldo_inicial,
            date(referencia.year, referencia.month, 1),
        ),
        recorrencias=[],
        hoje=referencia,
    )


def test_fluxo_mobile_persistencia_e_indicadores_separam_pago_de_pendente(
    monkeypatch, repositorio_financeiro
):
    monkeypatch.setattr(
        mobile_transactions,
        "inserir_parcelado",
        transaction_service.inserir_parcelado,
    )

    receita = _criar_transacao_pela_interface(
        descricao="Salário",
        valor=5000,
        tipo="Receita",
        forma_pagamento="PIX",
        data_transacao=date(2026, 10, 1),
        data_liquidacao=date(2026, 10, 1),
    )
    despesa = _criar_transacao_pela_interface(
        descricao="Aluguel",
        valor=850,
        tipo="Despesa",
        forma_pagamento="PIX",
        data_transacao=date(2026, 10, 10),
        status=STATUS_PENDENTE,
    )

    assert any("1 registro(s) enviado(s)" in item.value for item in receita.success)
    assert any("1 registro(s) enviado(s)" in item.value for item in despesa.success)
    assert len(repositorio_financeiro.transacoes) == 2

    salario, aluguel = repositorio_financeiro.transacoes
    assert salario["status"] == STATUS_PAGO
    assert salario["data_liquidacao"] == "2026-10-01"
    assert aluguel["status"] == STATUS_PENDENTE
    assert "data_liquidacao" not in aluguel

    posicao = _posicao(repositorio_financeiro, date(2026, 10, 31))
    assert posicao.saldo_disponivel == Decimal("6000.00")
    assert posicao.resultado_acumulado == Decimal("4150.00")
    assert posicao.despesas_previstas == Decimal("850.00")
    assert posicao.saldo_projetado == Decimal("5150.00")
    assert len(posicao.pendencias) == 1
    assert posicao.pendencias.iloc[0]["descricao"] == "Aluguel"


def test_fluxo_credito_exige_fatura_e_nao_duplica_despesa(
    monkeypatch, repositorio_financeiro
):
    monkeypatch.setattr(
        mobile_transactions,
        "inserir_parcelado",
        transaction_service.inserir_parcelado,
    )

    app = _criar_transacao_pela_interface(
        descricao="Compra no cartão",
        valor=350,
        tipo="Despesa",
        forma_pagamento="Crédito",
        data_transacao=date(2026, 10, 5),
    )

    assert any("1 registro(s) enviado(s)" in item.value for item in app.success)
    assert len(repositorio_financeiro.transacoes) == 1
    compra = repositorio_financeiro.transacoes[0]
    assert compra["mes"] == "NOVEMBRO"
    assert compra["ano"] == 2026
    assert compra["status"] == STATUS_PENDENTE
    assert "data_liquidacao" not in compra

    with pytest.raises(ValueError, match="Crédito devem ser liquidadas"):
        transaction_service.dar_baixa_multiplos([compra["id"]], date(2026, 11, 15))

    transaction_service.liquidar_fatura_cartao(
        [compra["id"]], date(2026, 11, 15)
    )

    assert repositorio_financeiro.liquidacoes == [
        ([compra["id"]], "2026-11-15", True)
    ]
    assert len(repositorio_financeiro.transacoes) == 1
    assert repositorio_financeiro.transacoes[0]["status"] == STATUS_PAGO
    assert repositorio_financeiro.transacoes[0]["data_liquidacao"] == "2026-11-15"

    posicao = _posicao(repositorio_financeiro, date(2026, 11, 30))
    assert posicao.saldo_disponivel == Decimal("650.00")
    assert posicao.resultado_acumulado == Decimal("-350.00")
    assert posicao.saldo_projetado == Decimal("650.00")
    assert len(posicao.pendencias) == 0


def test_fluxo_parcelamento_virada_de_ano_e_exclusao_do_grupo(
    repositorio_financeiro,
):
    transaction_service.inserir_parcelado(
        ano=2026,
        mes="NOVEMBRO",
        descricao="Notebook",
        valor_total=1000,
        tipo="Despesa",
        status=STATUS_PENDENTE,
        categoria="Tecnologia",
        total_parcelas=3,
        vencimento=10,
        forma_pagamento="PIX",
        data_transacao=date(2026, 11, 20),
    )

    assert len(repositorio_financeiro.transacoes) == 3
    parcelas = sorted(
        repositorio_financeiro.transacoes,
        key=lambda registro: registro["parcela_atual"],
    )
    assert [(item["mes"], item["ano"]) for item in parcelas] == [
        ("NOVEMBRO", 2026),
        ("DEZEMBRO", 2026),
        ("JANEIRO", 2027),
    ]
    assert sum(Decimal(str(item["valor"])) for item in parcelas) == Decimal("1000.00")
    grupo = {item["grupo_parcelamento"] for item in parcelas}
    assert len(grupo) == 1
    grupo_id = grupo.pop()

    transaction_service.excluir_grupo_parcelamento(grupo_id)

    assert repositorio_financeiro.exclusoes_de_grupo == [grupo_id]
    assert repositorio_financeiro.transacoes == []
