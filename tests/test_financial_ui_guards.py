import pandas as pd
from streamlit.testing.v1 import AppTest

from components import mobile, mobile_transactions
from utils.status import STATUS_PAGO


def test_mobile_metrics_show_warning_when_reference_precedes_opening_balance(monkeypatch):
    def fail_reference(_reference):
        raise ValueError("A data de referência não pode ser anterior à data-base.")

    monkeypatch.setattr(mobile, "calcular_posicao_configurada", fail_reference)

    app = AppTest.from_string(
        """
import pandas as pd
import streamlit as st
from components import mobile
st.session_state.ano_mobile = 2026
st.session_state.mes_mobile = "JANEIRO"
mobile._render_metrics(pd.DataFrame())
"""
    ).run()

    assert not app.exception
    assert any(
        "Selecione uma competência igual ou posterior à data-base" in item.value
        for item in app.warning
    )


def test_paid_transaction_status_locked_but_payment_method_editable(monkeypatch):
    monkeypatch.setattr(mobile_transactions, "atualizar_registro", lambda *_args: None)

    app = AppTest.from_string(
        """
from components import mobile_transactions
mobile_transactions._render_edicao_inline({
    "id": 9001,
    "descricao": "Conta já paga",
    "valor": 120.0,
    "categoria": "Moradia",
    "forma_pagamento": "PIX",
    "status": "Pago",
    "vencimento": 10,
    "data_transacao": "2026-10-10",
    "data_liquidacao": "2026-10-10",
})
"""
    ).run()

    assert not app.exception
    status = next(item for item in app.selectbox if item.label == "Status")
    forma = next(item for item in app.selectbox if item.label == "Forma de pagamento")
    assert status.disabled is True
    assert status.value == STATUS_PAGO
    assert forma.disabled is False
    assert "PIX" in forma.options
    assert "Débito" in forma.options
    assert "Crédito" in forma.options

def test_paid_transaction_changed_to_credit_preserves_paid_status_and_settlement(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        mobile_transactions,
        "atualizar_registro",
        lambda registro_id, dados: captured.update(
            registro_id=registro_id, dados=dados
        ),
    )

    app = AppTest.from_string(
        """
from components import mobile_transactions
mobile_transactions._render_edicao_inline({
    "id": 9002,
    "descricao": "Compra corrigida para crédito",
    "valor": 120.0,
    "categoria": "Moradia",
    "forma_pagamento": "PIX",
    "status": "Pago",
    "vencimento": 10,
    "data_transacao": "2026-10-10",
    "data_liquidacao": "2026-10-10",
})
"""
    ).run()

    forma = next(item for item in app.selectbox if item.label == "Forma de pagamento")
    forma.set_value("Crédito").run()
    next(item for item in app.button if item.label == "💾 Salvar").click().run()

    assert not app.exception
    assert captured["registro_id"] == 9002
    assert captured["dados"]["forma_pagamento"] == "Crédito"
    assert captured["dados"]["status"] == "Pago"
    assert "data_liquidacao" not in captured["dados"]


def test_transaction_type_can_be_corrected_without_changing_other_fields(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        mobile_transactions,
        "atualizar_registro",
        lambda registro_id, dados: captured.update(
            registro_id=registro_id, dados=dados
        ),
    )

    app = AppTest.from_string(
        """
from components import mobile_transactions
mobile_transactions._render_edicao_inline({
    "id": 9010,
    "descricao": "SupergasBras",
    "valor": 75.0,
    "tipo": "Receita",
    "categoria": "Moradia",
    "forma_pagamento": "PIX",
    "status": "Pendente",
    "vencimento": 15,
    "data_transacao": "2026-12-01",
    "recorrencia_id": 11,
})
"""
    ).run()

    tipo = next(item for item in app.selectbox if item.label == "Tipo")
    assert tipo.value == "Receita"
    assert tipo.options == ["Receita", "Despesa"]

    tipo.set_value("Despesa").run()
    next(item for item in app.button if item.label == "💾 Salvar").click().run()

    assert not app.exception
    assert captured["registro_id"] == 9010
    assert captured["dados"]["tipo"] == "Despesa"
    assert "recorrencia_id" not in captured["dados"]
    assert "competencia_ocorrencia" not in captured["dados"]
    assert captured["dados"]["descricao"] == "SupergasBras"
    assert captured["dados"]["valor"] == 75.0


def test_transaction_type_edit_defaults_to_expense_when_type_is_missing(monkeypatch):
    monkeypatch.setattr(mobile_transactions, "atualizar_registro", lambda *_args: None)

    app = AppTest.from_string(
        """
from components import mobile_transactions
mobile_transactions._render_edicao_inline({
    "id": 9011,
    "descricao": "Registro legado",
    "valor": 50.0,
    "categoria": "Moradia",
    "forma_pagamento": "PIX",
    "status": "Pendente",
})
"""
    ).run()

    tipo = next(item for item in app.selectbox if item.label == "Tipo")
    assert not app.exception
    assert tipo.value == "Despesa"
