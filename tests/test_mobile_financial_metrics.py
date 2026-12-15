from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from streamlit.testing.v1 import AppTest

from components import mobile


def test_mobile_restores_monthly_metrics_when_opening_balance_is_missing(monkeypatch):
    monkeypatch.setattr(mobile, "carregar_saldo_inicial", lambda: None)

    app = AppTest.from_string(
        """
import pandas as pd
import streamlit as st
from components import mobile

st.session_state.ano_mobile = 2026
st.session_state.mes_mobile = "NOVEMBRO"
dados = pd.DataFrame([
    {"tipo": "Entrada", "status": "Pago", "valor": 1500.0},
    {"tipo": "Saída", "status": "Pago", "valor": 500.0},
    {"tipo": "Saída", "status": "Pendente", "valor": 200.0},
])
mobile._render_metrics(dados)
"""
    ).run()

    assert not app.exception
    markdown = "\n".join(item.value for item in app.markdown)
    assert "RESUMO DO MÊS" in markdown
    assert "Pago" in markdown
    assert "Pendente" in markdown
    assert "Saldo calculado" not in markdown
    assert "R$ 500,00" in markdown
    assert "R$ 200,00" in markdown
    assert "POSIÇÃO FINANCEIRA" in markdown
    assert "Saldo disponível" in markdown
    assert "Saldo projetado" in markdown
    assert any("A posição financeira depende" in item.value for item in app.info)


def test_mobile_shows_consolidated_indicators_when_opening_balance_exists(monkeypatch):
    abertura = SimpleNamespace(
        valor=Decimal("1000.00"),
        data_base=date(2026, 11, 1),
    )
    posicao = SimpleNamespace(
        saldo_disponivel=Decimal("1200.00"),
        resultado_acumulado=Decimal("800.00"),
        saldo_projetado=Decimal("900.00"),
    )
    monkeypatch.setattr(mobile, "carregar_saldo_inicial", lambda: abertura)
    monkeypatch.setattr(mobile, "calcular_posicao_configurada", lambda _ref: posicao)

    app = AppTest.from_string(
        """
import pandas as pd
import streamlit as st
from components import mobile

st.session_state.ano_mobile = 2026
st.session_state.mes_mobile = "NOVEMBRO"
mobile._render_metrics(pd.DataFrame([
    {"tipo": "Despesa", "status": "Pago", "valor": 100.0},
]))
"""
    ).run()

    assert not app.exception
    markdown = "\n".join(item.value for item in app.markdown)
    assert "RESUMO DO MÊS" in markdown
    assert "POSIÇÃO FINANCEIRA" in markdown
    assert "R$ 1.200,00" in markdown
    assert "R$ 800,00" not in markdown
    assert "R$ 900,00" in markdown
    assert "Saldo calculado" not in markdown
    assert "Resultado acumulado" not in markdown


def test_opening_balance_form_does_not_accept_empty_value_as_zero(monkeypatch):
    saved = []
    monkeypatch.setattr(
        mobile,
        "salvar_saldo_inicial",
        lambda valor, data_base: saved.append((valor, data_base)),
    )

    app = AppTest.from_string(
        """
from components import mobile
mobile._render_saldo_inicial_config(None)
"""
    ).run()

    assert not app.exception
    assert app.number_input[0].value is None

    app.button[0].click().run()

    assert not app.exception
    assert saved == []
    assert any("Informe o saldo real" in item.value for item in app.error)


def test_opening_balance_form_saves_explicit_value_and_base_date(monkeypatch):
    saved = []
    monkeypatch.setattr(
        mobile,
        "salvar_saldo_inicial",
        lambda valor, data_base: saved.append((valor, data_base)),
    )

    app = AppTest.from_string(
        """
from components import mobile
mobile._render_saldo_inicial_config(None)
"""
    ).run()

    app.number_input[0].set_value(1234.56)
    app.date_input[0].set_value(date(2026, 11, 13))
    app.button[0].click().run()

    assert not app.exception
    assert len(saved) == 1
    assert saved[0][0] == 1234.56
    assert saved[0][1] == date(2026, 11, 13)



def test_mobile_filters_expose_type_selector_with_all_as_default():
    app = AppTest.from_string(
        """
from components import mobile
mobile._render_filters()
"""
    ).run()

    assert not app.exception
    filtro = next(item for item in app.selectbox if item.label == "Tipo de transação")
    assert filtro.value == "Todos"
    assert filtro.options == ["Todos", "Receitas", "Despesas"]


def test_mobile_filters_hide_transaction_type_on_recurrences_screen():
    app = AppTest.from_string(
        """
import streamlit as st
from components import mobile
st.session_state["mobile_fluxo_ativo"] = "Recorrências"
mobile._render_filters()
"""
    ).run()

    assert not app.exception
    assert all(item.label != "Tipo de transação" for item in app.selectbox)


def test_mobile_sinaliza_projecao_parcial_quando_recorrencia_nao_tem_valor(monkeypatch):
    abertura = SimpleNamespace(
        valor=Decimal("1000.00"),
        data_base=date(2026, 12, 1),
    )
    posicao = SimpleNamespace(
        saldo_disponivel=Decimal("1000.00"),
        saldo_projetado=Decimal("900.00"),
        ocorrencias_recorrentes_sem_valor=2,
    )
    monkeypatch.setattr(mobile, "carregar_saldo_inicial", lambda: abertura)
    monkeypatch.setattr(mobile, "calcular_posicao_configurada", lambda _ref: posicao)

    app = AppTest.from_string(
        """
import pandas as pd
import streamlit as st
from components import mobile
st.session_state.ano_mobile = 2026
st.session_state.mes_mobile = "DEZEMBRO"
mobile._render_metrics(pd.DataFrame([
    {"tipo": "Despesa", "status": "Pendente", "valor": 100.0},
]))
"""
    ).run()

    assert not app.exception
    assert any(
        "Projeção parcial" in item.value and "2 ocorrência(s)" in item.value
        for item in app.caption
    )

def test_mobile_exibe_composicao_real_do_saldo_projetado(monkeypatch):
    import pandas as pd

    abertura = SimpleNamespace(
        valor=Decimal("500.00"),
        data_base=date(2026, 12, 1),
    )
    ocorrencias = (
        SimpleNamespace(
            tipo="Receita",
            descricao="Salário",
            categoria="Renda",
            forma_pagamento="PIX",
            valor=Decimal("300.00"),
            data_programada=date(2026, 12, 30),
            competencia_financeira=date(2026, 12, 1),
        ),
        SimpleNamespace(
            tipo="Despesa",
            descricao="Academia",
            categoria="Saúde",
            forma_pagamento="Débito",
            valor=Decimal("60.00"),
            data_programada=date(2026, 12, 20),
            competencia_financeira=date(2026, 12, 1),
        ),
    )
    posicao = SimpleNamespace(
        saldo_disponivel=Decimal("500.00"),
        saldo_projetado=Decimal("700.00"),
        receitas_previstas=Decimal("80.00"),
        despesas_previstas=Decimal("120.00"),
        receitas_recorrentes_previstas=Decimal("300.00"),
        despesas_recorrentes_previstas=Decimal("60.00"),
        ocorrencias_recorrentes_sem_valor=0,
        pendencias=pd.DataFrame([
            {
                "tipo": "Receita",
                "descricao": "Serviço recebido",
                "categoria": "Serviços",
                "valor": 80,
                "valor_calculado": Decimal("80.00"),
                "competencia_referencia": "Dezembro/2026",
                "forma_pagamento": "PIX",
            },
            {
                "tipo": "Despesa",
                "descricao": "Conta de internet",
                "categoria": "Moradia",
                "valor": 120,
                "valor_calculado": Decimal("120.00"),
                "competencia_referencia": "Dezembro/2026",
                "forma_pagamento": "Boleto",
            },
        ]),
        detalhes_recorrencias_previstas=ocorrencias,
    )
    monkeypatch.setattr(mobile, "carregar_saldo_inicial", lambda: abertura)
    monkeypatch.setattr(mobile, "calcular_posicao_configurada", lambda _ref: posicao)
    render_detalhamento = mobile._render_detalhamento_saldo_projetado
    monkeypatch.setattr(
        mobile,
        "_render_detalhamento_saldo_projetado",
        lambda dados: render_detalhamento(dados, expanded=True),
    )

    app = AppTest.from_string(
        """
import pandas as pd
import streamlit as st
from components import mobile
st.session_state.ano_mobile = 2026
st.session_state.mes_mobile = "DEZEMBRO"
mobile._render_metrics(pd.DataFrame())
"""
    ).run()

    assert not app.exception
    detalhamento = next(
        item for item in app.expander
        if item.label == "Detalhamento do saldo projetado"
    )
    assert detalhamento.proto.expanded

    assert not app.exception
    markdown = "\n".join(item.value for item in app.markdown)
    captions = "\n".join(item.value for item in app.caption)
    texto = "\n".join(item.value for item in app.text)
    assert "Receitas pendentes" in markdown
    assert "Despesas pendentes" in markdown
    assert "Receitas recorrentes previstas" in markdown
    assert "Despesas recorrentes previstas" in markdown
    assert "Saldo projetado" in markdown
    assert "Serviço recebido" in texto
    assert "Conta de internet" in texto
    assert "Salário" in texto
    assert "Academia" in texto
    assert "Programada em 30/12/2026" in captions
    assert "Competência financeira 12/2026" in captions


def test_mobile_filters_group_all_transaction_selectors_in_one_collapsed_expander():
    app = AppTest.from_string(
        """
from components import mobile
mobile._render_filters()
"""
    ).run()

    assert not app.exception
    assert len(app.expander) == 1
    filtros = app.expander[0]
    assert filtros.label == "🔎 Filtro"
    assert not filtros.proto.expanded
    labels = [
        item.label
        for item in filtros.selectbox
    ]
    assert labels == [
        "Ano",
        "📅 Mês",
        "Status",
        "Tipo de transação",
        "Categoria",
        "Forma de pagamento",
    ]
    assert len(filtros.text_input) == 1
    assert filtros.text_input[0].label == "🔍 Buscar transação"


def test_mobile_recurrence_filters_expander_hides_transaction_only_selectors():
    app = AppTest.from_string(
        """
import streamlit as st
from components import mobile
st.session_state["mobile_fluxo_ativo"] = "Recorrências"
mobile._render_filters()
"""
    ).run()

    assert not app.exception
    assert len(app.expander) == 1
    labels = [item.label for item in app.expander[0].selectbox]
    assert labels == ["Ano", "📅 Mês", "Status"]
    assert len(app.expander[0].text_input) == 0
