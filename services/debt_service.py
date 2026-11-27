from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from services import database
from services.cache import cache_data, invalidar_cache
from utils.status import normalizar_status, normalizar_status_para_persistencia


TIPOS_DIVIDA = frozenset({"Eu devo", "Me devem"})
CAMPOS_DIVIDA = frozenset({"pessoa", "descricao", "valor", "tipo", "status", "observacao"})
CAMPOS_OBRIGATORIOS = frozenset({"pessoa", "descricao", "valor", "tipo", "status"})


def _normalizar_texto(dados, campo):
    valor = dados[campo]
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"Informe {campo}.")
    return valor.strip()


def _normalizar_valor(valor):
    if valor is None or isinstance(valor, bool):
        raise ValueError("O valor da dívida deve ser maior que zero.")
    try:
        decimal = Decimal(str(valor)).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Valor da dívida inválido.") from exc
    if not decimal.is_finite() or decimal <= 0:
        raise ValueError("O valor da dívida deve ser finito e maior que zero.")
    return float(decimal)


def _normalizar_dados(dados, *, parcial=False):
    if not isinstance(dados, dict):
        raise ValueError("Os dados da dívida devem ser um objeto.")

    campos_desconhecidos = set(dados) - CAMPOS_DIVIDA
    if campos_desconhecidos:
        raise ValueError(
            "Campos não permitidos na dívida: "
            + ", ".join(sorted(campos_desconhecidos))
        )

    if not parcial:
        ausentes = CAMPOS_OBRIGATORIOS - set(dados)
        if ausentes:
            raise ValueError(
                "Campos obrigatórios ausentes: "
                + ", ".join(sorted(ausentes))
            )

    normalizados = {}
    for campo in ("pessoa", "descricao"):
        if campo in dados:
            normalizados[campo] = _normalizar_texto(dados, campo)

    if "valor" in dados:
        normalizados["valor"] = _normalizar_valor(dados["valor"])

    if "tipo" in dados:
        tipo = dados["tipo"]
        if tipo not in TIPOS_DIVIDA:
            raise ValueError("Tipo de dívida inválido. Use 'Eu devo' ou 'Me devem'.")
        normalizados["tipo"] = tipo

    if "status" in dados:
        normalizados["status"] = normalizar_status_para_persistencia(
            dados["status"]
        )

    if "observacao" in dados:
        observacao = dados["observacao"]
        if observacao is None:
            observacao = ""
        if not isinstance(observacao, str):
            raise ValueError("Observação inválida.")
        normalizados["observacao"] = observacao.strip()

    if parcial and not normalizados:
        raise ValueError("Informe ao menos um campo para atualizar.")

    return normalizados


def _normalizar_status_dataframe(df):
    if "status" in df.columns:
        df["status"] = df["status"].map(normalizar_status)
    return df


def inserir_divida_informal(dados):
    if not isinstance(dados, list) or not dados:
        raise ValueError("Informe ao menos uma dívida para cadastrar.")

    # Valida o lote inteiro antes de executar qualquer escrita.
    normalizados = [_normalizar_dados(dado) for dado in dados]
    database.inserir_divida_informal(normalizados)
    invalidar_cache(carregar_dividas_informais)


@cache_data(ttl=30)
def carregar_dividas_informais():
    return _normalizar_status_dataframe(database.carregar_dividas_informais())


def atualizar_divida_informal(id_divida, dados):
    if id_divida is None or id_divida == "":
        raise ValueError("Identificador da dívida inválido.")
    normalizados = _normalizar_dados(dados, parcial=True)
    database.atualizar_divida_informal(id_divida, normalizados)
    invalidar_cache(carregar_dividas_informais)


def excluir_divida_informal(id_divida):
    if id_divida is None or id_divida == "":
        raise ValueError("Identificador da dívida inválido.")
    database.excluir_divida_informal(id_divida)
    invalidar_cache(carregar_dividas_informais)
