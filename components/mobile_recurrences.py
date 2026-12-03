from datetime import date, datetime
from html import escape
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd
import streamlit as st

from components.mobile_helpers import (
    formatar_data,
    preparar_dados_grafico_categorias,
)
from services import recurrence_analytics_service, recurrence_service
from services.performance import medir_execucao, medir_interacao
from utils.categoria import CATEGORIAS_OFICIAIS
from utils.forma_pagamento import FORMAS_PAGAMENTO
from utils.formatacao import formatar_valor_exibicao
from utils.recorrencia import (
    PERIODICIDADE_MENSAL,
    STATUS_RECORRENCIA_ATIVA,
    STATUS_RECORRENCIA_CANCELADA,
    STATUS_RECORRENCIA_PAUSADA,
    STATUS_RECORRENCIA_VALIDOS,
)
from utils.tipo_transacao import TIPO_DESPESA, TIPO_RECEITA


_STATUS_POR_FILTRO = {
    "Todos": None,
    "Ativas": STATUS_RECORRENCIA_ATIVA,
    "Pausadas": STATUS_RECORRENCIA_PAUSADA,
    "Canceladas": STATUS_RECORRENCIA_CANCELADA,
}

_STATUS_VISUAL = {
    STATUS_RECORRENCIA_ATIVA: "🟢",
    STATUS_RECORRENCIA_PAUSADA: "🟠",
    STATUS_RECORRENCIA_CANCELADA: "🔴",
}

_STATUS_PRIORIDADE = {
    status: prioridade
    for prioridade, status in enumerate(STATUS_RECORRENCIA_VALIDOS)
}


def _recorrencias_para_registros(recorrencias):
    if recorrencias is None:
        return []

    if hasattr(recorrencias, "to_dict"):
        return recorrencias.to_dict(orient="records")

    return [registro for registro in recorrencias if isinstance(registro, dict)]


def _opcoes_filtros_analiticos(registros):
    """Monta opções oficiais e preserva valores históricos encontrados."""
    categorias = set(CATEGORIAS_OFICIAIS)
    formas_pagamento = {*FORMAS_PAGAMENTO, "Não informado"}
    for registro in registros:
        categoria = str(registro.get("categoria") or "Sem categoria").strip()
        forma = str(registro.get("forma_pagamento") or "Não informado").strip()
        categorias.add(categoria or "Sem categoria")
        if forma:
            formas_pagamento.add(forma)

    return (
        ["Todos", TIPO_RECEITA, TIPO_DESPESA],
        ["Todas", *sorted(categorias, key=str.casefold)],
        ["Todas", *sorted(formas_pagamento, key=str.casefold)],
    )


def _filtrar_recorrencias_analiticas(
    registros,
    tipo_filtro="Todos",
    categoria_filtro="Todas",
    forma_pagamento_filtro="Todas",
):
    """Aplica somente os filtros que definem o universo dos agregados."""
    filtrados = []
    for registro in registros:
        categoria = str(registro.get("categoria") or "Sem categoria").strip()
        categoria = categoria or "Sem categoria"
        forma_pagamento = str(registro.get("forma_pagamento") or "Não informado").strip()
        forma_pagamento = forma_pagamento or "Não informado"

        if tipo_filtro != "Todos" and registro.get("tipo") != tipo_filtro:
            continue
        if categoria_filtro != "Todas" and categoria != categoria_filtro:
            continue
        if (
            forma_pagamento_filtro != "Todas"
            and forma_pagamento != forma_pagamento_filtro
        ):
            continue
        filtrados.append(registro)

    return filtrados


def _filtrar_recorrencias(registros, status_filtro="Todos", busca=""):
    status_alvo = _STATUS_POR_FILTRO.get(status_filtro)
    texto_busca = str(busca or "").strip().casefold()
    filtrados = []

    for registro in registros:
        if status_alvo is not None and registro.get("status_recorrencia") != status_alvo:
            continue

        if texto_busca:
            texto = " ".join(
                str(registro.get(campo) or "")
                for campo in ("descricao", "categoria")
            ).casefold()
            if texto_busca not in texto:
                continue

        filtrados.append(registro)

    return filtrados


def _dia_para_ordenacao(registro):
    try:
        return int(registro.get("dia_programado"))
    except (TypeError, ValueError):
        return 32


def _formatar_dia_exibicao(valor):
    try:
        return str(int(valor))
    except (TypeError, ValueError):
        return str(valor or "")


def _formatar_vencimento_exibicao(valor):
    if valor is None:
        return "sem vencimento"

    try:
        return f"dia {int(valor)}"
    except (TypeError, ValueError):
        return "sem vencimento"


def _ordenar_recorrencias(registros):
    return sorted(
        registros,
        key=lambda registro: (
            _STATUS_PRIORIDADE.get(registro.get("status_recorrencia"), len(STATUS_RECORRENCIA_VALIDOS)),
            _dia_para_ordenacao(registro),
        ),
    )


def _limpar_estado_formulario():
    st.session_state["recurrence_form_open"] = False


def _criar_recorrencia(dados):
    try:
        recurrence_service.criar_recorrencia(dados)
    except ValueError as exc:
        st.error(str(exc))
        return False

    st.success("Recorrência criada ✅")
    _limpar_estado_formulario()
    st.rerun()
    return True


@st.fragment
@medir_interacao("formulario_recorrencia")
@medir_execucao("ui.formulario_recorrencia")
def render_mobile_recurrence_form():
    if "recurrence_form_open" not in st.session_state:
        st.session_state["recurrence_form_open"] = False

    if st.button(
        "🔄 Nova Recorrência",
        key="recurrence_toggle_form",
        use_container_width=True,
    ):
        st.session_state["recurrence_form_open"] = not st.session_state[
            "recurrence_form_open"
        ]

    if not st.session_state.get("recurrence_form_open", False):
        return

    # O checkbox fica fora do st.form para que a mudança provoque rerun
    # imediato e revele/oculte o campo de dia do vencimento.
    with st.container(border=True):
        descricao = st.text_input("Descrição")
        valor_nao_informado = st.checkbox("Valor não informado")
        valor = st.number_input(
            "Valor",
            min_value=0.0,
            value=0.0,
            step=0.01,
            disabled=valor_nao_informado,
        )
        tipo = st.selectbox("Tipo", [TIPO_RECEITA, TIPO_DESPESA])
        categoria = st.selectbox("Categoria", CATEGORIAS_OFICIAIS)
        forma_pagamento = st.selectbox("Forma de pagamento", FORMAS_PAGAMENTO)

        possui_vencimento = st.checkbox("Possui vencimento")
        vencimento = (
            st.number_input(
                "Dia do vencimento",
                min_value=1,
                max_value=31,
                value=10,
                step=1,
            )
            if possui_vencimento
            else None
        )

        with st.form("recurrence_form"):
            periodicidade = st.selectbox(
                "Periodicidade",
                [PERIODICIDADE_MENSAL],
                disabled=True,
            )
            dia_programado = st.number_input(
                "Dia programado",
                min_value=1,
                max_value=31,
                value=1,
                step=1,
            )
            st.caption(
                "Dia programado indica quando a ocorrência será gerada. "
                "Dias 29, 30 e 31 usam o último dia válido do mês."
            )

            data_inicio = st.date_input(
                "Data inicial",
                value=date.today(),
                format="DD/MM/YYYY",
            )
            sem_data_fim = st.checkbox("Sem data final", value=True)
            data_fim = (
                None
                if sem_data_fim
                else st.date_input(
                    "Data final",
                    value=data_inicio,
                    format="DD/MM/YYYY",
                )
            )
            st.caption(
                "O vencimento indica quando a obrigação deve ser paga. "
                "O dia programado indica quando a ocorrência será gerada."
            )

            col_criar, col_cancelar = st.columns(2)
            with col_criar:
                salvar = st.form_submit_button("💾 Criar", use_container_width=True)
            with col_cancelar:
                cancelar = st.form_submit_button("Cancelar", use_container_width=True)

    if cancelar:
        _limpar_estado_formulario()
        st.rerun()
        return

    if not salvar:
        return

    if not descricao.strip():
        st.error("Informe uma descrição.")
        return

    if not valor_nao_informado and valor <= 0:
        st.error("O valor deve ser maior que zero ou não informado.")
        return

    _criar_recorrencia(
        {
            "descricao": descricao.strip(),
            "valor": None if valor_nao_informado else valor,
            "tipo": tipo,
            "categoria": categoria,
            "forma_pagamento": forma_pagamento,
            "vencimento": vencimento,
            "periodicidade": periodicidade,
            "dia_programado": dia_programado,
            "data_inicio": data_inicio,
            "data_fim": data_fim,
        }
    )


def _render_edicao_recorrencia(registro):
    recorrencia_id = registro["id"]
    with st.form(f"editar_recorrencia_{recorrencia_id}"):
        descricao = st.text_input("Descrição", value=str(registro.get("descricao") or ""), key=f"rec_ed_desc_{recorrencia_id}")
        valor_atual = registro.get("valor")
        valor_none = st.checkbox("Valor não informado", value=valor_atual is None, key=f"rec_ed_none_{recorrencia_id}")
        try:
            valor_inicial = float(valor_atual) if valor_atual is not None else 0.0
        except (TypeError, ValueError):
            valor_inicial = 0.0
        valor = st.number_input("Valor", min_value=0.0, value=valor_inicial, step=0.01, disabled=valor_none, key=f"rec_ed_valor_{recorrencia_id}")
        tipo_opcoes = [TIPO_RECEITA, TIPO_DESPESA]
        tipo_atual = registro.get("tipo") if registro.get("tipo") in tipo_opcoes else TIPO_DESPESA
        tipo = st.selectbox("Tipo", tipo_opcoes, index=tipo_opcoes.index(tipo_atual), key=f"rec_ed_tipo_{recorrencia_id}")
        categoria_atual = registro.get("categoria") if registro.get("categoria") in CATEGORIAS_OFICIAIS else CATEGORIAS_OFICIAIS[0]
        categoria = st.selectbox("Categoria", CATEGORIAS_OFICIAIS, index=CATEGORIAS_OFICIAIS.index(categoria_atual), key=f"rec_ed_categoria_{recorrencia_id}")
        forma_atual = registro.get("forma_pagamento") if registro.get("forma_pagamento") in FORMAS_PAGAMENTO else FORMAS_PAGAMENTO[0]
        forma = st.selectbox("Forma de pagamento", FORMAS_PAGAMENTO, index=FORMAS_PAGAMENTO.index(forma_atual), key=f"rec_ed_forma_{recorrencia_id}")
        dia_atual = _dia_para_ordenacao(registro)
        dia = st.number_input("Dia programado", min_value=1, max_value=31, value=min(31, max(1, dia_atual)), step=1, key=f"rec_ed_dia_{recorrencia_id}")
        venc_atual = registro.get("vencimento")
        tem_vencimento = st.checkbox("Possui vencimento", value=venc_atual is not None, key=f"rec_ed_tem_venc_{recorrencia_id}")
        try:
            vencimento = min(31, max(1, int(venc_atual))) if venc_atual is not None else 10
        except (TypeError, ValueError):
            vencimento = 10
        vencimento = st.number_input("Dia do vencimento", min_value=1, max_value=31, value=vencimento, disabled=not tem_vencimento, key=f"rec_ed_venc_{recorrencia_id}")
        try:
            data_inicio_atual = date.fromisoformat(str(registro.get("data_inicio"))[:10])
        except (TypeError, ValueError):
            data_inicio_atual = date.today()
        data_inicio = st.date_input("Data inicial", value=data_inicio_atual, format="DD/MM/YYYY", key=f"rec_ed_inicio_{recorrencia_id}")
        data_fim_atual = registro.get("data_fim")
        sem_data_fim = st.checkbox("Sem data final", value=data_fim_atual is None or str(data_fim_atual).strip() == "", key=f"rec_ed_sem_fim_{recorrencia_id}")
        try:
            data_fim_inicial = date.fromisoformat(str(data_fim_atual)[:10]) if data_fim_atual else data_inicio
        except (TypeError, ValueError):
            data_fim_inicial = data_inicio
        data_fim = st.date_input("Data final", value=data_fim_inicial, format="DD/MM/YYYY", disabled=sem_data_fim, key=f"rec_ed_fim_{recorrencia_id}")
        salvar = st.form_submit_button("Salvar edição")
        descartar = st.form_submit_button("Descartar")
    if descartar:
        st.session_state.pop("editando_recorrencia_id", None)
        st.rerun()
    if not salvar:
        return
    if not descricao.strip():
        st.error("Informe uma descrição.")
        return
    if not valor_none and valor <= 0:
        st.error("O valor deve ser maior que zero ou não informado.")
        return
    dados = {
        "descricao": descricao.strip(),
        "valor": None if valor_none else valor,
        "tipo": tipo,
        "categoria": categoria,
        "forma_pagamento": forma,
        "dia_programado": int(dia),
        "vencimento": int(vencimento) if tem_vencimento else None,
        "data_inicio": data_inicio,
        "data_fim": None if sem_data_fim else data_fim,
    }
    try:
        recurrence_service.editar_recorrencia(recorrencia_id, dados)
    except ValueError as exc:
        st.error(str(exc))
        return
    st.session_state.pop("editando_recorrencia_id", None)
    st.success("Recorrência atualizada.")
    st.rerun()


def _render_recorrencia_card(registro):
    descricao = escape(str(registro.get("descricao") or "Sem descrição"))
    valor = escape(str(formatar_valor_exibicao(registro.get("valor"))))
    status = str(registro.get("status_recorrencia") or "")
    status_visual = _STATUS_VISUAL.get(status, "⚪")
    tipo = escape(str(registro.get("tipo") or ""))
    categoria = escape(str(registro.get("categoria") or ""))
    periodicidade = escape(str(registro.get("periodicidade") or ""))
    dia_programado = escape(
        _formatar_dia_exibicao(registro.get("dia_programado"))
    )

    titulo_card = (
        f"{status_visual} {descricao} · {valor} · "
        f"{escape(status)} · Dia {dia_programado}"
    )
    with st.expander(titulo_card, expanded=False):
        st.markdown(f"**{descricao}**")
        st.markdown(f"**{valor}** · {status_visual} {escape(status)}")
        st.caption(
            f"{tipo} · {categoria} · {periodicidade} · Dia {dia_programado}"
        )

        forma_pagamento = registro.get("forma_pagamento") or "Não informado"
        vencimento = _formatar_vencimento_exibicao(registro.get("vencimento"))
        detalhes = [f"Pagamento: {forma_pagamento}"]
        detalhes.append(f"Vencimento: {vencimento}")

        data_inicio = formatar_data(registro.get("data_inicio")) or "não informada"
        data_fim = formatar_data(registro.get("data_fim")) or "sem data final"
        detalhes.append(f"Vigência: {data_inicio} até {data_fim}")
        st.caption(" · ".join(str(detalhe) for detalhe in detalhes))

        recorrencia_id = registro.get("id")
        if st.button("✏️ Editar", key=f"editar_recorrencia_{recorrencia_id}", disabled=status == STATUS_RECORRENCIA_CANCELADA):
            st.session_state["editando_recorrencia_id"] = recorrencia_id
            st.rerun()
        if status == STATUS_RECORRENCIA_ATIVA:
            if st.button("⏸️ Pausar", key=f"pausar_recorrencia_{recorrencia_id}"):
                recurrence_service.pausar_recorrencia(recorrencia_id)
                st.rerun()
        elif status == STATUS_RECORRENCIA_PAUSADA:
            if st.button("▶️ Reativar", key=f"reativar_recorrencia_{recorrencia_id}"):
                recurrence_service.reativar_recorrencia(recorrencia_id)
                st.rerun()
        if status != STATUS_RECORRENCIA_CANCELADA:
            if st.button("Cancelar recorrência", key=f"cancelar_recorrencia_{recorrencia_id}"):
                st.session_state["confirmar_cancelar_recorrencia_id"] = recorrencia_id
                st.session_state.pop("confirmar_excluir_recorrencia_id", None)
        if st.session_state.get("confirmar_cancelar_recorrencia_id") == recorrencia_id:
            st.warning("Novas ocorrências serão interrompidas; lançamentos existentes serão preservados.")
            col_confirmar, col_manter = st.columns(2)
            with col_confirmar:
                confirmar_cancelamento = st.button(
                    "Confirmar cancelamento",
                    key=f"confirmar_cancelar_rec_{recorrencia_id}",
                )
            with col_manter:
                manter_recorrencia = st.button(
                    "Manter",
                    key=f"manter_recorrencia_{recorrencia_id}",
                )
            if confirmar_cancelamento:
                recurrence_service.cancelar_recorrencia(recorrencia_id)
                st.session_state.pop("confirmar_cancelar_recorrencia_id", None)
                st.rerun()
            if manter_recorrencia:
                st.session_state.pop("confirmar_cancelar_recorrencia_id", None)
                st.rerun()

        if st.button(
            "🗑️ Excluir recorrência",
            key=f"excluir_recorrencia_{recorrencia_id}",
        ):
            st.session_state["confirmar_excluir_recorrencia_id"] = recorrencia_id
            st.session_state.pop("confirmar_cancelar_recorrencia_id", None)

        if st.session_state.get("confirmar_excluir_recorrencia_id") == recorrencia_id:
            st.error(
                "A regra será excluída definitivamente. Lançamentos já gerados "
                "serão preservados como registros independentes, mas perderão "
                "o vínculo com esta recorrência."
            )
            col_excluir, col_manter = st.columns(2)
            with col_excluir:
                confirmar_exclusao = st.button(
                    "Confirmar exclusão",
                    key=f"confirmar_excluir_rec_{recorrencia_id}",
                    type="primary",
                )
            with col_manter:
                manter_exclusao = st.button(
                    "Não excluir",
                    key=f"manter_exclusao_rec_{recorrencia_id}",
                )
            if confirmar_exclusao:
                try:
                    quantidade = recurrence_service.excluir_recorrencia(
                        recorrencia_id
                    )
                except ValueError as exc:
                    st.error(str(exc))
                    return
                st.session_state.pop("confirmar_excluir_recorrencia_id", None)
                st.session_state.pop("editando_recorrencia_id", None)
                st.success(
                    "Recorrência excluída. "
                    f"{quantidade} lançamento(s) histórico(s) preservado(s)."
                )
                st.rerun()
            if manter_exclusao:
                st.session_state.pop("confirmar_excluir_recorrencia_id", None)
                st.rerun()

        if st.session_state.get("editando_recorrencia_id") == recorrencia_id:
            _render_edicao_recorrencia(registro)


def _data_referencia_local_aplicacao():
    """Retorna a data civil local da aplicação no fuso de São Paulo."""
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date()


def _render_grafico_despesas_recorrentes(distribuicao):
    """Renderiza o gráfico compacto no mesmo padrão visual de Transações."""
    if not distribuicao.itens:
        st.info("Não há despesas recorrentes com valores neste mês.")
        return

    dados = pd.DataFrame(
        [
            {
                "categoria": item.chave,
                "valor": float(item.valor_conhecido),
            }
            for item in distribuicao.itens
            if item.valor_conhecido > 0
        ]
    )
    if dados.empty:
        st.info("Não há despesas recorrentes com valores neste mês.")
        return

    dados = preparar_dados_grafico_categorias(dados)
    if dados.empty:
        st.info("Não há despesas recorrentes com valores neste mês.")
        return

    total = dados["valor"].sum()
    st.markdown("**Distribuição das despesas recorrentes por categoria**")
    st.metric(
        "Total de despesas recorrentes no mês",
        formatar_valor_exibicao(total),
    )

    altura = max(240, min(560, len(dados) * 30))
    grafico = (
        alt.Chart(dados)
        .mark_bar(cornerRadiusEnd=5, height=18)
        .encode(
            x=alt.X(
                "valor:Q",
                title="Valor previsto",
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
    st.altair_chart(grafico, width="stretch")


def _render_resumo_mensal_recorrencias(indicadores):
    """Resumo financeiro enxuto para leitura em telas pequenas."""
    st.markdown("#### Compromisso do mês")
    col_receitas, col_saldo = st.columns(2, gap="small")
    with col_receitas:
        st.caption("Receitas")
        st.markdown(f"**{formatar_valor_exibicao(indicadores.receitas_conhecidas)}**")
    with col_saldo:
        st.caption("Saldo previsto")
        st.markdown(f"**{formatar_valor_exibicao(indicadores.saldo_conhecido)}**")

    st.caption(
        f"{indicadores.quantidade_ocorrencias} ocorrência(s) prevista(s)"
    )
    if indicadores.saldo_parcial:
        st.warning(
            "Existem ocorrências sem valor. O resumo considera apenas os "
            "valores conhecidos."
        )


def _render_painel_analitico_recorrencias(recorrencias, referencia):
    """Apresenta resumo mensal e um gráfico simples por categoria."""
    indicador_mensal = recurrence_analytics_service.calcular_indicador_mensal(
        recorrencias,
        referencia,
    )
    distribuicao_categoria = (
        recurrence_analytics_service.distribuir_despesas_por_categoria(
            recorrencias,
            referencia,
        )
    )

    _render_resumo_mensal_recorrencias(indicador_mensal)
    st.markdown("#### Despesas por categoria")
    _render_grafico_despesas_recorrentes(distribuicao_categoria)


@st.fragment
@medir_interacao("lista_recorrencias")
@medir_execucao("ui.lista_recorrencias")
def render_mobile_recurrence_list():
    st.markdown("### 🔄 Recorrências")

    recorrencias = _recorrencias_para_registros(
        recurrence_service.listar_recorrencias()
    )
    opcoes_tipo, opcoes_categoria, opcoes_pagamento = (
        _opcoes_filtros_analiticos(recorrencias)
    )
    with st.expander("Filtros da análise", expanded=False):
        tipo_analitico = st.selectbox(
            "Tipo",
            opcoes_tipo,
            key="recurrence_analytics_type_filter",
        )
        categoria_analitica = st.selectbox(
            "Categoria",
            opcoes_categoria,
            key="recurrence_analytics_category_filter",
        )
        pagamento_analitico = st.selectbox(
            "Forma de pagamento",
            opcoes_pagamento,
            key="recurrence_analytics_payment_filter",
        )

    recorrencias_analiticas = _filtrar_recorrencias_analiticas(
        recorrencias,
        tipo_analitico,
        categoria_analitica,
        pagamento_analitico,
    )
    _render_painel_analitico_recorrencias(
        recorrencias_analiticas,
        _data_referencia_local_aplicacao(),
    )
    st.divider()

    status_filtro = st.selectbox(
        "Filtrar status",
        list(_STATUS_POR_FILTRO),
        key="recurrence_status_filter",
    )
    busca = st.text_input(
        "🔍 Buscar recorrência",
        placeholder="Ex: internet, moradia...",
        key="recurrence_search",
    )

    filtradas = _filtrar_recorrencias(
        recorrencias_analiticas,
        status_filtro,
        busca,
    )
    ordenadas = _ordenar_recorrencias(filtradas)

    if not ordenadas:
        st.info("Nenhuma recorrência encontrada para esse filtro.")
        return

    for recorrencia in ordenadas:
        _render_recorrencia_card(recorrencia)
