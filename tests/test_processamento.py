from io import StringIO

import pandas as pd
import pytest

from utils.processamento import ler_extrato, processar_extrato, tratar_valor
from utils.status import STATUS_PAGO


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("1.234,56", 1234.56),
        ("100,00", 100.0),
        ("100.00", 100.0),
        ("1.234", 1234.0),
        (100.0, 100.0),
    ],
)
def test_tratar_valor_brasileiro(valor, esperado):
    assert tratar_valor(valor) == esperado


def test_processar_extrato_identifica_entradas_saidas_e_ignora_linhas_vazias():
    df = pd.DataFrame(
        [
            ["01/04/2026", "Mercado", "", "0,00", "1.234,56"],
            ["02/04/2026", "Salário", "", "100,00", "0,00"],
            ["03/04/2026", "Sem valor", "", "0,00", "0,00"],
        ]
    )

    registros = processar_extrato(df)

    assert registros == [
        {
            "mes": "ABRIL",
            "ano": 2026,
            "descricao": "Mercado",
            "valor": 1234.56,
            "tipo": "Despesa",
            "status": STATUS_PAGO,
            "data_transacao": "2026-04-01",
            "data_liquidacao": "2026-04-01",
        },
        {
            "mes": "ABRIL",
            "ano": 2026,
            "descricao": "Salário",
            "valor": 100.0,
            "tipo": "Receita",
            "status": STATUS_PAGO,
            "data_transacao": "2026-04-02",
            "data_liquidacao": "2026-04-02",
        },
    ]


def test_processar_extrato_localiza_colunas_por_nome_independente_da_ordem():
    df = pd.DataFrame(
        [
            ["1.234,56", "01/04/2026", "Mercado", "0,00"],
            ["0,00", "02/04/2026", "Salário", "100.00"],
        ],
        columns=["Saída", "Data", "Descrição", "Entrada"],
    )

    registros = processar_extrato(df)

    assert [(item["descricao"], item["valor"], item["tipo"]) for item in registros] == [
        ("Mercado", 1234.56, "Despesa"),
        ("Salário", 100.0, "Receita"),
    ]


def test_processar_extrato_rejeita_layout_nomeado_sem_colunas_essenciais():
    df = pd.DataFrame(
        [["01/04/2026", "Mercado", "100,00"]],
        columns=["Data", "Descrição", "Valor"],
    )

    with pytest.raises(ValueError, match="Layout do extrato não reconhecido"):
        processar_extrato(df)


def test_processar_extrato_ignora_linha_com_entrada_e_saida_simultaneas():
    df = pd.DataFrame(
        [["01/04/2026", "Linha ambígua", "", "100,00", "50,00"]],
    )

    assert processar_extrato(df) == []


def test_processar_extrato_ignora_linha_invalida_sem_interromper_processamento():
    class DataFrameComLinhaInvalida:
        def iterrows(self):
            yield 0, pd.Series(["01/04/2026", "Incompleta"])
            yield 1, pd.Series(["02/04/2026", "Receita", "", "50,00", "0,00"])

    registros = processar_extrato(DataFrameComLinhaInvalida())

    assert registros == [
        {
            "mes": "ABRIL",
            "ano": 2026,
            "descricao": "Receita",
            "valor": 50.0,
            "tipo": "Receita",
            "status": STATUS_PAGO,
            "data_transacao": "2026-04-02",
            "data_liquidacao": "2026-04-02",
        }
    ]


def test_ler_extrato_encontra_cabecalho_data_fora_da_primeira_linha():
    arquivo = StringIO(
        "Relatório bancário;;;;\n"
        "Data;Descrição;Ignorar;Entrada;Saída\n"
        "01/04/2026;Salário;;100,00;0,00\n"
    )

    df = ler_extrato(arquivo)

    assert list(df.columns) == ["Data", "Descrição", "Ignorar", "Entrada", "Saída"]
    assert len(df) == 1
    assert df.iloc[0]["Descrição"] == "Salário"
