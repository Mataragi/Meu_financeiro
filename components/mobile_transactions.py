from datetime import date
from html import escape
from textwrap import dedent
from time import perf_counter

import altair as alt
import pandas as pd
import streamlit as st

from components.mobile_constants import (
    ANOS,
    CATEGORIAS,
    CATEGORIA_VIEW,
    FORMA_PAGAMENTO_VIEW,
    MESES,
)
from components.mobile_helpers import (
    filtrar_busca,
    filtrar_categoria,
    filtrar_forma_pagamento,
    filtrar_status,
    filtrar_tipo,
    preparar_dados_grafico_categorias,
    formatar_data,
    valor_seguro,
    vencimento_seguro,
)
from services.performance import medir_execucao, medir_interacao
from services.transaction_service import (
    atualizar_registro,
    calcular_competencia_credito,
    duplicar_registro,
    excluir_multiplos,
    inserir_parcelado,
    prever_parcelas,
)
from utils.forma_pagamento import FORMAS_PAGAMENTO
from utils.formatacao import formatar_valor_exibicao
from utils.status import STATUS_PAGO, STATUS_PENDENTE
from utils.tipo_transacao import TIPO_DESPESA, TIPO_RECEITA
from services.timeline_service import preparar_timeline_unificada


FORMAS_PAGAMENTO_NOVO = list(FORMAS_PAGAMENTO)
FORMAS_PAGAMENTO_EDICAO = ["Não informado", *FORMAS_PAGAMENTO_NOVO]


def _opcoes_status_nova_transacao(forma_pagamento):
    """Retorna opções com status padrão adequado à forma de pagamento."""
    if forma_pagamento == "Crédito":
        return [STATUS_PENDENTE]
    if forma_pagamento in ("PIX", "Débito"):
        return [STATUS_PAGO, STATUS_PENDENTE]
    return [STATUS_PENDENTE, STATUS_PAGO]


ICONS_BY_CATEGORY = {
    "Moradia": "🏠",
    "Utilidades": "💡",
    "Mercado": "🛒",
    "Alimentação": "🍽️",
    "Transporte": "🚗",
    "Saúde": "🩺",
    "Educação": "📚",
    "Família": "👨‍👩‍👧",
    "Lazer & Presentes": "🎁",
    "Cuidados pessoais": "✨",
    "Dívidas": "🧾",
    "Outros": "📌",
    "Sem categoria": "📁",
}


def _forma_pagamento_para_exibicao(valor):
    if valor is None:
        return "Não informado"

    try:
        if pd.isna(valor):
            return "Não informado"
    except (TypeError, ValueError):
        pass

    return str(valor)


def _data_faturamento_credito(registro):
    """Retorna a data da fatura sem confundi-la com a liquidação."""
    if registro.get("_timeline_date_source") == "regra_credito_dia_05":
        data_fatura = registro.get("_timeline_date")
    else:
        data_fatura = registro.get("_timeline_due_date")

    data_formatada = formatar_data(data_fatura)
    if data_formatada:
        return data_formatada

    valor_mes = registro.get("mes")
    valor_ano = registro.get("ano")
    try:
        if valor_mes is None or pd.isna(valor_mes):
            return ""
        if valor_ano is None or pd.isna(valor_ano):
            return ""
        mes = str(valor_mes).strip().upper()
        numero_mes = next(
            (
                indice
                for indice, nome in enumerate(MESES[2:], start=1)
                if nome == mes
            ),
            None,
        )
        return f"{numero_mes:02d}/{int(valor_ano)}" if numero_mes else ""
    except (TypeError, ValueError, OverflowError):
        return ""


def _render_transaction_summary(registro):
    categoria = str(registro.get("categoria") or "Sem categoria")
    descricao = str(registro.get("descricao") or "Sem descrição")
    status = str(registro.get("status") or STATUS_PENDENTE)
    forma_pagamento = _forma_pagamento_para_exibicao(
        registro.get("forma_pagamento")
    )
    eh_credito = forma_pagamento == "Crédito"

    data_referencia = registro.get("_timeline_date")
    try:
        data_ausente = data_referencia is None or pd.isna(data_referencia)
    except (TypeError, ValueError):
        data_ausente = data_referencia is None
    if data_ausente:
        campo_data = "data_liquidacao" if status == STATUS_PAGO else "criado_em"
        data_referencia = registro.get(campo_data)
    data = formatar_data(data_referencia)

    if status == STATUS_PAGO:
        fonte_data = registro.get("_timeline_date_source")
        data_contexto = f"Pagamento {data}" if data else "Pagamento sem data"
        if fonte_data == "data_liquidacao_ausente":
            data_contexto = "Pagamento sem data"
    else:
        data_contexto = f"Cadastro {data}" if data else "Cadastro sem data"

    data_operacao = formatar_data(registro.get("data_transacao"))
    data_faturamento = (
        _data_faturamento_credito(registro) if eh_credito else ""
    )

    tipo = str(registro.get("tipo") or TIPO_DESPESA)
    valor = formatar_valor_exibicao(registro.get("valor"))
    status_class = (
        "financeiro-pro-status-pago"
        if status == STATUS_PAGO
        else "financeiro-pro-status-pendente"
    )
    value_class = (
        "financeiro-pro-value-receita"
        if tipo == TIPO_RECEITA
        else "financeiro-pro-value-despesa"
    )
    value_prefix = "+ " if tipo == TIPO_RECEITA else "− "
    icon = ICONS_BY_CATEGORY.get(categoria, "📌")

    recorrencia_id = registro.get("recorrencia_id")
    marcador_recorrencia = ""
    if recorrencia_id is not None:
        try:
            if not pd.isna(recorrencia_id):
                marcador_recorrencia = " · 🔁 Recorrência"
        except (TypeError, ValueError):
            marcador_recorrencia = " · 🔁 Recorrência"

    parcela_atual = registro.get("parcela_atual")
    total_parcelas = registro.get("total_parcelas")
    parcela = ""
    try:
        if (
            parcela_atual is not None
            and total_parcelas is not None
            and not pd.isna(parcela_atual)
            and not pd.isna(total_parcelas)
        ):
            parcela = f" · {int(parcela_atual)}/{int(total_parcelas)}x"
    except (TypeError, ValueError, OverflowError):
        parcela = ""

    if eh_credito:
        detalhes = []
        if data_operacao:
            detalhes.append(f"Operação {data_operacao}")
        if data_faturamento:
            detalhes.append(f"Faturamento {data_faturamento}")
        detalhes.append(forma_pagamento)
    else:
        detalhes = [data_contexto]
        if (
            data_operacao
            and data_operacao != data
            and registro.get("_timeline_date_source") != "data_transacao"
        ):
            detalhes.append(f"Operação {data_operacao}")
        detalhes.append(forma_pagamento)

    vencimento_html = ""
    if status == STATUS_PENDENTE and not eh_credito:
        vencimento = (
            formatar_data(registro.get("_timeline_due_date"))
            or "Não informado"
        )
        vencimento_html = (
            f'<div class="financeiro-pro-transaction-due">'
            f'Vence em {escape(vencimento)}</div>'
        )

    html = "\n".join(
        linha.lstrip()
        for linha in dedent(
            f"""
        <div class="financeiro-pro-transaction-detail">
            <div class="financeiro-pro-transaction-icon">{icon}</div>
            <div class="financeiro-pro-transaction-main">
                <div class="financeiro-pro-transaction-description">{escape(descricao)}</div>
                <div class="financeiro-pro-transaction-meta">
                    <div>{escape(categoria)}{escape(parcela)}{escape(marcador_recorrencia)}</div>
                    <div>{escape(' · '.join(detalhes))}</div>
                    {vencimento_html}
                </div>
            </div>
            <div class="financeiro-pro-transaction-side">
                <span class="financeiro-pro-status {status_class}">{escape(status)}</span>
                <span class="financeiro-pro-transaction-value {value_class}">
                    {value_prefix}{escape(valor)}
                </span>
            </div>
        </div>
        """
        ).splitlines()
    )
    st.markdown(html, unsafe_allow_html=True)


def _data_transacao_para_formulario(registro):
    valor = registro.get("data_transacao")
    if not valor:
        return None

    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        return None


def _render_preview_parcelas(previsao):
    """Renderiza uma prévia compacta e rolável das parcelas calculadas pelo serviço."""
    linhas = []
    for parcela in previsao:
        competencia = f"{parcela['mes'].title()}/{parcela['ano']}"
        valor = formatar_valor_exibicao(parcela["valor"])
        linhas.append(
            "<tr>"
            f"<td>Parcela {parcela['parcela_atual']}/{parcela['total_parcelas']}</td>"
            f"<td>{escape(competencia)}</td>"
            f"<td class='valor'>{escape(valor)}</td>"
            "</tr>"
        )

    html = (
        "<style>"
        ".fp-preview-table{width:100%;border-collapse:collapse;font-size:.82rem;}"
        ".fp-preview-table td{padding:.38rem .45rem;border-bottom:1px solid rgba(128,128,128,.18);}"
        ".fp-preview-table tr:last-child td{border-bottom:0;}"
        ".fp-preview-table .valor{text-align:right;font-weight:650;white-space:nowrap;}"
        "</style>"
        "<table class='fp-preview-table'><tbody>"
        + "".join(linhas)
        + "</tbody></table>"
    )
    st.markdown(html, unsafe_allow_html=True)


@st.fragment
@medir_interacao("formulario_transacao")
@medir_execucao("ui.formulario_transacao")
def render_mobile_transaction_form(ano, mes):
    if "show_form" not in st.session_state:
        st.session_state.show_form = False

    if st.button(
        "➕ Nova Transação",
        type="primary",
        use_container_width=True,
    ):
        st.session_state.show_form = not st.session_state.show_form

    if not st.session_state.get("show_form", False):
        return

    with st.container(border=True):
        st.markdown("### Nova transação")
        st.caption("Registre uma movimentação financeira.")

        desc = st.text_input(
            "Descrição",
            placeholder="Ex.: Compra no mercado",
            key="nova_desc",
        )

        col_valor, col_tipo = st.columns(2, gap="small")
        with col_valor:
            valor = st.number_input(
                "Valor (R$)",
                min_value=0.0,
                value=0.0,
                step=0.01,
                format="%.2f",
                key="nova_valor",
            )
        with col_tipo:
            tipo = st.selectbox(
                "Tipo",
                [TIPO_DESPESA, TIPO_RECEITA],
                key="nova_tipo",
            )

        col_categoria, col_pagamento, col_status = st.columns(3, gap="small")
        with col_categoria:
            categoria = st.selectbox(
                "Categoria",
                CATEGORIAS,
                key="nova_categoria",
            )
        with col_pagamento:
            forma_pagamento = st.selectbox(
                "Forma de pagamento",
                FORMAS_PAGAMENTO_NOVO,
                key="nova_forma_pagamento",
            )
        with col_status:
            if forma_pagamento == "Crédito":
                status = STATUS_PENDENTE
                st.selectbox(
                    "Status",
                    [STATUS_PENDENTE],
                    disabled=True,
                    key="nova_status_credito",
                    help="Compras no crédito entram como pendentes até a baixa da fatura.",
                )
            else:
                status_pago_por_padrao = forma_pagamento in ("PIX", "Débito")
                opcoes_status = _opcoes_status_nova_transacao(forma_pagamento)
                status = st.selectbox(
                    "Status",
                    opcoes_status,
                    index=0,
                    key=f"nova_status_{forma_pagamento}",
                    help=(
                        "PIX e Débito começam como Pagos. "
                        "Altere para Pendente se a obrigação ainda não foi quitada."
                        if status_pago_por_padrao
                        else "Defina se a movimentação já foi liquidada."
                    ),
                )

        st.markdown("**Datas**")
        col_data, col_vencimento = st.columns([1.35, 1], gap="small")
        with col_data:
            data_transacao = st.date_input(
                "Data da transação",
                value=date.today(),
                format="DD/MM/YYYY",
                key="nova_data_transacao",
            )
        with col_vencimento:
            possui_vencimento = st.checkbox(
                "Possui vencimento",
                value=False,
                key="nova_possui_vencimento",
            )
            if possui_vencimento:
                dia_vencimento = st.number_input(
                    "Dia do vencimento",
                    min_value=1,
                    max_value=31,
                    value=10,
                    step=1,
                    key="nova_dia_vencimento",
                )
                vencimento = int(dia_vencimento)
            else:
                vencimento = None

        data_liquidacao = None
        if status == STATUS_PAGO:
            data_liquidacao = st.date_input(
                "Data efetiva do pagamento",
                value=date.today(),
                format="DD/MM/YYYY",
                key="nova_data_liquidacao",
                help="Obrigatória para registrar uma transação já paga.",
            )

        st.markdown("**Parcelamento**")
        col_parcelas, col_info = st.columns([1, 2], gap="small")
        with col_parcelas:
            total_parcelas = st.number_input(
                "Quantidade de parcelas",
                min_value=1,
                max_value=60,
                value=1,
                step=1,
                key="nova_total_parcelas",
            )
        with col_info:
            st.caption("De 1 a 60 parcelas. A prévia não grava dados.")

        previsao = []
        erro_previa = None
        if valor > 0 and int(total_parcelas) > 1 and mes not in ["Selecione", "TODOS"]:
            try:
                previsao = prever_parcelas(
                    ano=ano,
                    mes=mes,
                    valor_total=valor,
                    total_parcelas=int(total_parcelas),
                    forma_pagamento=forma_pagamento,
                    data_transacao=data_transacao,
                )
            except ValueError as exc:
                erro_previa = str(exc)

        if int(total_parcelas) > 1:
            if erro_previa:
                st.warning(erro_previa)
            elif previsao:
                st.markdown("**Prévia das parcelas**")
                with st.container(height=220, border=True):
                    _render_preview_parcelas(previsao)
                total_previsto = round(sum(item["valor"] for item in previsao), 2)
                st.caption(
                    f"Total: {formatar_valor_exibicao(total_previsto)} · "
                    f"{previsao[0]['mes'].title()}/{previsao[0]['ano']} até "
                    f"{previsao[-1]['mes'].title()}/{previsao[-1]['ano']}"
                )

        if forma_pagamento == "Crédito":
            st.caption(
                "A competência do crédito é calculada pela data da transação, "
                "conforme a regra atual de fechamento."
            )

        salvar = st.button(
            "💾 Salvar transação",
            type="primary",
            use_container_width=True,
            key="salvar_nova_transacao",
        )

        if salvar:
            if mes in ["Selecione", "TODOS"]:
                st.error("Selecione um mês específico para salvar.")
            elif not desc.strip():
                st.error("Informe uma descrição.")
            elif valor <= 0:
                st.error("O valor deve ser maior que zero.")
            elif categoria == "Selecione":
                st.error("Selecione uma categoria.")
            elif erro_previa:
                st.error(erro_previa)
            else:
                inserir_parcelado(
                    ano=ano,
                    mes=mes,
                    descricao=desc.strip(),
                    valor_total=valor,
                    tipo=tipo,
                    status=status,
                    categoria=categoria,
                    total_parcelas=int(total_parcelas),
                    vencimento=vencimento,
                    forma_pagamento=forma_pagamento,
                    data_transacao=data_transacao,
                    data_liquidacao=data_liquidacao,
                )
                st.success(f"{int(total_parcelas)} registro(s) enviado(s) 🚀")
                st.session_state.show_form = False
                st.rerun()


def _limpar_estado_registro(registro_id):
    for prefixo in [
        "editando_transacao",
        "confirmar_exclusao",
        "duplicando_transacao",
    ]:
        st.session_state.pop(f"{prefixo}_{registro_id}", None)


def _render_edicao_inline(registro):
    registro_id = registro.get("id")
    nova_descricao = st.text_input(
        "Descrição",
        value=str(registro.get("descricao", "")),
        key=f"edit_desc_inline_{registro_id}",
    )
    valor_atual = valor_seguro(registro.get("valor"))
    novo_valor = st.number_input(
        "Valor",
        min_value=0.0,
        value=valor_atual,
        key=f"edit_valor_inline_{registro_id}",
    )
    tipo_atual = registro.get("tipo")
    opcoes_tipo = [TIPO_RECEITA, TIPO_DESPESA]
    tipo_inicial = tipo_atual if tipo_atual in opcoes_tipo else TIPO_DESPESA
    novo_tipo = st.selectbox(
        "Tipo",
        opcoes_tipo,
        index=opcoes_tipo.index(tipo_inicial),
        help=(
            "Altera somente este lançamento. Se ele veio de uma recorrência, "
            "a regra e as demais ocorrências permanecem inalteradas."
        ),
        key=f"edit_tipo_inline_{registro_id}",
    )

    categoria_atual = registro.get("categoria", "Sem categoria")
    nova_categoria = st.selectbox(
        "Categoria",
        CATEGORIAS,
        index=CATEGORIAS.index(categoria_atual)
        if categoria_atual in CATEGORIAS
        else 1,
        key=f"edit_categoria_inline_{registro_id}",
    )

    forma_atual = registro.get("forma_pagamento")
    status_registro_pago = registro.get("status") == STATUS_PAGO
    # Forma de pagamento e situação da liquidação são dimensões independentes.
    # A forma Crédito pode corrigir registros pagos sem reabrir a obrigação.
    opcoes_forma_pagamento = list(FORMAS_PAGAMENTO_EDICAO)
    nova_forma_pagamento = st.selectbox(
        "Forma de pagamento",
        opcoes_forma_pagamento,
        index=(
            opcoes_forma_pagamento.index(forma_atual)
            if forma_atual in opcoes_forma_pagamento
            else 0
        ),
        help=(
            "Você pode corrigir a forma de pagamento sem alterar o status "
            "ou a data de liquidação já registrados."
            if status_registro_pago
            else None
        ),
        key=f"edit_forma_pagamento_inline_{registro_id}",
    )

    status_atual = registro.get("status")
    status_ja_pago = status_atual == STATUS_PAGO
    novo_status = st.selectbox(
        "Status",
        [STATUS_PAGO] if status_ja_pago else [STATUS_PENDENTE, STATUS_PAGO],
        index=0 if status_ja_pago or status_atual == STATUS_PENDENTE else 0,
        disabled=status_ja_pago,
        help=(
            "Uma transação liquidada não pode voltar a pendente por esta tela."
            if status_ja_pago
            else None
        ),
        key=f"edit_status_inline_{registro_id}",
    )
    data_liquidacao_edicao = None
    if (
        novo_status == STATUS_PAGO
        and registro.get("status") == STATUS_PENDENTE
    ):
        st.caption("Informe quando o dinheiro efetivamente saiu ou entrou.")
        data_liquidacao_edicao = st.date_input(
            "Data efetiva da liquidação",
            value=date.today(),
            format="DD/MM/YYYY",
            key=f"edit_data_liquidacao_inline_{registro_id}",
        )
    if valor_atual is None:
        st.info("Valor não informado. Preencha o valor; a ocorrência continuará pendente.")
        novo_status = STATUS_PENDENTE
    possui_vencimento = st.checkbox(
        "Possui vencimento",
        value=registro.get("vencimento") is not None,
        key=f"possui_vencimento_inline_{registro_id}",
    )
    novo_vencimento = (
        st.number_input(
            "Dia do vencimento",
            min_value=1,
            max_value=31,
            value=vencimento_seguro(registro.get("vencimento")),
            step=1,
            key=f"edit_vencimento_inline_{registro_id}",
        )
        if possui_vencimento
        else None
    )

    data_existente = _data_transacao_para_formulario(registro)
    nova_data_transacao = st.date_input(
        "Data da transação",
        value=data_existente,
        format="DD/MM/YYYY",
        key=f"edit_data_transacao_inline_{registro_id}",
        help=(
            "Informe ou corrija a data em que a operação aconteceu. "
            "Isso não altera a data efetiva da liquidação."
        ),
    )
    deve_prever_competencia_credito = (
        nova_forma_pagamento == "Crédito"
        and nova_data_transacao is not None
        and (
            nova_data_transacao != data_existente
            or (forma_atual != "Crédito" and not status_registro_pago)
        )
    )
    if deve_prever_competencia_credito:
        mes_credito, ano_credito = calcular_competencia_credito(
            nova_data_transacao
        )
        st.info(
            "A competência da fatura será ajustada para "
            f"{mes_credito}/{ano_credito} ao salvar."
        )

    col_salvar, col_cancelar = st.columns(2)
    with col_salvar:
        if st.button(
            "💾 Salvar",
            key=f"salvar_edit_inline_{registro_id}",
            use_container_width=True,
        ):
            if not nova_descricao.strip():
                st.error("Informe uma descrição.")
            elif novo_valor is None and valor_atual is not None:
                st.error("Informe um valor maior que zero.")
            elif novo_valor is not None and novo_valor <= 0:
                st.error("O valor deve ser maior que zero.")
            elif (
                novo_status == STATUS_PAGO
                and registro.get("status") == STATUS_PENDENTE
                and novo_valor != valor_atual
            ):
                st.error(
                    "Salve a alteração de valor primeiro. Depois, registre a baixa "
                    "com a data efetiva."
                )
            else:
                dados_atualizacao = {
                    "descricao": nova_descricao.strip(),
                    "valor": novo_valor,
                    "tipo": novo_tipo,
                    "categoria": nova_categoria,
                    "status": novo_status,
                    "vencimento": novo_vencimento,
                }
                if nova_forma_pagamento == "Não informado":
                    dados_atualizacao["forma_pagamento"] = None
                else:
                    dados_atualizacao["forma_pagamento"] = nova_forma_pagamento
                if nova_data_transacao is not None:
                    dados_atualizacao["data_transacao"] = nova_data_transacao
                if data_liquidacao_edicao is not None:
                    dados_atualizacao["data_liquidacao"] = data_liquidacao_edicao
                    dados_atualizacao.pop("valor", None)

                try:
                    atualizar_registro(
                        registro_id,
                        dados_atualizacao,
                    )
                except ValueError as exc:
                    st.error(f"Não foi possível atualizar o registro: {exc}")
                else:
                    st.success("Registro atualizado ✅")
                    _limpar_estado_registro(registro_id)
                    st.rerun()

    with col_cancelar:
        if st.button(
            "Cancelar",
            key=f"cancelar_edit_inline_{registro_id}",
            use_container_width=True,
        ):
            _limpar_estado_registro(registro_id)
            st.rerun()


def _render_duplicacao_inline(registro):
    registro_id = registro.get("id")
    meses_destino = MESES[2:]
    ano_origem = int(registro.get("ano", ANOS[0]))
    mes_origem = str(registro.get("mes", meses_destino[0]))
    ano_index = ANOS.index(ano_origem) if ano_origem in ANOS else 0
    mes_index = meses_destino.index(mes_origem) if mes_origem in meses_destino else 0

    st.caption("A cópia será criada como Pendente.")
    col_mes, col_ano = st.columns(2)
    with col_mes:
        mes_destino = st.selectbox(
            "Mês de destino",
            meses_destino,
            index=mes_index,
            key=f"dup_mes_{registro_id}",
        )
    with col_ano:
        ano_destino = st.selectbox(
            "Ano de destino",
            ANOS,
            index=ano_index,
            key=f"dup_ano_{registro_id}",
        )

    col_confirmar, col_cancelar = st.columns(2)
    with col_confirmar:
        if st.button(
            "📋 Criar cópia",
            key=f"confirmar_dup_{registro_id}",
            use_container_width=True,
        ):
            duplicar_registro(registro, mes_destino, ano_destino)
            st.success("Cópia criada como pendente ✅")
            _limpar_estado_registro(registro_id)
            st.rerun()
    with col_cancelar:
        if st.button(
            "Cancelar",
            key=f"cancelar_dup_{registro_id}",
            use_container_width=True,
        ):
            _limpar_estado_registro(registro_id)
            st.rerun()


def _render_transaction_actions(registro):
    registro_id = registro.get("id")
    st.markdown(
        '<div class="financeiro-pro-action-label">Ações</div>',
        unsafe_allow_html=True,
    )
    col_editar, col_excluir, col_duplicar = st.columns(3, gap="small")

    with col_editar:
        if st.button(
            "✏️ Editar",
            key=f"editar_transacao_{registro_id}",
            use_container_width=True,
        ):
            st.session_state[f"editando_transacao_{registro_id}"] = True
            st.session_state[f"confirmar_exclusao_{registro_id}"] = False
            st.session_state[f"duplicando_transacao_{registro_id}"] = False

    with col_excluir:
        recorrencia_id = registro.get("recorrencia_id")
        eh_recorrencia = recorrencia_id is not None
        try:
            eh_recorrencia = eh_recorrencia and not pd.isna(recorrencia_id)
        except (TypeError, ValueError):
            pass
        if eh_recorrencia:
            st.button(
                "🗑️ Excluir",
                key=f"excluir_transacao_{registro_id}",
                use_container_width=True,
                disabled=True,
                help="Preserve a ocorrência vinculada à regra de recorrência.",
            )
        elif st.button(
            "🗑️ Excluir",
            key=f"excluir_transacao_{registro_id}",
            use_container_width=True,
        ):
            st.session_state[f"confirmar_exclusao_{registro_id}"] = True
            st.session_state[f"editando_transacao_{registro_id}"] = False
            st.session_state[f"duplicando_transacao_{registro_id}"] = False

    with col_duplicar:
        if st.button(
            "📋 Duplicar",
            key=f"duplicar_transacao_{registro_id}",
            type="secondary",
            use_container_width=True,
        ):
            st.session_state[f"duplicando_transacao_{registro_id}"] = True
            st.session_state[f"editando_transacao_{registro_id}"] = False
            st.session_state[f"confirmar_exclusao_{registro_id}"] = False

    if st.session_state.get(f"confirmar_exclusao_{registro_id}"):
        st.warning("Tem certeza que deseja excluir este registro?")
        col_confirmar, col_cancelar = st.columns(2)
        with col_confirmar:
            if st.button(
                "Confirmar exclusão",
                key=f"confirmar_exclusao_btn_{registro_id}",
                type="primary",
                use_container_width=True,
            ):
                excluir_multiplos([registro_id])
                st.success("Registro excluído.")
                _limpar_estado_registro(registro_id)
                st.rerun()
        with col_cancelar:
            if st.button(
                "Cancelar",
                key=f"cancelar_exclusao_btn_{registro_id}",
                use_container_width=True,
            ):
                _limpar_estado_registro(registro_id)
                st.rerun()

    if st.session_state.get(f"editando_transacao_{registro_id}"):
        st.divider()
        _render_edicao_inline(registro)

    if st.session_state.get(f"duplicando_transacao_{registro_id}"):
        st.divider()
        _render_duplicacao_inline(registro)


def _render_transaction_expander_content(transacao, registro):
    """Renderiza detalhes e ações somente quando o expander está aberto.

    Streamlit 1.56 oferece execução preguiçosa via on_change="rerun" e
    ExpanderContainer.open. Isso evita criar dezenas de widgets ocultos
    para lançamentos que o usuário não abriu.
    """
    if not transacao.open:
        return

    with transacao:
        _render_transaction_summary(registro)
        _render_transaction_actions(registro)


def _render_category_expense_chart(df_lista, categoria_view):
    inicio_preparo = perf_counter()
    dados_grafico = preparar_dados_grafico_categorias(df_lista)
    print(
        f"[PERF] etapa=timeline.grafico_preparar_dados "
        f"duracao_ms={(perf_counter() - inicio_preparo) * 1000:.2f}",
        flush=True,
    )
    if dados_grafico.empty:
        st.info("Não há despesas com valores para compor o gráfico.")
        return

    total = dados_grafico["valor"].sum()
    titulo = (
        f"Despesas por categoria · {categoria_view}"
        if categoria_view != "Todas"
        else "Distribuição das despesas por categoria"
    )
    st.markdown(f"**{titulo}**")
    st.metric("Total de despesas no filtro", formatar_valor_exibicao(total))

    altura = max(240, min(560, len(dados_grafico) * 30))
    grafico = (
        alt.Chart(dados_grafico)
        .mark_bar(cornerRadiusEnd=5, height=18)
        .encode(
            x=alt.X(
                "valor:Q",
                title="Valor gasto",
                axis=alt.Axis(format="$,.0f", grid=True),
            ),
            y=alt.Y(
                "categoria:N",
                title=None,
                sort="-x",
                axis=alt.Axis(labelLimit=150),
            ),
            color=alt.Color(
                "categoria:N",
                legend=None,
                scale=alt.Scale(scheme="tableau20"),
            ),
            tooltip=[
                alt.Tooltip("categoria:N", title="Categoria"),
                alt.Tooltip("valor:Q", title="Total", format="$,.2f"),
            ],
        )
        .properties(height=altura)
    )
    inicio_render = perf_counter()
    st.altair_chart(grafico, width="stretch")
    print(
        f"[PERF] etapa=timeline.grafico_renderizar "
        f"duracao_ms={(perf_counter() - inicio_render) * 1000:.2f}",
        flush=True,
    )


@st.fragment
@medir_interacao("timeline_renderizar")
@medir_execucao("ui.timeline_renderizar")
def render_mobile_transaction_list(
    df_base,
    mes,
    status_view="Todos",
    forma_pagamento_view=None,
    tipo_view="Todos",
    ano=None,
    df_historico=None,
):
    st.markdown(
        '<div class="financeiro-pro-transactions-title">Timeline · Movimentações</div>',
        unsafe_allow_html=True,
    )

    col_categoria, col_pagamento = st.columns(2, gap="small")
    with col_categoria:
        categoria_view = st.selectbox(
            "Categoria",
            CATEGORIA_VIEW,
            key="categoria_view_mobile",
        )

    with col_pagamento:
        forma_pagamento_view = st.selectbox(
            "Forma de pagamento",
            FORMA_PAGAMENTO_VIEW,
            key="forma_pagamento_view_mobile",
        )

    busca = st.text_input(
        "🔍 Buscar transação",
        placeholder="Ex: carro, mercado...",
        key="busca_transacao_mobile",
    ).strip()

    if mes == "Selecione":
        st.info("Selecione um MÊS para visualizar os registros.")
        return

    origem = df_historico if df_historico is not None else df_base
    inicio_preparo = perf_counter()
    df_lista, _ = preparar_timeline_unificada(
        origem,
        ano,
        mes,
        status_view=status_view,
    )
    print(
        f"[PERF] etapa=timeline.preparar_eventos "
        f"duracao_ms={(perf_counter() - inicio_preparo) * 1000:.2f}",
        flush=True,
    )

    inicio_filtros = perf_counter()
    df_lista = filtrar_tipo(df_lista, tipo_view)
    df_lista = filtrar_categoria(df_lista, categoria_view)
    df_lista = filtrar_forma_pagamento(df_lista, forma_pagamento_view)
    if busca:
        df_lista = filtrar_busca(df_lista, busca)
    print(
        f"[PERF] etapa=timeline.filtros_lista "
        f"duracao_ms={(perf_counter() - inicio_filtros) * 1000:.2f}",
        flush=True,
    )

    # O gráfico representa a competência selecionada, não o recorte
    # cronológico do extrato. A Timeline usa o histórico completo e datas de
    # evento; o gráfico usa os lançamentos da competência carregados em df_base.
    # Assim, pagamentos antigos sem data_liquidacao não desaparecem do total
    # mensal apenas porque sua data de operação/liquidação é diferente.
    inicio_filtros_grafico = perf_counter()
    df_grafico = df_base.copy()
    df_grafico = filtrar_status(df_grafico, status_view)
    df_grafico = filtrar_tipo(df_grafico, tipo_view)
    df_grafico = filtrar_categoria(df_grafico, categoria_view)
    df_grafico = filtrar_forma_pagamento(df_grafico, forma_pagamento_view)
    if busca:
        df_grafico = filtrar_busca(df_grafico, busca)
    print(
        f"[PERF] etapa=timeline.filtros_grafico "
        f"duracao_ms={(perf_counter() - inicio_filtros_grafico) * 1000:.2f}",
        flush=True,
    )

    _render_category_expense_chart(df_grafico, categoria_view)

    # A contagem respeita também os filtros visuais aplicados à Timeline.
    sem_data_filtrada = df_lista[df_lista["_timeline_sem_data"]]
    sem_data_pago = int(
        (sem_data_filtrada["status"] == STATUS_PAGO).sum()
    )
    sem_data_pendente = int(
        (sem_data_filtrada["status"] == STATUS_PENDENTE).sum()
    )
    total_sem_data = sem_data_pago + sem_data_pendente
    if total_sem_data:
        detalhes = []
        if sem_data_pago:
            detalhes.append(f"{sem_data_pago} pago(s) sem data de liquidação")
        if sem_data_pendente:
            detalhes.append(f"{sem_data_pendente} pendente(s) sem data de cadastro")
        st.warning(
            f"{total_sem_data} lançamento(s) sem data cronológica "
            f"({', '.join(detalhes)}). Eles permanecem visíveis pela competência, "
            "mas nenhuma data de pagamento ou cadastro foi inventada."
        )

    if df_lista.empty:
        st.info("Nenhum lançamento encontrado neste período e nos filtros selecionados.")
        return

    if "categoria" not in df_lista.columns:
        df_lista["categoria"] = "Sem categoria"

    inicio_render_lista = perf_counter()
    dias_semana = (
        "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
        "sexta-feira", "sábado", "domingo",
    )
    for chave_grupo, grupo in df_lista.groupby(
        "_timeline_group_key", sort=False, dropna=False
    ):
        if chave_grupo == "__PAGO_SEM_DATA_LIQUIDACAO__":
            titulo_data = "Pagos sem data de liquidação"
        elif chave_grupo == "__PENDENTE_SEM_DATA_CADASTRO__":
            titulo_data = "Pendentes sem data de cadastro"
        else:
            data_grupo = date.fromisoformat(str(chave_grupo))
            titulo_data = (
                f"{dias_semana[data_grupo.weekday()]}, "
                f"{data_grupo:%d/%m/%Y}"
            ).capitalize()
        st.markdown(f"**{titulo_data}**")
        for _, row in grupo.iterrows():
            registro = row.to_dict()
            registro_id = registro.get("id")
            titulo = str(registro.get("descricao", "Sem descrição"))
            valor = formatar_valor_exibicao(registro.get("valor"))
            status = str(registro.get("status", ""))
            tipo = str(registro.get("tipo") or TIPO_DESPESA)
            icon = ICONS_BY_CATEGORY.get(
                str(registro.get("categoria") or "Sem categoria"),
                "📌",
            )
            valor_prefixo = "+ " if tipo == TIPO_RECEITA else "− "

            transacao = st.expander(
                f"{icon}  {titulo}  ·  {valor_prefixo}{valor}  ·  {status}",
                key=f"transacao_expander_{registro_id}",
                on_change="rerun",
            )
            _render_transaction_expander_content(transacao, registro)
    print(
        f"[PERF] etapa=timeline.renderizar_lista "
        f"duracao_ms={(perf_counter() - inicio_render_lista) * 1000:.2f} "
        f"registros={len(df_lista)} grupos={df_lista['_timeline_group_key'].nunique(dropna=False)}",
        flush=True,
    )
