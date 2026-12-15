from contextlib import nullcontext

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

from components import mobile, mobile_debts
from components import mobile_actions, mobile_transactions
from components.mobile_helpers import valor_seguro
from utils.formatacao import formatar_valor_exibicao


def test_mobile_compose_recorrencias_uma_vez_na_ordem_aprovada(monkeypatch):
    eventos = []

    monkeypatch.setattr(mobile, "_render_select_style", lambda: None)
    monkeypatch.setattr(mobile, "_render_mobile_styles", lambda: None)
    monkeypatch.setattr(mobile, "_render_mobile_header", lambda: None)
    monkeypatch.setattr(
        mobile,
        "_render_filters",
        lambda: eventos.append("filtros") or (2026, "OUTUBRO", "Todos", "Todos", "Todas", "Todos", ""),
    )
    monkeypatch.setattr(
        mobile.recurrence_service,
        "sincronizar_recorrencias",
        lambda ano, mes: eventos.append(("sincronizar", ano, mes)),
    )
    monkeypatch.setattr(
        mobile,
        "carregar_dados",
        lambda mes, ano: eventos.append(("carregar", mes, ano))
        or pd.DataFrame(),
    )
    monkeypatch.setattr(
        mobile,
        "carregar_historico_completo",
        lambda: eventos.append("historico") or pd.DataFrame(),
    )
    monkeypatch.setattr(
        mobile,
        "_render_metrics",
        lambda _df: eventos.append("metricas"),
    )
    monkeypatch.setattr(
        mobile,
        "render_mobile_transaction_form",
        lambda ano, mes: eventos.append(("nova_transacao", ano, mes)),
    )
    monkeypatch.setattr(
        mobile,
        "render_mobile_recurrence_form",
        lambda: eventos.append("nova_recorrencia"),
    )
    monkeypatch.setattr(
        mobile,
        "render_mobile_transaction_list",
        lambda df, mes, status_view, tipo_view, **kwargs: eventos.append(
            ("transacoes", mes, status_view, tipo_view)
        ),
    )
    monkeypatch.setattr(
        mobile,
        "render_mobile_recurrence_list",
        lambda: eventos.append("recorrencias"),
    )
    # A sidebar é validada com os decorators reais em AppTest separado.
    monkeypatch.setattr(mobile, "_render_mobile_sidebar_actions", lambda *_args: None)
    monkeypatch.setattr(mobile.st, "divider", lambda: None)
    monkeypatch.setattr(mobile.st, "markdown", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(mobile.st, "container", lambda **_kwargs: nullcontext())
    monkeypatch.setattr(
        mobile.st,
        "radio",
        lambda *_args, **_kwargs: "Transações",
    )

    mobile.render_mobile()

    assert eventos == [
        "filtros",
        ("nova_transacao", 2026, "OUTUBRO"),
        ("sincronizar", 2026, "OUTUBRO"),
        ("carregar", "OUTUBRO", 2026),
        "metricas",
        "historico",
        ("transacoes", "OUTUBRO", "Todos", "Todos"),
    ]
    assert "nova_recorrencia" not in eventos
    assert "recorrencias" not in eventos
    assert sum(1 for evento in eventos if isinstance(evento, tuple) and evento[0] == "sincronizar") == 1


def test_sidebar_fragments_reais_renderizam_na_sidebar(monkeypatch):
    """Exercita a composição real ``with st.sidebar`` + ``st.fragment``.

    Os renderizadores internos são sondas sem I/O para verificar a fronteira
    de composição sem depender de Supabase.
    """
    def renderizar_acoes(_df, _mes):
        st.session_state["sonda_acoes"] = st.session_state.get("sonda_acoes", 0) + 1
        st.button("Sonda ações", key="sonda_acoes_botao")

    def renderizar_ferramentas():
        st.session_state["sonda_ferramentas"] = (
            st.session_state.get("sonda_ferramentas", 0) + 1
        )
        st.button("Sonda ferramentas", key="sonda_ferramentas_botao")

    def renderizar_dividas():
        st.session_state["sonda_dividas"] = st.session_state.get("sonda_dividas", 0) + 1
        st.button("Sonda dívidas", key="sonda_dividas_botao")

    monkeypatch.setattr(mobile, "render_mobile_transaction_actions", renderizar_acoes)
    monkeypatch.setattr(mobile, "render_mobile_tools", renderizar_ferramentas)
    monkeypatch.setattr(mobile, "render_mobile_debts", renderizar_dividas)

    def renderizar_sidebar():
        import pandas as pd

        from components import mobile as mobile_component

        mobile_component._render_mobile_sidebar_actions(pd.DataFrame(), "OUTUBRO")

    app = AppTest.from_function(renderizar_sidebar).run()

    assert not app.exception
    assert app.button("sonda_acoes_botao").label == "Sonda ações"
    assert app.button("sonda_ferramentas_botao").label == "Sonda ferramentas"
    assert app.button("sonda_dividas_botao").label == "Sonda dívidas"
    assert app.session_state["sonda_acoes"] == 1
    assert app.session_state["sonda_ferramentas"] == 1
    assert app.session_state["sonda_dividas"] == 1

    app.button("sonda_acoes_botao").click().run()

    assert not app.exception
    # AppTest executa o script inteiro em ``run()`` e não reproduz o rerun
    # parcial do navegador. O teste valida composição e interação sem erro;
    # o isolamento é garantido pelo contrato de st.fragment em produção.
    assert app.session_state["sonda_acoes"] == 2
    assert app.session_state["sonda_ferramentas"] == 2
    assert app.session_state["sonda_dividas"] == 2


def test_sidebar_fragments_reais_expoem_controles_mobile(monkeypatch):
    """Renderiza os componentes reais sem leitura externa de dívidas."""
    monkeypatch.setattr(
        mobile_debts,
        "carregar_dividas_informais",
        lambda: pd.DataFrame(),
    )

    def renderizar_sidebar():
        import pandas as pd

        from components import mobile as mobile_component

        mobile_component._render_mobile_sidebar_actions(pd.DataFrame(), "OUTUBRO")

    app = AppTest.from_function(renderizar_sidebar).run()

    assert not app.exception
    assert app.button("preparar_backup_mobile").label == "📦 Gerar backup"
    assert any(item.label == "💾 Salvar dívida" for item in app.button)
    assert {item.label for item in app.expander} >= {
        "✅ Dar baixa",
        "🗑️ Excluir registros",
        "⚙️ Ferramentas",
        "🤝 Dívidas informais",
    }


def test_fluxo_recorrencias_exibe_apenas_gestao_de_regras(monkeypatch):
    eventos = []

    monkeypatch.setattr(mobile, "_render_select_style", lambda: None)
    monkeypatch.setattr(mobile, "_render_mobile_styles", lambda: None)
    monkeypatch.setattr(mobile, "_render_mobile_header", lambda: None)
    monkeypatch.setattr(
        mobile,
        "_render_filters",
        lambda: (2026, "OUTUBRO", "Todos", "Todos", "Todas", "Todos", ""),
    )
    monkeypatch.setattr(
        mobile,
        "_carregar_dados_da_competencia",
        lambda ano, mes: pd.DataFrame(),
    )
    monkeypatch.setattr(mobile, "_render_metrics", lambda _df: None)
    monkeypatch.setattr(
        mobile,
        "render_mobile_transaction_form",
        lambda *_args: eventos.append("form_transacao"),
    )
    monkeypatch.setattr(
        mobile,
        "render_mobile_transaction_list",
        lambda *_args, **_kwargs: eventos.append("lista_transacoes"),
    )
    monkeypatch.setattr(
        mobile,
        "render_mobile_recurrence_form",
        lambda: eventos.append("form_recorrencia"),
    )
    monkeypatch.setattr(
        mobile,
        "render_mobile_recurrence_list",
        lambda: eventos.append("lista_recorrencias"),
    )
    monkeypatch.setattr(
        mobile,
        "_render_mobile_sidebar_actions",
        lambda *_args: None,
    )
    class ColunaFalsa:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr(
        mobile.st,
        "session_state",
        {"mobile_fluxo_ativo": "Recorrências"},
    )
    monkeypatch.setattr(
        mobile.st,
        "columns",
        lambda *_args, **_kwargs: (ColunaFalsa(), ColunaFalsa()),
    )
    monkeypatch.setattr(mobile.st, "button", lambda *_args, **_kwargs: False)
    monkeypatch.setattr(mobile.st, "divider", lambda: None)

    mobile.render_mobile()

    assert eventos == ["form_recorrencia", "lista_recorrencias"]


def test_abrir_mes_especifico_sincroniza_antes_de_carregar(monkeypatch):
    eventos = []

    def sincronizar(ano, mes):
        eventos.append(("sincronizar", ano, mes))

    def carregar(mes, ano):
        eventos.append(("carregar", mes, ano))
        return pd.DataFrame([{"descricao": "Internet", "mes": mes, "ano": ano}])

    monkeypatch.setattr(mobile.recurrence_service, "sincronizar_recorrencias", sincronizar)
    monkeypatch.setattr(mobile, "carregar_dados", carregar)

    dados = mobile._carregar_dados_da_competencia(2026, "OUTUBRO")

    assert eventos == [
        ("sincronizar", 2026, "OUTUBRO"),
        ("carregar", "OUTUBRO", 2026),
    ]
    assert dados.to_dict("records") == [
        {"descricao": "Internet", "mes": "OUTUBRO", "ano": 2026}
    ]


def test_trocar_mes_sincroniza_a_nova_competencia(monkeypatch):
    sincronizacoes = []
    carregamentos = []

    monkeypatch.setattr(
        mobile.recurrence_service,
        "sincronizar_recorrencias",
        lambda ano, mes: sincronizacoes.append((ano, mes)),
    )
    monkeypatch.setattr(
        mobile,
        "carregar_dados",
        lambda mes, ano: carregamentos.append((mes, ano)) or pd.DataFrame(),
    )

    mobile._carregar_dados_da_competencia(2026, "OUTUBRO")
    mobile._carregar_dados_da_competencia(2026, "NOVEMBRO")

    assert sincronizacoes == [(2026, "OUTUBRO"), (2026, "NOVEMBRO")]
    assert carregamentos == [("OUTUBRO", 2026), ("NOVEMBRO", 2026)]


def test_todos_nao_sincroniza_e_preserva_carregamento_existente(monkeypatch):
    sincronizacoes = []
    carregamentos = []

    monkeypatch.setattr(
        mobile.recurrence_service,
        "sincronizar_recorrencias",
        lambda ano, mes: sincronizacoes.append((ano, mes)),
    )
    monkeypatch.setattr(
        mobile,
        "carregar_dados",
        lambda mes, ano: carregamentos.append((mes, ano)) or pd.DataFrame(),
    )

    mobile._carregar_dados_da_competencia(2026, "TODOS")

    assert sincronizacoes == []
    assert carregamentos == [("TODOS", 2026)]


def test_selecione_nao_sincroniza_nem_carrega(monkeypatch):
    sincronizacoes = []
    carregamentos = []

    monkeypatch.setattr(
        mobile.recurrence_service,
        "sincronizar_recorrencias",
        lambda ano, mes: sincronizacoes.append((ano, mes)),
    )
    monkeypatch.setattr(
        mobile,
        "carregar_dados",
        lambda mes, ano: carregamentos.append((mes, ano)) or pd.DataFrame(),
    )

    dados = mobile._carregar_dados_da_competencia(2026, "Selecione")

    assert sincronizacoes == []
    assert carregamentos == []
    assert dados.empty


def test_ano_ou_mes_invalidos_nao_sincronizam(monkeypatch):
    sincronizacoes = []

    monkeypatch.setattr(mobile, "carregar_dados", lambda mes, ano: pd.DataFrame())
    monkeypatch.setattr(
        mobile.recurrence_service,
        "sincronizar_recorrencias",
        lambda ano, mes: sincronizacoes.append((ano, mes)),
    )

    mobile._carregar_dados_da_competencia(2099, "OUTUBRO")
    mobile._carregar_dados_da_competencia(2026, "MES_INVALIDO")

    assert sincronizacoes == []


def test_ocorrencia_materializada_aparece_no_carregamento(monkeypatch):
    ocorrencias = []

    def sincronizar(ano, mes):
        ocorrencias.append(
            {"descricao": "Internet", "mes": mes, "ano": ano}
        )

    monkeypatch.setattr(mobile.recurrence_service, "sincronizar_recorrencias", sincronizar)
    monkeypatch.setattr(
        mobile,
        "carregar_dados",
        lambda mes, ano: pd.DataFrame(
            registro for registro in ocorrencias
            if registro["mes"] == mes and registro["ano"] == ano
        ),
    )

    dados = mobile._carregar_dados_da_competencia(2026, "OUTUBRO")

    assert dados.to_dict("records") == [
        {"descricao": "Internet", "mes": "OUTUBRO", "ano": 2026}
    ]


def test_rerender_reutiliza_idempotencia_do_motor(monkeypatch):
    ocorrencias = set()
    sincronizacoes = []

    def sincronizar(ano, mes):
        sincronizacoes.append((ano, mes))
        ocorrencias.add((ano, mes))

    monkeypatch.setattr(mobile.recurrence_service, "sincronizar_recorrencias", sincronizar)
    monkeypatch.setattr(
        mobile,
        "carregar_dados",
        lambda mes, ano: pd.DataFrame(
            [{"mes": mes, "ano": ano}]
            if (ano, mes) in ocorrencias
            else []
        ),
    )

    primeira = mobile._carregar_dados_da_competencia(2026, "OUTUBRO")
    segunda = mobile._carregar_dados_da_competencia(2026, "OUTUBRO")

    assert len(sincronizacoes) == 2
    assert len(primeira) == 1
    assert len(segunda) == 1
    assert len(ocorrencias) == 1


def test_valor_nulo_e_zero_sao_distintos_na_apresentacao():
    assert formatar_valor_exibicao(None) == "Valor não informado"
    assert formatar_valor_exibicao(float("nan")) == "Valor não informado"
    assert formatar_valor_exibicao(0) == "R$ 0,00"
    assert valor_seguro(None) is None
    assert valor_seguro(0) == 0.0


def test_resumo_de_ocorrencia_nula_nao_executa_float_none(monkeypatch):
    exibicoes = []
    monkeypatch.setattr(
        mobile_transactions.st,
        "markdown",
        lambda conteudo, **_kwargs: exibicoes.append(conteudo),
    )

    mobile_transactions._render_transaction_summary(
        {
            "descricao": "Internet",
            "valor": None,
            "tipo": "Despesa",
            "status": "Pendente",
        }
    )

    assert "Valor não informado" in exibicoes[0]


def test_resumo_identifica_origem_recorrente_sem_marcar_transacao_comum(monkeypatch):
    exibicoes = []
    monkeypatch.setattr(
        mobile_transactions.st,
        "markdown",
        lambda conteudo, **_kwargs: exibicoes.append(conteudo),
    )

    mobile_transactions._render_transaction_summary(
        {
            "descricao": "Aluguel",
            "valor": 1200,
            "tipo": "Despesa",
            "status": "Pendente",
            "recorrencia_id": 42,
        }
    )
    mobile_transactions._render_transaction_summary(
        {
            "descricao": "Mercado",
            "valor": 286.40,
            "tipo": "Despesa",
            "status": "Pago",
            "recorrencia_id": None,
        }
    )

    assert "🔁 Recorrência" in exibicoes[0]
    assert "🔁 Recorrência" not in exibicoes[1]


def test_acoes_exibem_valor_nulo_sem_excecao():
    opcoes = mobile_actions._opcoes_registros(
        pd.DataFrame(
            [
                {
                    "id": 7,
                    "descricao": "Internet",
                    "valor": None,
                    "status": "Pendente",
                },
                {
                    "id": 8,
                    "descricao": "Taxa",
                    "valor": 0.0,
                    "status": "Pendente",
                },
            ]
        ),
        incluir_status=True,
    )

    assert any("Valor não informado" in label for label in opcoes)
    assert any("R$ 0,00" in label for label in opcoes)

def test_transaction_summary_renderiza_html_completo_sem_bloco_de_codigo(monkeypatch):
    capturado = {}
    monkeypatch.setattr(
        mobile_transactions.st,
        "markdown",
        lambda conteudo, **kwargs: capturado.update(
            conteudo=conteudo, kwargs=kwargs
        ),
    )

    mobile_transactions._render_transaction_summary({
        "id": 10,
        "descricao": "Produtos de limpeza",
        "categoria": "Mercado",
        "status": "Pago",
        "tipo": "Despesa",
        "valor": 90.0,
        "data_liquidacao": "2026-11-25",
        "data_transacao": "2026-11-25",
        "forma_pagamento": "PIX",
        "_timeline_date": pd.Timestamp("2026-11-25").date(),
    })

    html = capturado["conteudo"]
    assert html.lstrip().startswith('<div class="financeiro-pro-transaction-detail">')
    assert '<div class="financeiro-pro-transaction-side">' in html
    assert '<span class="financeiro-pro-status financeiro-pro-status-pago">' in html
    assert '</div>' in html
    assert capturado["kwargs"]["unsafe_allow_html"] is True
    assert not any(line.startswith("    <div") for line in html.splitlines())


def test_compra_no_credito_exibe_operacao_e_faturamento_sem_explicacao_tecnica(monkeypatch):
    capturado = {}
    monkeypatch.setattr(
        mobile_transactions.st,
        "markdown",
        lambda conteudo, **kwargs: capturado.update(
            conteudo=conteudo, kwargs=kwargs
        ),
    )

    mobile_transactions._render_transaction_summary({
        "id": 9011,
        "descricao": "99Food Adega da Pizza",
        "categoria": "Alimentação",
        "status": "Pago",
        "tipo": "Despesa",
        "valor": 55.64,
        "forma_pagamento": "Crédito",
        "parcela_atual": 1,
        "total_parcelas": 1,
        "data_transacao": "2026-10-03",
        "ano": 2026,
        "mes": "NOVEMBRO",
        "_timeline_date": pd.Timestamp("2026-11-05").date(),
        "_timeline_date_source": "regra_credito_dia_05",
        "_timeline_due_date": pd.Timestamp("2026-11-05").date(),
    })

    html = capturado["conteudo"]
    assert "Alimentação · 1/1x" in html
    assert "Operação 03/10/2026" in html
    assert "Faturamento 05/11/2026" in html
    assert "Crédito" in html
    assert "considerada paga" not in html
    assert "regra do dia 05" not in html
    assert "R$ 55,64" in html


def test_compra_no_credito_pendente_nao_repete_data_da_fatura_como_vencimento(monkeypatch):
    capturado = {}
    monkeypatch.setattr(
        mobile_transactions.st,
        "markdown",
        lambda conteudo, **kwargs: capturado.update(
            conteudo=conteudo, kwargs=kwargs
        ),
    )

    mobile_transactions._render_transaction_summary({
        "descricao": "Assinatura",
        "categoria": "Lazer & Presentes",
        "status": "Pendente",
        "tipo": "Despesa",
        "valor": 39.90,
        "forma_pagamento": "Crédito",
        "data_transacao": "2026-10-03",
        "ano": 2026,
        "mes": "NOVEMBRO",
        "_timeline_due_date": pd.Timestamp("2026-11-05").date(),
    })

    html = capturado["conteudo"]
    assert "Faturamento 05/11/2026" in html
    assert "Vence em" not in html

def test_data_de_faturamento_nao_usa_data_real_de_liquidacao():
    registro = {
        "mes": "NOVEMBRO",
        "ano": 2026,
        "_timeline_date": pd.Timestamp("2026-11-10").date(),
        "_timeline_date_source": "data_liquidacao",
        "_timeline_due_date": pd.Timestamp("2026-11-05").date(),
    }

    assert mobile_transactions._data_faturamento_credito(registro) == "05/11/2026"


def test_data_de_faturamento_sem_dia_definido_exibe_competencia():
    registro = {
        "mes": "NOVEMBRO",
        "ano": 2026,
        "_timeline_date": None,
        "_timeline_date_source": "data_liquidacao_ausente",
        "_timeline_due_date": None,
    }

    assert mobile_transactions._data_faturamento_credito(registro) == "11/2026"

def test_status_padrao_nova_transacao_por_forma_de_pagamento():
    assert mobile_transactions._opcoes_status_nova_transacao("Crédito") == [
        "Pendente"
    ]
    assert mobile_transactions._opcoes_status_nova_transacao("PIX") == [
        "Pago", "Pendente"
    ]
    assert mobile_transactions._opcoes_status_nova_transacao("Débito") == [
        "Pago", "Pendente"
    ]
    assert mobile_transactions._opcoes_status_nova_transacao("Dinheiro") == [
        "Pendente", "Pago"
    ]


def test_pagamento_legado_sem_data_liquidacao_nao_confunde_data_da_compra_com_pagamento(monkeypatch):
    capturado = {}
    monkeypatch.setattr(
        mobile_transactions.st,
        "markdown",
        lambda conteudo, **kwargs: capturado.update(
            conteudo=conteudo, kwargs=kwargs
        ),
    )

    mobile_transactions._render_transaction_summary({
        "id": 9010,
        "descricao": "Compra no crédito",
        "categoria": "Mercado",
        "status": "Pago",
        "tipo": "Despesa",
        "valor": 150.0,
        "forma_pagamento": "Crédito",
        "data_liquidacao": None,
        "data_transacao": "2026-10-15",
        "_timeline_date": None,
        "_timeline_date_source": "data_liquidacao_ausente",
    })

    html = capturado["conteudo"]
    assert "Liquidação não informada" not in html
    assert "Operação 15/10/2026" in html
    assert "Crédito" in html
    assert "Pago em 15/10/2026" not in html
    assert capturado["kwargs"]["unsafe_allow_html"] is True
