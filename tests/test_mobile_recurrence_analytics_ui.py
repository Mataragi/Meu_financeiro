from datetime import date

from streamlit.testing.v1 import AppTest

from components import mobile_recurrences as component
from utils.recorrencia import STATUS_RECORRENCIA_ATIVA


def _regra(
    identificador,
    descricao,
    tipo,
    valor,
    categoria,
    forma_pagamento="PIX",
):
    return {
        "id": identificador,
        "descricao": descricao,
        "valor": valor,
        "tipo": tipo,
        "categoria": categoria,
        "forma_pagamento": forma_pagamento,
        "dia_programado": 10,
        "data_inicio": "2026-01-01",
        "data_fim": None,
        "periodicidade": "Mensal",
        "status_recorrencia": STATUS_RECORRENCIA_ATIVA,
    }


def _render_painel_app(recorrencias):
    from datetime import date

    from components import mobile_recurrences

    mobile_recurrences._render_painel_analitico_recorrencias(
        recorrencias,
        date(2026, 10, 15),
    )


def _app_painel(recorrencias):
    return AppTest.from_function(
        _render_painel_app,
        args=(recorrencias,),
    ).run()


def _render_painel_com_filtros_app(recorrencias):
    from datetime import date
    import streamlit as st

    from components import mobile_recurrences as component

    opcoes_tipo, opcoes_categoria, opcoes_pagamento = (
        component._opcoes_filtros_analiticos(recorrencias)
    )
    with st.expander("Filtros da análise", expanded=False):
        tipo = st.selectbox("Tipo", opcoes_tipo, key="tipo_teste")
        categoria = st.selectbox("Categoria", opcoes_categoria, key="categoria_teste")
        pagamento = st.selectbox(
            "Forma de pagamento",
            opcoes_pagamento,
            key="pagamento_teste",
        )
    filtradas = component._filtrar_recorrencias_analiticas(
        recorrencias,
        tipo,
        categoria,
        pagamento,
    )
    component._render_painel_analitico_recorrencias(
        filtradas,
        date(2026, 10, 15),
    )


def test_filtro_categoria_atualiza_total_e_grafico():
    regras = [
        _regra(1, "Aluguel", "Despesa", 1500.0, "Moradia"),
        _regra(2, "Internet", "Despesa", 120.0, "Utilidades"),
    ]
    app = AppTest.from_function(
        _render_painel_com_filtros_app,
        args=(regras,),
    ).run()

    assert not app.exception
    assert len(app.get("vega_lite_chart")) == 1
    app.selectbox(key="categoria_teste").select("Moradia").run()

    assert not app.exception
    assert app.metric[0].value == "R$ 1.500,00"
    assert len(app.get("vega_lite_chart")) == 1


def test_filtro_tipo_atualiza_resumo_e_distribuicao():
    regras = [
        _regra(1, "Aluguel", "Despesa", 1500.0, "Moradia"),
        _regra(2, "Salário", "Receita", 5000.0, "Salário"),
    ]
    app = AppTest.from_function(
        _render_painel_com_filtros_app,
        args=(regras,),
    ).run()

    app.selectbox(key="tipo_teste").select("Receita").run()

    assert not app.exception
    assert len(app.get("vega_lite_chart")) == 0
    assert len(app.metric) == 0
    assert any("R$ 5.000,00" in item.value for item in app.markdown)


def test_filtro_pagamento_atualiza_distribuicao():
    regras = [
        _regra(1, "Aluguel", "Despesa", 1500.0, "Moradia", "PIX"),
        _regra(2, "Internet", "Despesa", 120.0, "Utilidades", "Débito"),
    ]
    app = AppTest.from_function(
        _render_painel_com_filtros_app,
        args=(regras,),
    ).run()

    app.selectbox(key="pagamento_teste").select("Débito").run()

    assert not app.exception
    assert app.metric[0].value == "R$ 120,00"
    assert len(app.get("vega_lite_chart")) == 1


def test_painel_mensal_renderiza_resumo_compacto_e_um_grafico():
    recorrencias = [
        _regra(1, "Internet", "Despesa", 120.0, "Utilidades"),
        _regra(2, "Energia", "Despesa", None, "Utilidades", "Débito"),
        _regra(3, "Salário", "Receita", 500.0, "Salário"),
    ]

    app = _app_painel(recorrencias)

    assert not app.exception
    assert len(app.metric) == 1
    assert len(app.get("vega_lite_chart")) == 1
    assert len(app.dataframe) == 0
    assert len(app.number_input) == 0
    assert any("Compromisso do mês" in item.value for item in app.markdown)
    assert any("Despesas por categoria" in item.value for item in app.markdown)
    assert any("Receitas" in item.value for item in app.caption)
    assert any("Saldo previsto" in item.value for item in app.caption)
    assert any(
        "Existem ocorrências sem valor" in item.value
        for item in app.warning
    )


def test_filtros_analiticos_afetam_o_universo_sem_filtrar_por_status():
    regras = [
        _regra(1, "Aluguel", "Despesa", 1500.0, "Moradia", "PIX"),
        _regra(2, "Internet", "Despesa", 120.0, "Utilidades", "Débito"),
        _regra(3, "Salário", "Receita", 5000.0, "Salário", "PIX"),
    ]
    regras[1]["status_recorrencia"] = "Pausada"

    filtradas = component._filtrar_recorrencias_analiticas(
        regras,
        tipo_filtro="Despesa",
        categoria_filtro="Utilidades",
        forma_pagamento_filtro="Débito",
    )

    assert [regra["id"] for regra in filtradas] == [2]
    assert filtradas[0]["status_recorrencia"] == "Pausada"


def test_opcoes_analiticas_preservam_categorias_e_pagamentos_historicos():
    regras = [
        _regra(1, "Conta", "Despesa", 100.0, "Categoria antiga", "Cartão legado"),
    ]

    tipos, categorias, pagamentos = component._opcoes_filtros_analiticos(regras)

    assert tipos == ["Todos", "Receita", "Despesa"]
    assert "Categoria antiga" in categorias
    assert "Cartão legado" in pagamentos


def test_status_e_busca_administrativos_nao_alteram_agregados(monkeypatch):
    from contextlib import nullcontext

    chamadas = []
    regras = [
        _regra(1, "Internet casa", "Despesa", 120.0, "Utilidades"),
        _regra(2, "Internet antiga", "Despesa", 90.0, "Utilidades"),
    ]
    regras[1]["status_recorrencia"] = "Pausada"
    analises = []
    cards = []

    monkeypatch.setattr(
        component.recurrence_service,
        "listar_recorrencias",
        lambda: chamadas.append("consulta") or regras,
    )
    monkeypatch.setattr(
        component,
        "_data_referencia_local_aplicacao",
        lambda: date(2026, 10, 15),
    )
    monkeypatch.setattr(
        component,
        "_render_painel_analitico_recorrencias",
        lambda recebidas, _referencia: analises.append(recebidas),
    )
    monkeypatch.setattr(component.st, "markdown", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(component.st, "divider", lambda: None)
    monkeypatch.setattr(component.st, "expander", lambda *_args, **_kwargs: nullcontext())
    monkeypatch.setattr(
        component.st,
        "selectbox",
        lambda rotulo, *_args, **_kwargs: (
            "Todas"
            if rotulo in {"Categoria", "Forma de pagamento"}
            else "Pausadas"
            if rotulo == "Filtrar status"
            else "Todos"
        ),
    )
    monkeypatch.setattr(
        component.st,
        "text_input",
        lambda *_args, **_kwargs: "internet",
    )
    monkeypatch.setattr(component.st, "info", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        component,
        "_render_recorrencia_card",
        lambda registro: cards.append(registro),
    )

    component.render_mobile_recurrence_list.__wrapped__()

    assert chamadas == ["consulta"]
    assert analises == [regras]
    assert [registro["id"] for registro in cards] == [2]
