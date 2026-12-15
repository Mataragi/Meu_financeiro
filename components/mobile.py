from datetime import date

import pandas as pd
import streamlit as st

from components.mobile_actions import render_mobile_transaction_actions
from components.mobile_constants import (
    ANOS,
    CATEGORIA_VIEW,
    FORMA_PAGAMENTO_VIEW,
    MESES,
    STATUS_VIEW,
    TIPO_VIEW,
)
from components.mobile_debts import render_mobile_debts
from components.mobile_helpers import calcular_metricas
from components.mobile_recurrences import (
    render_mobile_recurrence_form,
    render_mobile_recurrence_list,
)
from components.mobile_tools import render_mobile_tools
from components.mobile_transactions import (
    render_mobile_transaction_form,
    render_mobile_transaction_list,
)
from services import recurrence_service
from services.performance import medir_execucao, medir_interacao
from services.logging_config import obter_logger, registrar_falha_segura
from services.disponibilidade_service import (
    carregar_saldo_inicial,
    salvar_saldo_inicial,
)
from services.financial_service import (
    calcular_posicao_configurada,
    referencia_da_competencia,
)
from services.transaction_service import (
    MESES_ORDEM,
    carregar_dados,
    carregar_historico_completo,
)
from utils.formatacao import formatar_real


LOGGER = obter_logger(__name__)


@medir_execucao("ui.render_select_style")
def _render_select_style():
    st.markdown(
        """
        <style>
        div[data-baseweb="select"] input {
            caret-color: transparent;
            color: transparent !important;
            text-shadow: 0 0 0 white;
        }

        div[data-baseweb="select"] input:focus {
            outline: none !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.components.v1.html(
        """
        <script>
        (() => {
            const parentDocument = window.parent.document;

            const bloquearTeclado = () => {
                parentDocument
                    .querySelectorAll('div[data-baseweb="select"] input')
                    .forEach((input) => {
                        input.setAttribute('readonly', 'readonly');
                        input.setAttribute('inputmode', 'none');
                        input.style.pointerEvents = 'none';

                        if (input.parentElement) {
                            input.parentElement.style.pointerEvents = 'auto';
                        }
                    });
            };

            bloquearTeclado();

            const observer = new MutationObserver(bloquearTeclado);
            observer.observe(parentDocument.body, {
                childList: true,
                subtree: true,
            });
        })();
        </script>
        """,
        height=0,
    )


def _render_mobile_header():
    st.markdown(
        """
        <div class="financeiro-pro-header">
            <div class="financeiro-pro-logo">💰</div>
            <div>
                <div class="financeiro-pro-eyebrow">CONTROLE FINANCEIRO</div>
                <div class="financeiro-pro-title">Financeiro Pro</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


@medir_execucao("ui.render_mobile_styles")
def _render_mobile_styles():
    st.markdown(
        """
        <style>
        .financeiro-pro-header {
            align-items: center;
            background: linear-gradient(135deg, #12372a 0%, #1f6b4d 100%);
            border-radius: 20px;
            color: #f6fff9;
            display: flex;
            gap: 12px;
            margin: 0 0 18px;
            padding: 18px 20px;
        }

        .financeiro-pro-logo {
            align-items: center;
            background: rgba(255, 255, 255, 0.16);
            border-radius: 14px;
            display: flex;
            font-size: 25px;
            height: 48px;
            justify-content: center;
            width: 48px;
        }

        .financeiro-pro-eyebrow {
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.12em;
            opacity: 0.72;
        }

        .financeiro-pro-title {
            font-size: 1.45rem;
            font-weight: 750;
            line-height: 1.15;
        }

        .financeiro-pro-metric-heading {
            color: #9aa7a0;
            font-size: 0.68rem;
            font-weight: 750;
            letter-spacing: 0.09em;
            margin: 0 0 7px;
        }

        .financeiro-pro-metrics {
            display: grid;
            gap: 10px;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            margin: 4px 0 18px;
        }

        .financeiro-pro-metrics-2 {
            grid-template-columns: repeat(2, minmax(0, 1fr));
        }

        .financeiro-pro-card {
            background: #ffffff;
            border: 1px solid #e6ece8;
            border-radius: 16px;
            box-shadow: 0 4px 14px rgba(18, 55, 42, 0.06);
            min-width: 0;
            padding: 14px 12px;
        }

        .financeiro-pro-card-label {
            color: #66736d;
            font-size: 0.76rem;
            font-weight: 650;
            margin-bottom: 7px;
        }

        .financeiro-pro-card-value {
            color: #17382a;
            font-size: clamp(0.9rem, 3.7vw, 1.12rem);
            font-weight: 750;
            overflow-wrap: anywhere;
        }

        .financeiro-pro-card-pago {
            background: #edf8f1;
            border-color: #c9e8d4;
        }

        .financeiro-pro-card-pago .financeiro-pro-card-value {
            color: #1d7446;
        }

        .financeiro-pro-card-pendente {
            background: #fff7e8;
            border-color: #f0ddb5;
        }

        .financeiro-pro-card-pendente .financeiro-pro-card-value {
            color: #9a6a1b;
        }

        .financeiro-pro-card-saldo-positivo {
            background: #edf8f1;
            border-color: #c9e8d4;
        }

        .financeiro-pro-card-saldo-positivo .financeiro-pro-card-value {
            color: #1d7446;
        }

        .financeiro-pro-card-saldo-negativo {
            background: #fff0f0;
            border-color: #efc8c8;
        }

        .financeiro-pro-card-saldo-negativo .financeiro-pro-card-value {
            color: #b04a45;
        }

        .financeiro-pro-transactions-title {
            color: #17382a;
            font-size: 1.2rem;
            font-weight: 750;
            margin: 8px 0 4px;
        }

        /* A navegação usa o layout nativo do Streamlit, sem sobrescrever
           a estrutura interna dos radios e causar sobreposição de rótulos. */

        .financeiro-pro-transaction-search {
            margin-bottom: 12px;
        }

        .financeiro-pro-transaction-detail {
            align-items: flex-start;
            background: #fbfdfc;
            border: 1px solid #e6ece8;
            border-radius: 14px;
            display: flex;
            gap: 12px;
            margin: 8px 0 12px;
            padding: 12px;
        }

        .financeiro-pro-transaction-icon {
            align-items: center;
            background: #e8f3ed;
            border-radius: 12px;
            display: flex;
            flex: 0 0 40px;
            font-size: 20px;
            height: 40px;
            justify-content: center;
        }

        .financeiro-pro-transaction-main {
            flex: 1;
            min-width: 0;
        }

        .financeiro-pro-transaction-description {
            color: #17382a;
            font-size: 1rem;
            font-weight: 700;
            line-height: 1.25;
            overflow-wrap: anywhere;
        }

        .financeiro-pro-transaction-meta {
            color: #66736d;
            font-size: 0.78rem;
            line-height: 1.35;
            margin-top: 4px;
        }

        .financeiro-pro-transaction-side {
            align-items: flex-end;
            display: flex;
            flex-direction: column;
            gap: 6px;
            text-align: right;
        }

        .financeiro-pro-status {
            border-radius: 999px;
            font-size: 0.68rem;
            font-weight: 700;
            padding: 4px 8px;
            white-space: nowrap;
        }

        .financeiro-pro-status-pago {
            background: #e2f4e9;
            color: #1d7446;
        }

        .financeiro-pro-status-pendente {
            background: #fff1d9;
            color: #996313;
        }

        .financeiro-pro-transaction-value {
            font-size: 0.95rem;
            font-weight: 750;
            white-space: nowrap;
        }

        .financeiro-pro-action-label,
        .financeiro-pro-actions-title {
            color: #66736d;
            font-size: 0.76rem;
            font-weight: 750;
            letter-spacing: 0.04em;
            margin: 10px 0 6px;
            text-transform: uppercase;
        }

        .financeiro-pro-value-receita {
            color: #1d7446;
        }

        .financeiro-pro-value-despesa {
            color: #b04a45;
        }

        @media (max-width: 640px) {
            .financeiro-pro-header {
                border-radius: 16px;
                padding: 15px 16px;
            }

            .financeiro-pro-title {
                font-size: 1.25rem;
            }

            .financeiro-pro-metrics {
                gap: 7px;
            }

            .financeiro-pro-card {
                border-radius: 13px;
                padding: 11px 9px;
            }

            .financeiro-pro-transaction-detail {
                gap: 9px;
                padding: 10px;
            }

            .financeiro-pro-transaction-side {
                gap: 4px;
            }

            .financeiro-pro-transaction-value {
                font-size: 0.84rem;
            }

            /* Mantém os filtros em colunas no celular, sem empilhamento automático. */
            div[data-testid="stHorizontalBlock"] {
                flex-wrap: nowrap !important;
                align-items: flex-end;
                gap: 0.5rem !important;
            }

            div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
                min-width: 0 !important;
                flex: 1 1 0% !important;
            }

            div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] label {
                font-size: 0.72rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


@medir_execucao("ui.render_filters")
def _render_filters():
    if "mes_mobile" not in st.session_state:
        mes_atual = MESES_ORDEM[date.today().month - 1]
        st.session_state.mes_mobile = mes_atual

    # Migra a opção antiga sem quebrar uma sessão que ficou aberta no app.
    if st.session_state.get("modo_timeline_mobile") == "Timeline":
        st.session_state["modo_timeline_mobile"] = "Todos"

    fluxo_ativo = st.session_state.get("mobile_fluxo_ativo", "Transações")
    categoria = "Todas"
    forma_pagamento = "Todos"
    busca = ""

    with st.expander("🔎 Filtro", expanded=False):
        col_ano, col_mes, col_status = st.columns(3, gap="small")
        with col_ano:
            ano = st.selectbox("Ano", ANOS, key="ano_mobile")
        with col_mes:
            mes = st.selectbox(
                "📅 Mês",
                MESES,
                index=MESES.index(st.session_state.mes_mobile),
                key="mes_mobile",
            )
        with col_status:
            status = st.selectbox(
                "Status",
                STATUS_VIEW,
                key="modo_timeline_mobile",
            )

        if fluxo_ativo == "Transações":
            tipo = st.selectbox(
                "Tipo de transação",
                TIPO_VIEW,
                key="tipo_view_mobile",
                help="Mostra somente receitas ou somente despesas na lista de transações.",
            )
            col_categoria, col_pagamento = st.columns(2, gap="small")
            with col_categoria:
                categoria = st.selectbox(
                    "Categoria",
                    CATEGORIA_VIEW,
                    key="categoria_view_mobile",
                )
            with col_pagamento:
                forma_pagamento = st.selectbox(
                    "Forma de pagamento",
                    FORMA_PAGAMENTO_VIEW,
                    key="forma_pagamento_view_mobile",
                )
            busca = st.text_input(
                "🔍 Buscar transação",
                placeholder="Ex: carro, mercado...",
                key="busca_transacao_mobile",
            ).strip()
        else:
            tipo = None

    return ano, mes, status, tipo, categoria, forma_pagamento, busca


def _render_metric_cards(titulo, cards):
    """Renderiza cartões no padrão visual mobile."""
    quantidade_colunas = 2 if len(cards) == 2 else 3
    cards_html = "".join(
        f'<div class="financeiro-pro-card financeiro-pro-card-{card_class}">'
        f'<div class="financeiro-pro-card-label">{label}</div>'
        f'<div class="financeiro-pro-card-value">{value}</div>'
        "</div>"
        for label, value, card_class in cards
    )
    st.markdown(
        f'<div class="financeiro-pro-metric-heading">{titulo}</div>'
        f'<div class="financeiro-pro-metrics financeiro-pro-metrics-{quantidade_colunas}">{cards_html}</div>',
        unsafe_allow_html=True,
    )


def _render_saldo_inicial_config(saldo_inicial):
    """Permite configurar a abertura sem inventar ou assumir um valor."""
    configurado = saldo_inicial is not None
    titulo = "⚙️ Ajustar saldo inicial" if configurado else "⚙️ Configurar saldo inicial"
    valor_atual = float(saldo_inicial.valor) if configurado else None
    data_atual = saldo_inicial.data_base if configurado else date.today()

    with st.expander(titulo, expanded=not configurado):
        if configurado:
            st.warning(
                "Alterar o saldo inicial ou a data-base recalcula os indicadores "
                "financeiros. Os lançamentos não são modificados."
            )
        st.caption(
            "Informe o total disponível nas contas e carteiras que entram no "
            "controle atual do Financeiro Pro. O valor é consolidado, não separado "
            "por conta; não some investimentos/corretora que ainda não fazem parte "
            "do módulo patrimonial. Use o saldo existente no início da data-base, "
            "antes das movimentações daquele dia. O fechamento do dia anterior "
            "corresponde à abertura de hoje."
        )
        with st.form("saldo_inicial_mobile_form"):
            valor = st.number_input(
                "Saldo inicial (R$)",
                value=valor_atual,
                step=100.0,
                format="%.2f",
                placeholder="Digite o saldo real",
                help="Pode ser negativo. Não use uma estimativa nem a soma dos lançamentos.",
            )
            data_base = st.date_input(
                "Data-base",
                value=data_atual,
                help="A data-base representa o início do dia selecionado.",
                format="DD/MM/YYYY",
            )
            salvar = st.form_submit_button(
                "Salvar saldo inicial",
                use_container_width=True,
                type="primary",
            )

        if salvar:
            if valor is None:
                st.error("Informe o saldo real antes de salvar.")
                return
            try:
                salvar_saldo_inicial(valor, data_base)
            except ValueError as exc:
                st.error(f"Não foi possível salvar o saldo inicial: {exc}")
            except Exception as exc:
                registrar_falha_segura(
                    LOGGER,
                    "Falha ao salvar saldo inicial no Financeiro Pro.",
                    exc,
                )
                st.error(
                    "Não foi possível salvar a configuração. Verifique a conexão e tente novamente."
                )
            else:
                st.success("Saldo inicial salvo com sucesso.")
                st.rerun()


def _texto_detalhamento(valor, padrao=""):
    """Converte campos opcionais em texto sem expor NaN/NaT na interface."""
    if valor is None:
        return padrao
    try:
        if pd.isna(valor):
            return padrao
    except (TypeError, ValueError):
        pass
    texto = str(valor).strip()
    return texto or padrao


def _formatar_competencia_detalhamento(valor):
    if isinstance(valor, date):
        return valor.strftime("%m/%Y")
    return _texto_detalhamento(valor, "Competência não informada")


def _render_secao_detalhamento(titulo, total, itens, vazio):
    st.markdown(f"**{titulo}**")
    st.caption(f"Total: {formatar_real(total)}")
    if not itens:
        st.caption(vazio)
        return

    for descricao, complemento, valor in itens:
        coluna_descricao, coluna_valor = st.columns(
            [3, 1],
            vertical_alignment="center",
        )
        with coluna_descricao:
            # st.text mantém descrições cadastradas pelo usuário como texto puro.
            st.text(descricao)
            if complemento:
                st.caption(complemento)
        with coluna_valor:
            st.write(
                "Valor não informado"
                if valor is None
                else formatar_real(valor)
            )


def _render_detalhamento_saldo_projetado(posicao, expanded=False):
    """Apresenta a composição já calculada, sem repetir regras financeiras."""
    with st.expander("Detalhamento do saldo projetado", expanded=expanded):
        st.markdown("**Saldo disponível**")
        st.write(formatar_real(posicao.saldo_disponivel))
        st.divider()

        pendencias = getattr(posicao, "pendencias", pd.DataFrame())
        if not isinstance(pendencias, pd.DataFrame):
            pendencias = pd.DataFrame()

        def _itens_pendentes(tipo):
            if pendencias.empty or "tipo" not in pendencias.columns:
                return []
            itens = []
            for registro in pendencias.loc[
                pendencias["tipo"] == tipo
            ].to_dict("records"):
                descricao = _texto_detalhamento(
                    registro.get("descricao"),
                    "Lançamento sem descrição",
                )
                complemento = [
                    _texto_detalhamento(registro.get("categoria")),
                    _texto_detalhamento(registro.get("competencia_referencia")),
                    _texto_detalhamento(registro.get("forma_pagamento")),
                ]
                itens.append((
                    descricao,
                    " · ".join(parte for parte in complemento if parte),
                    registro.get("valor_calculado", registro.get("valor")),
                ))
            return itens

        _render_secao_detalhamento(
            "Receitas pendentes",
            getattr(posicao, "receitas_previstas", 0),
            _itens_pendentes("Receita"),
            "Nenhuma receita pendente na referência.",
        )
        st.divider()
        _render_secao_detalhamento(
            "Despesas pendentes",
            getattr(posicao, "despesas_previstas", 0),
            _itens_pendentes("Despesa"),
            "Nenhuma despesa pendente na referência.",
        )
        st.divider()

        recorrencias = getattr(
            posicao,
            "detalhes_recorrencias_previstas",
            (),
        )

        def _itens_recorrentes(tipo):
            itens = []
            for ocorrencia in recorrencias:
                if getattr(ocorrencia, "tipo", None) != tipo:
                    continue
                descricao = _texto_detalhamento(
                    getattr(ocorrencia, "descricao", None),
                    "Recorrência sem descrição",
                )
                data_programada = getattr(ocorrencia, "data_programada", None)
                data_texto = (
                    data_programada.strftime("%d/%m/%Y")
                    if isinstance(data_programada, date)
                    else "Data programada não informada"
                )
                competencia = _formatar_competencia_detalhamento(
                    getattr(ocorrencia, "competencia_financeira", None)
                )
                categoria = _texto_detalhamento(
                    getattr(ocorrencia, "categoria", None)
                )
                forma_pagamento = _texto_detalhamento(
                    getattr(ocorrencia, "forma_pagamento", None)
                )
                complemento = [
                    f"Programada em {data_texto}",
                    f"Competência financeira {competencia}",
                    categoria,
                    forma_pagamento,
                ]
                itens.append((
                    descricao,
                    " · ".join(parte for parte in complemento if parte),
                    getattr(ocorrencia, "valor", None),
                ))
            return itens

        _render_secao_detalhamento(
            "Receitas recorrentes previstas",
            getattr(posicao, "receitas_recorrentes_previstas", 0),
            _itens_recorrentes("Receita"),
            "Nenhuma receita recorrente adicional prevista.",
        )
        st.divider()
        _render_secao_detalhamento(
            "Despesas recorrentes previstas",
            getattr(posicao, "despesas_recorrentes_previstas", 0),
            _itens_recorrentes("Despesa"),
            "Nenhuma despesa recorrente adicional prevista.",
        )
        st.divider()
        st.markdown("**Saldo projetado**")
        st.write(formatar_real(posicao.saldo_projetado))


@medir_execucao("ui.metricas")
def _render_metrics(df_base):
    """Mostra os quatro indicadores financeiros principais."""
    pagos, pendentes, _saldo_mensal = calcular_metricas(df_base)
    _render_metric_cards(
        "RESUMO DO MÊS",
        (
            ("Pago", formatar_real(pagos), "pago"),
            ("Pendente", formatar_real(pendentes), "pendente"),
        ),
    )

    # A posição é calculada com o histórico completo e regras recorrentes,
    # independentemente dos filtros da Timeline.
    saldo_inicial = carregar_saldo_inicial()
    ano = st.session_state.get("ano_mobile")
    mes = st.session_state.get("mes_mobile")
    posicao = None
    erro_referencia = None
    if saldo_inicial is not None and (_competencia_mobile_valida(ano, mes) or mes == "TODOS"):
        try:
            posicao = calcular_posicao_configurada(
                referencia_da_competencia(ano, mes)
            )
        except ValueError as exc:
            erro_referencia = str(exc)

    if erro_referencia:
        cards_posicao = (
            ("Saldo disponível", "—", "saldo"),
            ("Saldo projetado", "—", "saldo"),
        )
        _render_metric_cards("POSIÇÃO FINANCEIRA", cards_posicao)
        st.warning(
            f"Não é possível calcular a posição nesta referência: {erro_referencia} "
            "Selecione uma competência igual ou posterior à data-base."
        )
    elif posicao is None:
        cards_posicao = (
            ("Saldo disponível", "—", "saldo"),
            ("Saldo projetado", "—", "saldo"),
        )
        _render_metric_cards("POSIÇÃO FINANCEIRA", cards_posicao)
        st.info("A posição financeira depende do cadastro do saldo inicial.")
    else:
        saldo_class = "positivo" if posicao.saldo_disponivel >= 0 else "negativo"
        projetado_class = "positivo" if posicao.saldo_projetado >= 0 else "negativo"
        cards_posicao = (
            ("Saldo disponível", formatar_real(posicao.saldo_disponivel), f"saldo {saldo_class}"),
            ("Saldo projetado", formatar_real(posicao.saldo_projetado), f"saldo {projetado_class}"),
        )
        _render_metric_cards("POSIÇÃO FINANCEIRA", cards_posicao)

        ocorrencias_sem_valor = getattr(
            posicao,
            "ocorrencias_recorrentes_sem_valor",
            0,
        )
        if ocorrencias_sem_valor:
            st.caption(
                "Projeção parcial: "
                f"{ocorrencias_sem_valor} ocorrência(s) recorrente(s) "
                "ativa(s) sem valor informado não entram na soma."
            )

        saldo_abertura = getattr(posicao, "saldo_abertura_competencia", None)
        movimentacao_mes = getattr(posicao, "movimentacao_liquidada_competencia", None)
        inicio_periodo = getattr(posicao, "data_inicio_periodo_competencia", None)
        primeira_competencia = getattr(posicao, "primeira_competencia_controlada", False)
        if saldo_abertura is not None and movimentacao_mes is not None:
            origem = (
                f"Saldo inicial do controle ({inicio_periodo:%d/%m/%Y})"
                if primeira_competencia and inicio_periodo
                else "Saldo transportado do mês anterior"
            )
            st.caption(
                f"{origem}: {formatar_real(saldo_abertura)} · "
                f"Movimentação liquidada no período: {formatar_real(movimentacao_mes)}"
            )

        _render_detalhamento_saldo_projetado(posicao)

    _render_saldo_inicial_config(saldo_inicial)


def _competencia_mobile_valida(ano, mes):
    return ano in ANOS and mes in MESES_ORDEM


@medir_execucao("app.carregar_competencia")
def _carregar_dados_da_competencia(ano, mes):
    if _competencia_mobile_valida(ano, mes):
        recurrence_service.sincronizar_recorrencias(ano, mes)

    if mes == "Selecione" or mes not in MESES:
        return pd.DataFrame()

    return carregar_dados(mes, ano)


@st.fragment
@medir_interacao("sidebar_acoes_transacoes")
@medir_execucao("ui.sidebar_acoes_transacoes")
def _render_mobile_transaction_actions_fragment(df_base, mes):
    """Isola ações de transações dos demais controles da barra lateral."""
    st.markdown("## ⚙️ Ações")
    render_mobile_transaction_actions(df_base, mes)


@st.fragment
@medir_interacao("sidebar_ferramentas")
@medir_execucao("ui.sidebar_ferramentas")
def _render_mobile_tools_fragment():
    """Mantém backup/restauração fora das interações de transações."""
    render_mobile_tools()


@st.fragment
@medir_interacao("sidebar_dividas")
@medir_execucao("ui.sidebar_dividas")
def _render_mobile_debts_fragment():
    """Mantém a leitura de dívidas fora dos outros fragmentos da barra."""
    with st.expander("🤝 Dívidas informais"):
        render_mobile_debts()


def _render_mobile_sidebar_actions(df_base, mes):
    """Compõe fragmentos independentes para os controles da barra lateral.

    Expanders, seleções e formulários da barra não precisam recarregar a
    competência, sincronizar recorrências ou recalcular os indicadores. As
    operações que persistem dados mantêm seus ``st.rerun()`` explícitos e,
    portanto, continuam atualizando a aplicação inteira após o sucesso.
    """
    # Fragments não podem abrir a sidebar: o contexto precisa ser criado
    # pelo chamador para que os widgets permaneçam no corpo de cada fragment.
    with st.sidebar:
        _render_mobile_transaction_actions_fragment(df_base, mes)
        _render_mobile_tools_fragment()
        _render_mobile_debts_fragment()


@medir_interacao("rerun_completo")
@medir_execucao("app.rerun_completo")
def render_mobile():
    _render_select_style()
    _render_mobile_styles()

    # Os placeholders preservam a ordem visual aprovada sem antecipar
    # a leitura dos filtros em relação ao formulário e à listagem.
    metrics_placeholder = st.empty()

    _render_mobile_header()

    if "mobile_fluxo_ativo" not in st.session_state:
        st.session_state["mobile_fluxo_ativo"] = "Transações"

    col_transacoes, col_recorrencias = st.columns(2, gap="small")
    with col_transacoes:
        if st.button(
            "☷  Transações",
            key="mobile_btn_transacoes",
            use_container_width=True,
            type=(
                "primary"
                if st.session_state["mobile_fluxo_ativo"] == "Transações"
                else "secondary"
            ),
        ):
            st.session_state["mobile_fluxo_ativo"] = "Transações"
            st.rerun()

    with col_recorrencias:
        if st.button(
            "🔄  Recorrências",
            key="mobile_btn_recorrencias",
            use_container_width=True,
            type=(
                "primary"
                if st.session_state["mobile_fluxo_ativo"] == "Recorrências"
                else "secondary"
            ),
        ):
            st.session_state["mobile_fluxo_ativo"] = "Recorrências"
            st.rerun()

    fluxo_ativo = st.session_state["mobile_fluxo_ativo"]
    form_placeholder = st.empty()
    filtros_placeholder = st.empty()
    with filtros_placeholder.container():
        (
            ano,
            mes,
            status_view,
            tipo_view,
            categoria_view,
            forma_pagamento_view,
            busca_view,
        ) = _render_filters()

    if fluxo_ativo == "Transações":
        with form_placeholder.container():
            render_mobile_transaction_form(ano, mes)
    else:
        with form_placeholder.container():
            render_mobile_recurrence_form()

    df_base = _carregar_dados_da_competencia(ano, mes)
    with metrics_placeholder.container():
        _render_metrics(df_base)

    st.divider()

    if fluxo_ativo == "Transações":
        df_historico = carregar_historico_completo()
        render_mobile_transaction_list(
            df_base,
            mes,
            status_view=status_view,
            tipo_view=tipo_view,
            categoria_view=categoria_view,
            forma_pagamento_view=forma_pagamento_view,
            busca=busca_view,
            ano=ano,
            df_historico=df_historico,
        )
    else:
        render_mobile_recurrence_list()

    _render_mobile_sidebar_actions(df_base, mes)
