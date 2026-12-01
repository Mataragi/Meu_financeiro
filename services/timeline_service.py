"""Preparação de dados para a Timeline de movimentações do Financeiro Pro."""

from calendar import monthrange
from datetime import date
from zoneinfo import ZoneInfo

import pandas as pd

from utils.forma_pagamento import normalizar_forma_pagamento
from utils.status import STATUS_PAGO, STATUS_PENDENTE

from services.performance import medir_calculo


MESES_NUMERO = {
    "JANEIRO": 1,
    "FEVEREIRO": 2,
    "MARÇO": 3,
    "ABRIL": 4,
    "MAIO": 5,
    "JUNHO": 6,
    "JULHO": 7,
    "AGOSTO": 8,
    "SETEMBRO": 9,
    "OUTUBRO": 10,
    "NOVEMBRO": 11,
    "DEZEMBRO": 12,
}


def _data_iso(valor):
    if valor is None or pd.isna(valor):
        return None
    try:
        return date.fromisoformat(str(valor)[:10])
    except (TypeError, ValueError):
        return None


def _data_cadastro(valor):
    """Converte criado_em para a data civil de São Paulo."""
    if valor is None or pd.isna(valor):
        return None
    try:
        instante = pd.Timestamp(valor)
        if instante.tzinfo is not None:
            instante = instante.tz_convert(ZoneInfo("America/Sao_Paulo"))
        return instante.date()
    except (TypeError, ValueError, OverflowError):
        return None


def _data_vencimento(registro):
    """Monta a data prevista a partir da competência e do dia de vencimento."""
    try:
        ano = int(registro.get("ano"))
        mes = MESES_NUMERO[str(registro.get("mes")).strip().upper()]
        dia = int(float(registro.get("vencimento")))
        ultimo_dia = monthrange(ano, mes)[1]
        if dia < 1:
            return None
        return date(ano, mes, min(dia, ultimo_dia))
    except (TypeError, ValueError, KeyError, OverflowError):
        return None


def preparar_timeline_pagos(df_historico, ano, mes):
    """Retorna pagos pela data efetiva; pagos legados sem data são contabilizados."""
    colunas = list(df_historico.columns)
    if "_timeline_date" not in colunas:
        colunas.append("_timeline_date")
    if df_historico.empty:
        return pd.DataFrame(columns=colunas), 0

    dados = df_historico.copy()
    if "status" not in dados.columns or "data_liquidacao" not in dados.columns:
        return pd.DataFrame(columns=colunas), 0

    dados = dados[dados["status"] == STATUS_PAGO].copy()
    datas = dados["data_liquidacao"].map(_data_iso)
    sem_data_mask = datas.isna()
    if ano is not None and "ano" in dados.columns:
        sem_data_mask &= pd.to_numeric(dados["ano"], errors="coerce") == int(ano)
    if mes in MESES_NUMERO and "mes" in dados.columns:
        sem_data_mask &= dados["mes"].astype(str).str.strip().str.upper() == mes
    sem_data = int(sem_data_mask.sum())
    dados = dados.loc[datas.notna()].copy()
    dados["_timeline_date"] = datas[datas.notna()]

    if ano is not None:
        dados = dados[dados["_timeline_date"].map(lambda valor: valor.year == int(ano))]
    if mes in MESES_NUMERO:
        numero_mes = MESES_NUMERO[mes]
        dados = dados[dados["_timeline_date"].map(lambda valor: valor.month == numero_mes)]

    dados = dados.sort_values(
        by=["_timeline_date", "id"] if "id" in dados.columns else ["_timeline_date"],
        ascending=False,
        kind="stable",
    )
    return dados, sem_data


def preparar_pendentes_por_vencimento(df_competencia):
    """Retorna somente pendentes, ordenados por vencimento crescente."""
    colunas = list(df_competencia.columns)
    if "_timeline_date" not in colunas:
        colunas.append("_timeline_date")
    if df_competencia.empty or "status" not in df_competencia.columns:
        return pd.DataFrame(columns=colunas)

    dados = df_competencia[df_competencia["status"] == STATUS_PENDENTE].copy()
    dados["_timeline_date"] = dados.apply(_data_vencimento, axis=1)
    dados["_timeline_sem_data"] = dados["_timeline_date"].isna()
    ordenacao = ["_timeline_sem_data", "_timeline_date"]
    if "id" in dados.columns:
        ordenacao.append("id")
    dados = dados.sort_values(
        by=ordenacao,
        ascending=[True, True] + ([True] if "id" in dados.columns else []),
        kind="stable",
        na_position="last",
    )
    return dados


@medir_calculo("preparar_timeline")
def preparar_timeline_unificada(df_historico, ano, mes, status_view="Todos"):
    """Combina eventos realizados e obrigações previstas sem confundir datas.

    Pagos com data_liquidacao são filtrados e posicionados pela liquidação.
    Pagos legados sem data_liquidacao são preservados pela competência, em
    grupo separado e sem data cronológica. data_transacao nunca substitui
    a data efetiva do pagamento. Pendentes são filtrados pela competência e
    posicionados por criado_em (data civil de São Paulo).
    """
    colunas = list(df_historico.columns)
    for coluna in (
        "_timeline_date",
        "_timeline_date_source",
        "_timeline_due_date",
        "_timeline_sem_data",
        "_timeline_group_key",
    ):
        if coluna not in colunas:
            colunas.append(coluna)

    if df_historico.empty or "status" not in df_historico.columns:
        return pd.DataFrame(columns=colunas), {}

    dados = df_historico.copy()
    dados = dados[dados["status"].isin([STATUS_PAGO, STATUS_PENDENTE])].copy()

    status_alvo = {
        "Pagos": STATUS_PAGO,
        "Pendentes": STATUS_PENDENTE,
    }.get(status_view, status_view)
    if status_alvo in (STATUS_PAGO, STATUS_PENDENTE):
        dados = dados[dados["status"] == status_alvo].copy()

    def data_referencia(registro):
        if registro.get("status") == STATUS_PAGO:
            data_liquidacao = _data_iso(registro.get("data_liquidacao"))
            if data_liquidacao is not None:
                return data_liquidacao, "data_liquidacao"
            try:
                forma_pagamento = normalizar_forma_pagamento(
                    registro.get("forma_pagamento")
                )
            except ValueError:
                forma_pagamento = None
            if forma_pagamento == "Crédito":
                data_fatura = _data_vencimento(
                    {**registro, "vencimento": 5}
                )
                if data_fatura is not None:
                    return data_fatura, "regra_credito_dia_05"
            return None, "data_liquidacao_ausente"
        data_cadastro = _data_cadastro(registro.get("criado_em"))
        return data_cadastro, (
            "criado_em" if data_cadastro is not None else "criado_em_ausente"
        )

    referencias = dados.apply(data_referencia, axis=1)
    dados["_timeline_date"] = referencias.map(lambda item: item[0])
    dados["_timeline_date_source"] = referencias.map(lambda item: item[1])
    dados["_timeline_due_date"] = dados.apply(_data_vencimento, axis=1)
    dados["_timeline_sem_data"] = dados["_timeline_date"].isna()
    dados["_timeline_group_key"] = dados["_timeline_date"].map(
        lambda valor: valor.isoformat() if valor is not None else None
    )
    dados.loc[
        dados["_timeline_sem_data"] & dados["status"].eq(STATUS_PAGO),
        "_timeline_group_key",
    ] = "__PAGO_SEM_DATA_LIQUIDACAO__"
    dados.loc[
        dados["_timeline_sem_data"] & dados["status"].eq(STATUS_PENDENTE),
        "_timeline_group_key",
    ] = "__PENDENTE_SEM_DATA_CADASTRO__"

    ano_registro = (
        pd.to_numeric(dados["ano"], errors="coerce")
        if "ano" in dados.columns
        else pd.Series(index=dados.index, dtype="float64")
    )
    mes_registro = (
        dados["mes"].astype(str).str.strip().str.upper()
        if "mes" in dados.columns
        else pd.Series(index=dados.index, dtype="object")
    )
    filtro_ano_competencia = (
        ano_registro.eq(int(ano)) if ano is not None
        else pd.Series(True, index=dados.index)
    )
    filtro_mes_competencia = (
        mes_registro.eq(str(mes).strip().upper())
        if mes in MESES_NUMERO
        else pd.Series(True, index=dados.index)
    )
    filtro_competencia = filtro_ano_competencia & filtro_mes_competencia

    filtro_data_evento = pd.Series(True, index=dados.index)
    com_data_mask = ~dados["_timeline_sem_data"]
    if ano is not None:
        filtro_data_evento &= dados["_timeline_date"].map(
            lambda valor: valor.year == int(ano) if valor is not None else False
        )
    if mes in MESES_NUMERO:
        numero_mes = MESES_NUMERO[mes]
        filtro_data_evento &= dados["_timeline_date"].map(
            lambda valor: valor.month == numero_mes if valor is not None else False
        )

    filtro_periodo = pd.Series(False, index=dados.index)
    pagos_mask = dados["status"].eq(STATUS_PAGO)
    pendentes_mask = dados["status"].eq(STATUS_PENDENTE)
    filtro_periodo.loc[pagos_mask] = (
        filtro_data_evento.loc[pagos_mask] & com_data_mask.loc[pagos_mask]
    ) | (
        dados["_timeline_sem_data"].loc[pagos_mask]
        & filtro_competencia.loc[pagos_mask]
    )
    filtro_periodo.loc[pendentes_mask] = filtro_competencia.loc[pendentes_mask]

    dados = dados.loc[filtro_periodo].copy()
    sem_data = dados.loc[dados["_timeline_sem_data"]].copy()
    ordenacao = ["_timeline_sem_data", "_timeline_date"]
    crescente = [True, False]
    if "id" in dados.columns:
        ordenacao.append("id")
        crescente.append(False)
    dados = dados.sort_values(
        by=ordenacao,
        ascending=crescente,
        kind="stable",
        na_position="last",
    )
    contagem_sem_data = {
        status: int((sem_data["status"] == status).sum())
        for status in (STATUS_PAGO, STATUS_PENDENTE)
    }
    return dados, contagem_sem_data
