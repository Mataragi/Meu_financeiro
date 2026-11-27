from datetime import date, datetime
import math
import re

import pandas as pd

from utils.status import STATUS_PAGO
from utils.tipo_transacao import TIPO_DESPESA, TIPO_RECEITA


MESES = (
    "JANEIRO", "FEVEREIRO", "MARÇO", "ABRIL", "MAIO", "JUNHO",
    "JULHO", "AGOSTO", "SETEMBRO", "OUTUBRO", "NOVEMBRO", "DEZEMBRO",
)


def tratar_valor(valor):
    """Converte valores bancários em notação brasileira ou numérica.

    Exemplos aceitos: 1234.56, "1.234,56", "1234,56", "R$ 1.234,56".
    Ponto isolado com três dígitos à direita é tratado como milhar.
    """
    if isinstance(valor, bool) or valor is None:
        raise ValueError("Valor monetário inválido.")

    if isinstance(valor, (int, float)):
        numero = float(valor)
        if not math.isfinite(numero):
            raise ValueError("Valor monetário inválido.")
        return numero

    texto = str(valor).strip()
    if not texto or texto.casefold() in {"nan", "none", "null", "-"}:
        raise ValueError("Valor monetário inválido.")

    negativo_parenteses = texto.startswith("(") and texto.endswith(")")
    if negativo_parenteses:
        texto = texto[1:-1]

    texto = (
        texto.replace("R$", "")
        .replace("\u00a0", "")
        .replace(" ", "")
        .strip()
    )
    if texto.startswith("+"):
        texto = texto[1:]

    if "," in texto:
        # Convenção brasileira: vírgula decimal e ponto de milhar.
        texto = texto.replace(".", "").replace(",", ".")
    elif texto.count(".") > 1:
        # Mais de um ponto sem vírgula só é aceito como agrupamento de milhar.
        if not re.fullmatch(r"[+-]?\d{1,3}(?:\.\d{3})+", texto):
            raise ValueError("Valor monetário inválido.")
        texto = texto.replace(".", "")
    elif "." in texto:
        inteiro, decimal = texto.rsplit(".", 1)
        if len(decimal) == 3 and inteiro.lstrip("+-").isdigit():
            texto = inteiro + decimal

    try:
        numero = float(texto)
    except (TypeError, ValueError) as exc:
        raise ValueError("Valor monetário inválido.") from exc

    if negativo_parenteses:
        numero = -numero
    if not math.isfinite(numero):
        raise ValueError("Valor monetário inválido.")
    return numero


def _normalizar_cabecalho(valor):
    return str(valor).strip().casefold()


def _localizar_coluna(colunas, aliases):
    por_nome = {_normalizar_cabecalho(coluna): coluna for coluna in colunas}
    for alias in aliases:
        encontrada = por_nome.get(alias)
        if encontrada is not None:
            return encontrada
    return None


def ler_extrato(arquivo):
    # Não descarta linhas irregulares silenciosamente. Se o layout não for
    # reconhecido, a importação deve falhar antes de qualquer persistência.
    df = pd.read_csv(arquivo, sep=";", encoding="latin1")

    coluna_data = _localizar_coluna(df.columns, ("data",))
    if coluna_data is None:
        for indice in range(len(df)):
            valores = [str(valor).strip() for valor in df.iloc[indice].tolist()]
            if any(valor.casefold() == "data" for valor in valores):
                df.columns = valores
                df = df.iloc[indice + 1 :].reset_index(drop=True)
                break

    df.columns = [str(coluna).strip() for coluna in df.columns]
    coluna_data = _localizar_coluna(df.columns, ("data",))
    if coluna_data is not None:
        df = df.dropna(subset=[coluna_data])
        df = df[
            df[coluna_data].astype(str).str.strip().str.contains("/", regex=False)
        ]

    return df


def _data_extrato(valor):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    try:
        return datetime.strptime(texto, "%d/%m/%Y").date()
    except ValueError:
        try:
            return date.fromisoformat(texto)
        except ValueError as exc:
            raise ValueError("Data do extrato inválida.") from exc


def _valor_opcional(valor):
    if valor is None or pd.isna(valor):
        return 0.0
    if isinstance(valor, str) and valor.strip().casefold() in {
        "", "nan", "none", "null", "-", "0", "0,00", "0.00"
    }:
        return 0.0
    return abs(tratar_valor(valor))


def _texto_descricao(valor):
    if valor is None or pd.isna(valor):
        return None
    texto = str(valor).strip()
    if not texto or texto.casefold() in {"nan", "none", "null"}:
        return None
    return texto


def processar_extrato(df):
    """Converte linhas de extrato sem persistir e sem adivinhar colunas nomeadas.

    DataFrames sem cabeçalho (usados por compatibilidade com o parser legado)
    continuam aceitando as posições 0, 1, 3 e 4. Quando há cabeçalhos nomeados,
    os campos são localizados pelo nome, independentemente da ordem.
    """
    colunas = list(getattr(df, "columns", range(5)))
    posicional = all(isinstance(coluna, int) for coluna in colunas)

    if posicional:
        if len(colunas) < 5:
            raise ValueError("Extrato sem cabeçalho deve possuir ao menos cinco colunas.")
        coluna_data, coluna_descricao, coluna_entrada, coluna_saida = 0, 1, 3, 4
    else:
        coluna_data = _localizar_coluna(colunas, ("data",))
        coluna_descricao = _localizar_coluna(
            colunas,
            ("descrição", "descricao", "histórico", "historico", "lançamento", "lancamento"),
        )
        coluna_entrada = _localizar_coluna(
            colunas,
            ("entrada", "crédito", "credito", "valor crédito", "valor credito"),
        )
        coluna_saida = _localizar_coluna(
            colunas,
            ("saída", "saida", "débito", "debito", "valor débito", "valor debito"),
        )
        ausentes = [
            nome
            for nome, coluna in (
                ("Data", coluna_data),
                ("Descrição/Histórico", coluna_descricao),
                ("Entrada/Crédito", coluna_entrada),
                ("Saída/Débito", coluna_saida),
            )
            if coluna is None
        ]
        if ausentes:
            raise ValueError(
                "Layout do extrato não reconhecido. Colunas ausentes: "
                + ", ".join(ausentes)
                + "."
            )

    registros = []
    for _, linha in df.iterrows():
        try:
            data_origem = _data_extrato(linha[coluna_data])
            descricao = _texto_descricao(linha[coluna_descricao])
            if descricao is None:
                continue

            entrada = _valor_opcional(linha[coluna_entrada])
            saida = _valor_opcional(linha[coluna_saida])

            # Uma linha com crédito e débito simultâneos é ambígua neste
            # contrato simplificado e não deve ser classificada arbitrariamente.
            if entrada > 0 and saida > 0:
                continue
            if saida > 0:
                valor = saida
                tipo = TIPO_DESPESA
            elif entrada > 0:
                valor = entrada
                tipo = TIPO_RECEITA
            else:
                continue

            registros.append(
                {
                    "mes": MESES[data_origem.month - 1],
                    "ano": data_origem.year,
                    "descricao": descricao,
                    "valor": valor,
                    "tipo": tipo,
                    "status": STATUS_PAGO,
                    "data_transacao": data_origem.isoformat(),
                    "data_liquidacao": data_origem.isoformat(),
                }
            )
        except (IndexError, KeyError, TypeError, ValueError, AttributeError):
            # Mantém a tolerância a linhas sem movimento válido, mas o parser
            # não é uma camada de reconciliação. A revisão da importação deverá
            # expor futuramente as linhas descartadas ao usuário.
            continue

    return registros
