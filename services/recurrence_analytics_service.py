"""Cálculos puros para análise de recorrências.

O serviço recebe regras já carregadas pela camada de recorrências e produz
ocorrências previstas. Não acessa Streamlit, banco de dados ou estado global.

A data programada determina a elegibilidade. A competência financeira é
calculada separadamente e pode avançar um mês para compras no Crédito.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import math

from services import recurrence_service, transaction_service
from utils.forma_pagamento import normalizar_forma_pagamento


_CENTAVOS = Decimal("0.01")


@dataclass(frozen=True)
class OcorrenciaRecorrente:
    """Ocorrência prevista com calendário programado e competência separados."""

    recorrencia_id: int | str | None
    descricao: str
    tipo: str
    categoria: str
    forma_pagamento: str
    valor: Decimal | None
    data_programada: date
    competencia_ocorrencia: date
    competencia_financeira: date


def normalizar_valor_recorrencia(valor) -> Decimal | None:
    """Converte valor conhecido para centavos; ausência continua sendo None."""
    if valor is None:
        return None
    if isinstance(valor, str) and not valor.strip():
        return None
    if isinstance(valor, float) and math.isnan(valor):
        return None
    if isinstance(valor, bool):
        raise ValueError("Valor da recorrência inválido.")

    try:
        decimal = Decimal(str(valor)).quantize(
            _CENTAVOS,
            rounding=ROUND_HALF_UP,
        )
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Valor da recorrência inválido.") from exc

    if not decimal.is_finite() or decimal <= 0:
        raise ValueError("Valor da recorrência deve ser maior que zero.")
    return decimal


def normalizar_competencia_mensal(valor, campo="competência") -> date:
    """Normaliza date/datetime ou texto YYYY-MM para o primeiro dia do mês."""
    if isinstance(valor, datetime):
        valor = valor.date()

    if isinstance(valor, date):
        return date(valor.year, valor.month, 1)

    if isinstance(valor, str):
        texto = valor.strip()
        partes = texto.split("-")
        if len(partes) == 2:
            try:
                ano, mes = (int(parte) for parte in partes)
                return date(ano, mes, 1)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{campo.capitalize()} inválida.") from exc

    raise ValueError(f"{campo.capitalize()} inválida. Use date ou YYYY-MM.")


def calcular_competencia_financeira(
    data_programada: date,
    forma_pagamento: str,
) -> date:
    """Retorna a competência financeira, reutilizando a regra central de Crédito."""
    if not isinstance(data_programada, date):
        raise ValueError("Data programada inválida.")

    try:
        forma_canonica = normalizar_forma_pagamento(forma_pagamento)
    except ValueError:
        # Valores históricos desconhecidos permanecem preservados como texto.
        forma_canonica = forma_pagamento

    if forma_canonica == "Crédito":
        mes, ano = transaction_service.calcular_competencia_credito(
            data_programada
        )
        numero_mes = transaction_service.MESES_ORDEM.index(mes) + 1
        return date(int(ano), numero_mes, 1)

    return date(data_programada.year, data_programada.month, 1)


def _normalizar_registros(recorrencias) -> list[Mapping]:
    if recorrencias is None:
        return []

    if hasattr(recorrencias, "to_dict"):
        registros = recorrencias.to_dict(orient="records")
    elif isinstance(recorrencias, Mapping):
        registros = [recorrencias]
    else:
        try:
            registros = list(recorrencias)
        except TypeError as exc:
            raise ValueError("Recorrências devem ser uma coleção de registros.") from exc

    if any(not isinstance(registro, Mapping) for registro in registros):
        raise ValueError("Cada recorrência deve ser um registro do tipo Mapping.")
    return registros


def _normalizar_texto_ocorrencia(valor) -> str:
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return ""
    return str(valor).strip()


def _criar_ocorrencia(recorrencia: Mapping, competencia_ocorrencia: date):
    if not recurrence_service.elegivel_para_competencia(
        recorrencia,
        competencia_ocorrencia,
    ):
        return None

    data_programada = recurrence_service.data_programada_no_periodo(
        recorrencia,
        competencia_ocorrencia,
    )
    forma_pagamento = _normalizar_texto_ocorrencia(
        recorrencia.get("forma_pagamento")
    )
    competencia_financeira = calcular_competencia_financeira(
        data_programada,
        forma_pagamento,
    )

    return OcorrenciaRecorrente(
        recorrencia_id=recorrencia.get("id"),
        descricao=_normalizar_texto_ocorrencia(recorrencia.get("descricao")),
        tipo=_normalizar_texto_ocorrencia(recorrencia.get("tipo")),
        categoria=_normalizar_texto_ocorrencia(recorrencia.get("categoria")),
        forma_pagamento=forma_pagamento,
        valor=normalizar_valor_recorrencia(recorrencia.get("valor")),
        data_programada=data_programada,
        competencia_ocorrencia=competencia_ocorrencia,
        competencia_financeira=competencia_financeira,
    )


def _somar_meses(competencia: date, quantidade: int) -> date:
    indice = competencia.year * 12 + competencia.month - 1 + quantidade
    ano, mes_zero_based = divmod(indice, 12)
    return date(ano, mes_zero_based + 1, 1)


def _iterar_competencias(inicio: date, fim: date):
    atual = inicio
    while atual <= fim:
        yield atual
        if (atual.year, atual.month) == (fim.year, fim.month):
            break
        atual = _somar_meses(atual, 1)


def gerar_ocorrencias_do_mes_programado(
    recorrencias,
    competencia_programada,
) -> list[OcorrenciaRecorrente]:
    """Gera as ocorrências elegíveis de um único mês-calendário programado."""
    competencia = normalizar_competencia_mensal(
        competencia_programada,
        campo="competência programada",
    )
    ocorrencias = []
    for recorrencia in _normalizar_registros(recorrencias):
        ocorrencia = _criar_ocorrencia(recorrencia, competencia)
        if ocorrencia is not None:
            ocorrencias.append(ocorrencia)

    return sorted(
        ocorrencias,
        key=lambda item: (
            item.data_programada,
            str(item.recorrencia_id or ""),
        ),
    )


def gerar_ocorrencias_por_competencia_financeira(
    recorrencias,
    competencia_inicio,
    competencia_fim,
) -> list[OcorrenciaRecorrente]:
    """Gera ocorrências cuja competência financeira está no intervalo inclusivo.

    A busca começa um mês antes do início solicitado porque uma ocorrência
    de Crédito programada a partir do dia 5 pertence à fatura do mês seguinte.
    """
    inicio = normalizar_competencia_mensal(
        competencia_inicio,
        campo="competência inicial",
    )
    fim = normalizar_competencia_mensal(
        competencia_fim,
        campo="competência final",
    )
    if fim < inicio:
        raise ValueError("A competência final não pode ser anterior à inicial.")

    primeiro_mes_candidato = (
        inicio
        if (inicio.year, inicio.month) == (1, 1)
        else _somar_meses(inicio, -1)
    )
    ocorrencias = []
    for recorrencia in _normalizar_registros(recorrencias):
        for competencia_ocorrencia in _iterar_competencias(
            primeiro_mes_candidato,
            fim,
        ):
            ocorrencia = _criar_ocorrencia(
                recorrencia,
                competencia_ocorrencia,
            )
            if ocorrencia is None:
                continue
            if inicio <= ocorrencia.competencia_financeira <= fim:
                ocorrencias.append(ocorrencia)

    return sorted(
        ocorrencias,
        key=lambda item: (
            item.competencia_financeira,
            item.data_programada,
            str(item.recorrencia_id or ""),
        ),
    )


@dataclass(frozen=True)
class PrevisaoFinanceiraRecorrencias:
    """Totais e ocorrências futuras ainda não materializadas."""

    receitas: Decimal
    despesas: Decimal
    quantidade_ocorrencias: int
    quantidade_sem_valor: int
    itens: tuple[OcorrenciaRecorrente, ...] = ()


def _id_recorrencia_para_chave(valor):
    if valor is None or isinstance(valor, bool):
        return None

    try:
        numero = Decimal(str(valor))
        if not numero.is_finite():
            return None
        if numero == numero.to_integral_value():
            return str(int(numero))
    except (InvalidOperation, TypeError, ValueError):
        pass

    texto = str(valor).strip()
    return texto or None


def _competencia_ocorrencia_para_chave(valor):
    if isinstance(valor, datetime):
        valor = valor.date()
    if isinstance(valor, date):
        return date(valor.year, valor.month, 1)
    if isinstance(valor, str):
        try:
            data = date.fromisoformat(valor.strip()[:10])
        except ValueError:
            return None
        return date(data.year, data.month, 1)
    return None


def _chave_ocorrencia_materializada(registro):
    id_normalizado = _id_recorrencia_para_chave(
        registro.get("recorrencia_id")
    )
    competencia = _competencia_ocorrencia_para_chave(
        registro.get("competencia_ocorrencia")
    )
    if id_normalizado is None or competencia is None:
        return None
    return id_normalizado, competencia


def calcular_previsao_financeira_nao_materializada(
    recorrencias,
    transacoes,
    referencia,
    hoje=None,
) -> PrevisaoFinanceiraRecorrencias:
    """Calcula compromissos futuros ainda não representados em transacoes.

    A previsão começa na competência financeira do mês local atual. Isso
    inclui ocorrências ainda não materializadas deste mês mesmo quando o
    dia programado já passou, além de compras do mês anterior que pertençam
    à fatura atual. Competências financeiras anteriores não são reconstruídas.
    Uma transação materializada, de qualquer status, sempre prevalece sobre
    a regra recorrente identificada pela mesma chave.
    """
    data_referencia = _normalizar_data_referencia(referencia)
    data_atual = _normalizar_data_referencia(hoje or date.today())
    zero = Decimal("0.00")

    if data_referencia < data_atual or recorrencias is None:
        return PrevisaoFinanceiraRecorrencias(zero, zero, 0, 0)

    competencia_inicio = date(data_atual.year, data_atual.month, 1)
    competencia_fim = date(data_referencia.year, data_referencia.month, 1)
    if competencia_fim < competencia_inicio:
        return PrevisaoFinanceiraRecorrencias(zero, zero, 0, 0)

    materializadas = {
        chave
        for registro in _normalizar_registros(transacoes)
        if (chave := _chave_ocorrencia_materializada(registro)) is not None
    }

    ocorrencias = gerar_ocorrencias_por_competencia_financeira(
        recorrencias,
        competencia_inicio,
        competencia_fim,
    )

    receitas = zero
    despesas = zero
    quantidade_sem_valor = 0
    quantidade_considerada = 0
    itens = []

    for ocorrencia in ocorrencias:
        chave = (
            _id_recorrencia_para_chave(ocorrencia.recorrencia_id),
            ocorrencia.competencia_ocorrencia,
        )
        if chave in materializadas:
            continue

        quantidade_considerada += 1
        itens.append(ocorrencia)
        if ocorrencia.valor is None:
            quantidade_sem_valor += 1
            continue

        if ocorrencia.tipo == "Receita":
            receitas += ocorrencia.valor
        elif ocorrencia.tipo == "Despesa":
            despesas += ocorrencia.valor
        else:
            raise ValueError(
                f"Tipo de recorrência inválido para projeção: {ocorrencia.tipo!r}."
            )

    return PrevisaoFinanceiraRecorrencias(
        receitas=receitas.quantize(_CENTAVOS, rounding=ROUND_HALF_UP),
        despesas=despesas.quantize(_CENTAVOS, rounding=ROUND_HALF_UP),
        quantidade_ocorrencias=quantidade_considerada,
        quantidade_sem_valor=quantidade_sem_valor,
        itens=tuple(itens),
    )


@dataclass(frozen=True)
class IndicadoresRecorrencia:
    """Totais conhecidos e contagens de ocorrências de um horizonte."""

    competencia_inicio: date
    competencia_fim: date
    quantidade_regras: int
    quantidade_ocorrencias: int
    quantidade_ocorrencias_com_valor: int
    quantidade_ocorrencias_sem_valor: int
    quantidade_receitas: int
    quantidade_despesas: int
    quantidade_receitas_sem_valor: int
    quantidade_despesas_sem_valor: int
    receitas_conhecidas: Decimal
    despesas_conhecidas: Decimal
    saldo_conhecido: Decimal
    receitas_parciais: bool
    despesas_parciais: bool
    saldo_parcial: bool


def _normalizar_data_referencia(valor) -> date:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        try:
            return date.fromisoformat(valor.strip())
        except ValueError as exc:
            raise ValueError("Data de referência inválida.") from exc
    raise ValueError("Data de referência inválida.")


def _normalizar_ano_projecao(ano) -> int:
    if isinstance(ano, bool):
        raise ValueError("Ano da projeção inválido.")
    try:
        normalizado = int(ano)
    except (TypeError, ValueError) as exc:
        raise ValueError("Ano da projeção inválido.") from exc
    if str(ano).strip() != str(normalizado) or not 1 <= normalizado <= 9999:
        raise ValueError("Ano da projeção inválido.")
    return normalizado


def _agregar_ocorrencias(
    ocorrencias: list[OcorrenciaRecorrente],
    competencia_inicio: date,
    competencia_fim: date,
) -> IndicadoresRecorrencia:
    receitas = Decimal("0.00")
    despesas = Decimal("0.00")
    quantidade_receitas = 0
    quantidade_despesas = 0
    quantidade_receitas_sem_valor = 0
    quantidade_despesas_sem_valor = 0
    quantidade_com_valor = 0
    chaves_regras = set()

    for indice, ocorrencia in enumerate(ocorrencias):
        if ocorrencia.tipo == "Receita":
            quantidade_receitas += 1
        elif ocorrencia.tipo == "Despesa":
            quantidade_despesas += 1
        else:
            raise ValueError(
                f"Tipo de recorrência inválido para análise: {ocorrencia.tipo!r}."
            )

        if ocorrencia.recorrencia_id is None:
            chaves_regras.add(("ocorrencia", indice))
        else:
            chaves_regras.add(("id", str(ocorrencia.recorrencia_id)))

        if ocorrencia.valor is None:
            if ocorrencia.tipo == "Receita":
                quantidade_receitas_sem_valor += 1
            else:
                quantidade_despesas_sem_valor += 1
            continue

        valor = normalizar_valor_recorrencia(ocorrencia.valor)
        if valor is None:
            raise RuntimeError("Valor conhecido foi normalizado como ausente.")
        quantidade_com_valor += 1
        if ocorrencia.tipo == "Receita":
            receitas += valor
        else:
            despesas += valor

    receitas = receitas.quantize(_CENTAVOS, rounding=ROUND_HALF_UP)
    despesas = despesas.quantize(_CENTAVOS, rounding=ROUND_HALF_UP)
    saldo = (receitas - despesas).quantize(
        _CENTAVOS,
        rounding=ROUND_HALF_UP,
    )
    receitas_parciais = quantidade_receitas_sem_valor > 0
    despesas_parciais = quantidade_despesas_sem_valor > 0

    return IndicadoresRecorrencia(
        competencia_inicio=competencia_inicio,
        competencia_fim=competencia_fim,
        quantidade_regras=len(chaves_regras),
        quantidade_ocorrencias=len(ocorrencias),
        quantidade_ocorrencias_com_valor=quantidade_com_valor,
        quantidade_ocorrencias_sem_valor=(
            quantidade_receitas_sem_valor + quantidade_despesas_sem_valor
        ),
        quantidade_receitas=quantidade_receitas,
        quantidade_despesas=quantidade_despesas,
        quantidade_receitas_sem_valor=quantidade_receitas_sem_valor,
        quantidade_despesas_sem_valor=quantidade_despesas_sem_valor,
        receitas_conhecidas=receitas,
        despesas_conhecidas=despesas,
        saldo_conhecido=saldo,
        receitas_parciais=receitas_parciais,
        despesas_parciais=despesas_parciais,
        saldo_parcial=receitas_parciais or despesas_parciais,
    )


def calcular_indicador_mensal(recorrencias, referencia) -> IndicadoresRecorrencia:
    """Calcula compromissos do mês da ocorrência programada.

    O indicador mensal segue o calendário programado. Para Crédito, portanto,
    ele não desloca o valor para a competência da fatura. Essa distinção é
    intencional e difere da projeção anual.
    """
    data_referencia = _normalizar_data_referencia(referencia)
    competencia = date(data_referencia.year, data_referencia.month, 1)
    ocorrencias = gerar_ocorrencias_do_mes_programado(
        recorrencias,
        competencia,
    )
    return _agregar_ocorrencias(ocorrencias, competencia, competencia)


def calcular_projecao_anual(
    recorrencias,
    ano,
    referencia,
) -> IndicadoresRecorrencia:
    """Calcula a projeção anual pelo mês/ano da competência financeira.

    No ano corrente, o horizonte começa na competência do mês de referência.
    Em anos futuros, começa em janeiro. A função exige a data de referência
    explicitamente, evitando dependência do relógio ou fuso do servidor.
    """
    inicio, fim = _intervalo_projecao_anual(ano, referencia)
    ocorrencias = gerar_ocorrencias_por_competencia_financeira(
        recorrencias,
        inicio,
        fim,
    )
    return _agregar_ocorrencias(ocorrencias, inicio, fim)


@dataclass(frozen=True)
class ItemDistribuicaoRecorrencia:
    """Grupo de despesas com participação calculada sobre valores conhecidos."""

    chave: str
    valor_conhecido: Decimal
    quantidade_ocorrencias: int
    quantidade_sem_valor: int
    percentual_conhecido: Decimal | None


@dataclass(frozen=True)
class DistribuicaoDespesasRecorrentes:
    """Distribuição das despesas de uma competência programada."""

    competencia: date
    dimensao: str
    itens: tuple[ItemDistribuicaoRecorrencia, ...]
    total_conhecido: Decimal
    quantidade_ocorrencias: int
    quantidade_sem_valor: int
    parcial: bool


@dataclass(frozen=True)
class PontoSerieMensalRecorrencia:
    """Indicadores conhecidos e contagens de um mês da projeção anual."""

    competencia: date
    receitas_conhecidas: Decimal
    despesas_conhecidas: Decimal
    saldo_conhecido: Decimal
    quantidade_ocorrencias: int
    quantidade_ocorrencias_sem_valor: int
    quantidade_receitas_sem_valor: int
    quantidade_despesas_sem_valor: int
    saldo_parcial: bool


def _intervalo_projecao_anual(ano, referencia) -> tuple[date, date]:
    data_referencia = _normalizar_data_referencia(referencia)
    ano_normalizado = _normalizar_ano_projecao(ano)
    if ano_normalizado < data_referencia.year:
        raise ValueError(
            "Não é permitido projetar anos anteriores à referência."
        )

    mes_inicio = (
        data_referencia.month
        if ano_normalizado == data_referencia.year
        else 1
    )
    return (
        date(ano_normalizado, mes_inicio, 1),
        date(ano_normalizado, 12, 1),
    )


def _rotulo_dimensao(ocorrencia: OcorrenciaRecorrente, dimensao: str) -> str:
    if dimensao == "categoria":
        return ocorrencia.categoria.strip() or "Sem categoria"
    if dimensao == "forma_pagamento":
        return ocorrencia.forma_pagamento.strip() or "Não informado"
    raise ValueError("Dimensão inválida. Use 'categoria' ou 'forma_pagamento'.")


def _distribuir_despesas(
    ocorrencias: list[OcorrenciaRecorrente],
    competencia: date,
    dimensao: str,
) -> DistribuicaoDespesasRecorrentes:
    grupos = {}
    total_conhecido = Decimal("0.00")
    quantidade_total = 0
    quantidade_sem_valor_total = 0

    for ocorrencia in ocorrencias:
        if ocorrencia.tipo != "Despesa":
            continue

        chave = _rotulo_dimensao(ocorrencia, dimensao)
        grupo = grupos.setdefault(
            chave,
            {
                "valor": Decimal("0.00"),
                "quantidade": 0,
                "sem_valor": 0,
            },
        )
        grupo["quantidade"] += 1
        quantidade_total += 1

        if ocorrencia.valor is None:
            grupo["sem_valor"] += 1
            quantidade_sem_valor_total += 1
            continue

        valor = normalizar_valor_recorrencia(ocorrencia.valor)
        if valor is None:
            raise RuntimeError("Valor conhecido foi normalizado como ausente.")
        grupo["valor"] += valor
        total_conhecido += valor

    total_conhecido = total_conhecido.quantize(
        _CENTAVOS,
        rounding=ROUND_HALF_UP,
    )

    itens = []
    for chave, grupo in grupos.items():
        valor = grupo["valor"].quantize(
            _CENTAVOS,
            rounding=ROUND_HALF_UP,
        )
        percentual = None
        if total_conhecido > 0:
            percentual = (
                valor * Decimal("100") / total_conhecido
            ).quantize(_CENTAVOS, rounding=ROUND_HALF_UP)

        itens.append(
            ItemDistribuicaoRecorrencia(
                chave=chave,
                valor_conhecido=valor,
                quantidade_ocorrencias=grupo["quantidade"],
                quantidade_sem_valor=grupo["sem_valor"],
                percentual_conhecido=percentual,
            )
        )

    itens.sort(key=lambda item: (-item.valor_conhecido, item.chave.casefold()))
    return DistribuicaoDespesasRecorrentes(
        competencia=competencia,
        dimensao=dimensao,
        itens=tuple(itens),
        total_conhecido=total_conhecido,
        quantidade_ocorrencias=quantidade_total,
        quantidade_sem_valor=quantidade_sem_valor_total,
        parcial=quantidade_sem_valor_total > 0,
    )


def distribuir_despesas_por_categoria(
    recorrencias,
    referencia,
) -> DistribuicaoDespesasRecorrentes:
    """Agrupa despesas do mês programado por categoria."""
    data_referencia = _normalizar_data_referencia(referencia)
    competencia = date(data_referencia.year, data_referencia.month, 1)
    ocorrencias = gerar_ocorrencias_do_mes_programado(
        recorrencias,
        competencia,
    )
    return _distribuir_despesas(ocorrencias, competencia, "categoria")


def distribuir_despesas_por_forma_pagamento(
    recorrencias,
    referencia,
) -> DistribuicaoDespesasRecorrentes:
    """Agrupa despesas do mês programado por forma de pagamento."""
    data_referencia = _normalizar_data_referencia(referencia)
    competencia = date(data_referencia.year, data_referencia.month, 1)
    ocorrencias = gerar_ocorrencias_do_mes_programado(
        recorrencias,
        competencia,
    )
    return _distribuir_despesas(ocorrencias, competencia, "forma_pagamento")


def calcular_serie_mensal_projecao_anual(
    recorrencias,
    ano,
    referencia,
) -> list[PontoSerieMensalRecorrencia]:
    """Retorna os indicadores conhecidos de cada competência do ano projetado.

    As ocorrências são geradas uma única vez para o horizonte completo e
    agrupadas pela competência financeira. Isso preserva o deslocamento do
    Crédito na virada do mês/ano e permite reconciliar a série com o resumo
    anual sem somar uma mesma ocorrência duas vezes.
    """
    inicio, fim = _intervalo_projecao_anual(ano, referencia)
    ocorrencias = gerar_ocorrencias_por_competencia_financeira(
        recorrencias,
        inicio,
        fim,
    )
    por_competencia = {}
    for ocorrencia in ocorrencias:
        por_competencia.setdefault(
            ocorrencia.competencia_financeira,
            [],
        ).append(ocorrencia)

    serie = []
    for competencia in _iterar_competencias(inicio, fim):
        indicadores = _agregar_ocorrencias(
            por_competencia.get(competencia, []),
            competencia,
            competencia,
        )
        serie.append(
            PontoSerieMensalRecorrencia(
                competencia=competencia,
                receitas_conhecidas=indicadores.receitas_conhecidas,
                despesas_conhecidas=indicadores.despesas_conhecidas,
                saldo_conhecido=indicadores.saldo_conhecido,
                quantidade_ocorrencias=indicadores.quantidade_ocorrencias,
                quantidade_ocorrencias_sem_valor=(
                    indicadores.quantidade_ocorrencias_sem_valor
                ),
                quantidade_receitas_sem_valor=(
                    indicadores.quantidade_receitas_sem_valor
                ),
                quantidade_despesas_sem_valor=(
                    indicadores.quantidade_despesas_sem_valor
                ),
                saldo_parcial=indicadores.saldo_parcial,
            )
        )
    return serie
