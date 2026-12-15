"""Regressões para impedir leituras Supabase em interações visuais mobile."""

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from services import debt_service, recurrence_service, transaction_service


@pytest.fixture(autouse=True)
def limpar_caches_de_leitura():
    """Evita que um cache de outro teste esconda leituras deste cenário."""
    debt_service.carregar_dividas_informais.clear()
    recurrence_service.listar_recorrencias.clear()
    yield
    debt_service.carregar_dividas_informais.clear()
    recurrence_service.listar_recorrencias.clear()


def test_lista_recorrencias_reutiliza_cache_ao_alterar_filtros(monkeypatch):
    leituras = []

    def carregar_regras():
        leituras.append("supabase")
        return pd.DataFrame()

    monkeypatch.setattr(
        recurrence_service.database,
        "carregar_recorrencias",
        carregar_regras,
    )

    def renderizar_lista():
        from components import mobile_recurrences as recurrence_ui

        recurrence_ui.render_mobile_recurrence_list()

    app = AppTest.from_function(renderizar_lista).run()

    assert not app.exception
    assert leituras == ["supabase"]

    app.selectbox(key="recurrence_status_filter").select("Ativas").run()
    assert not app.exception
    app.text_input[0].set_value("internet").run()

    assert not app.exception
    assert leituras == ["supabase"]


def test_cache_de_recorrencias_e_invalidado_apos_criacao(monkeypatch):
    leituras = []

    def carregar_regras():
        leituras.append("supabase")
        return pd.DataFrame()

    monkeypatch.setattr(
        recurrence_service.database,
        "carregar_recorrencias",
        carregar_regras,
    )
    monkeypatch.setattr(
        recurrence_service.database,
        "inserir_recorrencia",
        lambda dados: {"id": 81, **dados},
    )

    recurrence_service.listar_recorrencias()
    recurrence_service.listar_recorrencias()
    assert leituras == ["supabase"]

    recurrence_service.criar_recorrencia({
        "descricao": "Internet",
        "valor": 100.0,
        "tipo": "Despesa",
        "categoria": "Utilidades",
        "forma_pagamento": "PIX",
        "vencimento": 10,
        "periodicidade": "Mensal",
        "dia_programado": 10,
        "data_inicio": "2026-10-10",
        "data_fim": None,
        "status_recorrencia": "Ativa",
    })
    recurrence_service.listar_recorrencias()

    assert leituras == ["supabase", "supabase"]


def test_fragment_de_dividas_reutiliza_cache_ao_interagir_com_expander(monkeypatch):
    leituras = []

    def carregar_dividas():
        leituras.append("supabase")
        return pd.DataFrame(columns=[
            "id", "pessoa", "descricao", "valor", "tipo", "status", "observacao",
        ])

    monkeypatch.setattr(
        debt_service.database,
        "carregar_dividas_informais",
        carregar_dividas,
    )

    def renderizar_sidebar():
        import pandas as pd
        import streamlit as st

        from components import mobile as mobile_component

        mobile_component._render_mobile_sidebar_actions(pd.DataFrame(), "OUTUBRO")
        st.button("Rerenderizar teste", key="rerenderizar_teste")

    app = AppTest.from_function(renderizar_sidebar).run()

    assert not app.exception
    assert leituras == ["supabase"]

    app.button("rerenderizar_teste").click().run()

    assert not app.exception
    assert leituras == ["supabase"]


def test_timeline_fragment_usa_frames_carregados_e_nao_consulta_servicos(monkeypatch):
    def falha_leitura(*_args, **_kwargs):
        pytest.fail("A interação visual da timeline não deve carregar dados.")

    monkeypatch.setattr(transaction_service, "carregar_dados", falha_leitura)
    monkeypatch.setattr(
        transaction_service,
        "carregar_historico_completo",
        falha_leitura,
    )

    def renderizar_timeline():
        import pandas as pd

        from components import mobile as mobile_ui
        from components import mobile_transactions as transaction_ui

        (
            _ano,
            _mes,
            status,
            tipo,
            categoria,
            pagamento,
            busca,
        ) = mobile_ui._render_filters()
        dados = pd.DataFrame([ {
            "id": 901,
            "descricao": "Conta de teste",
            "valor": 120.0,
            "tipo": "Despesa",
            "status": "Pendente",
            "categoria": "Utilidades",
            "forma_pagamento": "PIX",
            "mes": "OUTUBRO",
            "ano": 2026,
            "vencimento": 10,
            "criado_em": "2026-10-01T12:00:00",
            "data_liquidacao": None,
        }])
        transaction_ui.render_mobile_transaction_list(
            dados,
            "OUTUBRO",
            status_view=status,
            tipo_view=tipo,
            categoria_view=categoria,
            forma_pagamento_view=pagamento,
            busca=busca,
            ano=2026,
            df_historico=dados,
        )

    app = AppTest.from_function(renderizar_timeline).run()

    assert not app.exception
    assert any("Conta de teste" in expander.label for expander in app.expander)

    # Os controles ficam no expander externo; a Timeline recebe seus valores
    # e continua trabalhando apenas com os DataFrames já carregados.
    next(item for item in app.selectbox if item.label == "Categoria").select("Moradia").run()
    assert not app.exception
    next(item for item in app.text_input if item.label == "🔍 Buscar transação").set_value("mercado").run()
    assert not app.exception


def test_cache_de_dividas_e_invalidado_apos_insercao(monkeypatch):
    leituras = []

    def carregar_dividas():
        leituras.append("supabase")
        return pd.DataFrame(columns=["id", "status"])

    monkeypatch.setattr(
        debt_service.database,
        "carregar_dividas_informais",
        carregar_dividas,
    )
    monkeypatch.setattr(
        debt_service.database,
        "inserir_divida_informal",
        lambda _dados: None,
    )

    debt_service.carregar_dividas_informais()
    debt_service.carregar_dividas_informais()
    assert leituras == ["supabase"]

    debt_service.inserir_divida_informal([{
        "pessoa": "Ana",
        "descricao": "Empréstimo",
        "valor": 150.0,
        "tipo": "Eu devo",
        "status": "Pendente",
    }])
    debt_service.carregar_dividas_informais()

    assert leituras == ["supabase", "supabase"]


def test_detalhes_da_transacao_so_sao_renderizados_com_expander_aberto(monkeypatch):
    from components import mobile_transactions as transaction_ui

    eventos = []
    monkeypatch.setattr(
        transaction_ui,
        "_render_transaction_summary",
        lambda registro: eventos.append(("resumo", registro["id"])),
    )
    monkeypatch.setattr(
        transaction_ui,
        "_render_transaction_actions",
        lambda registro: eventos.append(("acoes", registro["id"])),
    )

    class ExpanderFake:
        def __init__(self, aberto):
            self.open = aberto

        def __enter__(self):
            eventos.append("enter")
            return self

        def __exit__(self, *_args):
            eventos.append("exit")
            return False

    registro = {"id": 901}
    transaction_ui._render_transaction_expander_content(
        ExpanderFake(False), registro
    )
    assert eventos == []

    transaction_ui._render_transaction_expander_content(
        ExpanderFake(True), registro
    )
    assert eventos == ["enter", ("resumo", 901), ("acoes", 901), "exit"]
