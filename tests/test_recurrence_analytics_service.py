from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

from services import recurrence_analytics_service as analytics


def _recorrencia(**alteracoes):
    dados = {
        "id": 11,
        "descricao": "Internet",
        "valor": 100.0,
        "tipo": "Despesa",
        "categoria": "Utilidades",
        "forma_pagamento": "PIX",
        "dia_programado": 10,
        "periodicidade": "Mensal",
        "data_inicio": "2026-01-01",
        "data_fim": None,
        "status_recorrencia": "Ativa",
    }
    dados.update(alteracoes)
    return dados


def test_ocorrencia_do_mes_preserva_data_programada_e_competencia():
    ocorrencias = analytics.gerar_ocorrencias_do_mes_programado(
        [_recorrencia()],
        "2026-10",
    )

    assert len(ocorrencias) == 1
    ocorrencia = ocorrencias[0]
    assert ocorrencia.data_programada == date(2026, 10, 10)
    assert ocorrencia.competencia_ocorrencia == date(2026, 10, 1)
    assert ocorrencia.competencia_financeira == date(2026, 10, 1)
    assert ocorrencia.valor == Decimal("100.00")


@pytest.mark.parametrize("status", ["Pausada", "Cancelada"])
def test_ocorrencias_inativas_nao_sao_geradas(status):
    ocorrencias = analytics.gerar_ocorrencias_do_mes_programado(
        [_recorrencia(status_recorrencia=status)],
        date(2026, 10, 1),
    )

    assert ocorrencias == []


def test_vigencia_e_avaliada_pela_data_programada_com_limites_inclusivos():
    inicio_no_dia_seguinte = _recorrencia(data_inicio="2026-10-11")
    fim_no_dia_programado = _recorrencia(data_fim="2026-10-10")
    fim_no_dia_anterior = _recorrencia(data_fim="2026-10-09")

    assert analytics.gerar_ocorrencias_do_mes_programado(
        [inicio_no_dia_seguinte],
        "2026-10",
    ) == []
    assert len(
        analytics.gerar_ocorrencias_do_mes_programado(
            [fim_no_dia_programado],
            "2026-10",
        )
    ) == 1
    assert analytics.gerar_ocorrencias_do_mes_programado(
        [fim_no_dia_anterior],
        "2026-10",
    ) == []


@pytest.mark.parametrize(
    ("ano", "mes", "dia", "esperado"),
    [
        (2025, 2, 31, date(2025, 2, 28)),
        (2024, 2, 31, date(2024, 2, 29)),
        (2025, 2, 29, date(2025, 2, 28)),
        (2024, 2, 29, date(2024, 2, 29)),
        (2026, 4, 30, date(2026, 4, 30)),
    ],
)
def test_dia_programado_e_limitado_ao_ultimo_dia_do_mes(
    ano,
    mes,
    dia,
    esperado,
):
    ocorrencias = analytics.gerar_ocorrencias_do_mes_programado(
        [
            _recorrencia(
                dia_programado=dia,
                data_inicio=date(ano, 1, 1),
            )
        ],
        date(ano, mes, 1),
    )

    assert len(ocorrencias) == 1
    assert ocorrencias[0].data_programada == esperado


@pytest.mark.parametrize(
    ("dia", "esperado"),
    [
        (1, date(2026, 12, 1)),
        (4, date(2026, 12, 1)),
        (5, date(2027, 1, 1)),
        (31, date(2027, 1, 1)),
    ],
)
def test_credito_usa_competencia_da_fatura(dia, esperado):
    ocorrencias = analytics.gerar_ocorrencias_do_mes_programado(
        [
            _recorrencia(
                dia_programado=dia,
                forma_pagamento="Crédito",
                data_inicio="2026-01-01",
            )
        ],
        "2026-12",
    )

    assert len(ocorrencias) == 1
    assert ocorrencias[0].competencia_financeira == esperado


def test_projecao_de_janeiro_busca_ocorrencia_de_credito_em_dezembro():
    recorrencias = [
        _recorrencia(
            id=1,
            dia_programado=9,
            forma_pagamento="Crédito",
            data_inicio="2026-12-09",
        ),
        _recorrencia(
            id=2,
            dia_programado=9,
            forma_pagamento="PIX",
            data_inicio="2026-12-09",
            data_fim="2026-12-09",
        ),
    ]

    ocorrencias = analytics.gerar_ocorrencias_por_competencia_financeira(
        recorrencias,
        date(2027, 1, 1),
        date(2027, 1, 1),
    )

    assert [ocorrencia.recorrencia_id for ocorrencia in ocorrencias] == [1]
    assert ocorrencias[0].data_programada == date(2026, 12, 9)
    assert ocorrencias[0].competencia_financeira == date(2027, 1, 1)


def test_projecao_anual_nao_duplica_ocorrencia_na_virada():
    ocorrencias = analytics.gerar_ocorrencias_por_competencia_financeira(
        [
            _recorrencia(
                dia_programado=9,
                forma_pagamento="Crédito",
                data_inicio="2026-12-09",
            )
        ],
        "2026-12",
        "2027-01",
    )

    assert len(ocorrencias) == 1
    assert ocorrencias[0].competencia_ocorrencia == date(2026, 12, 1)
    assert ocorrencias[0].competencia_financeira == date(2027, 1, 1)


def test_forma_de_pagamento_diferente_de_credito_mantem_mes_programado():
    ocorrencias = analytics.gerar_ocorrencias_por_competencia_financeira(
        [_recorrencia(forma_pagamento="PIX", dia_programado=31)],
        "2026-10",
        "2026-10",
    )

    assert len(ocorrencias) == 1
    assert ocorrencias[0].competencia_financeira == date(2026, 10, 1)


def test_dataframe_de_listar_recorrencias_e_aceito():
    recorrencias = pd.DataFrame(
        [_recorrencia(valor=125.5), _recorrencia(id=12, valor=None)]
    )

    ocorrencias = analytics.gerar_ocorrencias_do_mes_programado(
        recorrencias,
        "2026-10",
    )

    assert [ocorrencia.valor for ocorrencia in ocorrencias] == [
        Decimal("125.50"),
        None,
    ]


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        (None, None),
        ("", None),
        (float("nan"), None),
        (100, Decimal("100.00")),
        (100.125, Decimal("100.13")),
        (Decimal("0.10"), Decimal("0.10")),
    ],
)
def test_valor_monetario_e_normalizado_para_decimal(valor, esperado):
    assert analytics.normalizar_valor_recorrencia(valor) == esperado


@pytest.mark.parametrize("valor", [True, False, 0, -1, "abc", float("inf"), Decimal("NaN")])
def test_valor_monetario_invalido_e_rejeitado(valor):
    with pytest.raises(ValueError, match="Valor da recorrência"):
        analytics.normalizar_valor_recorrencia(valor)


def test_intervalo_de_competencias_invertido_e_rejeitado():
    with pytest.raises(ValueError, match="final não pode ser anterior"):
        analytics.gerar_ocorrencias_por_competencia_financeira(
            [_recorrencia()],
            "2027-02",
            "2027-01",
        )


def test_normalizacao_de_competencia_rejeita_texto_invalido():
    with pytest.raises(ValueError, match="Competência"):
        analytics.normalizar_competencia_mensal("2026/10")


def test_indicador_mensal_calcula_receitas_despesas_saldo_e_parcialidade():
    recorrencias = [
        _recorrencia(id=1, tipo="Receita", valor=250.00),
        _recorrencia(id=2, tipo="Despesa", valor=80.10),
        _recorrencia(id=3, tipo="Despesa", valor=None),
        _recorrencia(id=4, status_recorrencia="Pausada", valor=900.00),
        _recorrencia(id=5, status_recorrencia="Cancelada", valor=700.00),
    ]

    indicadores = analytics.calcular_indicador_mensal(
        recorrencias,
        date(2026, 10, 25),
    )

    assert indicadores.competencia_inicio == date(2026, 10, 1)
    assert indicadores.competencia_fim == date(2026, 10, 1)
    assert indicadores.quantidade_regras == 3
    assert indicadores.quantidade_ocorrencias == 3
    assert indicadores.quantidade_ocorrencias_com_valor == 2
    assert indicadores.quantidade_ocorrencias_sem_valor == 1
    assert indicadores.quantidade_receitas == 1
    assert indicadores.quantidade_despesas == 2
    assert indicadores.quantidade_receitas_sem_valor == 0
    assert indicadores.quantidade_despesas_sem_valor == 1
    assert indicadores.receitas_conhecidas == Decimal("250.00")
    assert indicadores.despesas_conhecidas == Decimal("80.10")
    assert indicadores.saldo_conhecido == Decimal("169.90")
    assert indicadores.receitas_parciais is False
    assert indicadores.despesas_parciais is True
    assert indicadores.saldo_parcial is True


def test_indicador_mensal_de_credito_fica_no_mes_programado():
    indicadores = analytics.calcular_indicador_mensal(
        [
            _recorrencia(
                forma_pagamento="Crédito",
                dia_programado=9,
                valor=120,
            )
        ],
        "2026-12-02",
    )

    assert indicadores.competencia_inicio == date(2026, 12, 1)
    assert indicadores.despesas_conhecidas == Decimal("120.00")
    assert indicadores.quantidade_ocorrencias == 1


def test_indicador_mensal_sem_ocorrencias_retorna_zeros_conhecidos():
    indicadores = analytics.calcular_indicador_mensal(
        [_recorrencia(status_recorrencia="Pausada")],
        date(2026, 10, 1),
    )

    assert indicadores.quantidade_ocorrencias == 0
    assert indicadores.receitas_conhecidas == Decimal("0.00")
    assert indicadores.despesas_conhecidas == Decimal("0.00")
    assert indicadores.saldo_conhecido == Decimal("0.00")
    assert indicadores.saldo_parcial is False


def test_projecao_anual_futura_agrega_competencia_financeira_de_janeiro_a_dezembro():
    recorrencias = [
        _recorrencia(
            id=1,
            valor=80,
            forma_pagamento="Crédito",
            dia_programado=9,
            data_inicio="2026-12-09",
            data_fim="2026-12-09",
        ),
        _recorrencia(
            id=2,
            valor=100,
            forma_pagamento="PIX",
            dia_programado=10,
            data_inicio="2027-01-01",
            data_fim="2027-12-31",
        ),
        _recorrencia(
            id=3,
            valor=40,
            tipo="Receita",
            forma_pagamento="Débito",
            dia_programado=2,
            data_inicio="2027-01-01",
            data_fim="2027-12-31",
        ),
        _recorrencia(
            id=4,
            valor=999,
            forma_pagamento="PIX",
            data_inicio="2026-12-01",
            data_fim="2026-12-31",
        ),
        _recorrencia(
            id=5,
            valor=500,
            status_recorrencia="Pausada",
            data_inicio="2027-01-01",
        ),
    ]

    indicadores = analytics.calcular_projecao_anual(
        recorrencias,
        2027,
        date(2026, 12, 2),
    )

    assert indicadores.competencia_inicio == date(2027, 1, 1)
    assert indicadores.competencia_fim == date(2027, 12, 1)
    assert indicadores.quantidade_regras == 3
    assert indicadores.quantidade_ocorrencias == 25
    assert indicadores.quantidade_receitas == 12
    assert indicadores.quantidade_despesas == 13
    assert indicadores.receitas_conhecidas == Decimal("480.00")
    assert indicadores.despesas_conhecidas == Decimal("1280.00")
    assert indicadores.saldo_conhecido == Decimal("-800.00")
    assert indicadores.saldo_parcial is False


def test_projecao_do_ano_corrente_comeca_no_mes_de_referencia():
    recorrencias = [
        _recorrencia(
            id=1,
            valor=75,
            forma_pagamento="Crédito",
            dia_programado=9,
            data_inicio="2026-11-09",
            data_fim="2026-11-09",
        ),
        _recorrencia(
            id=2,
            valor=200,
            forma_pagamento="PIX",
            data_inicio="2026-11-01",
            data_fim="2026-11-30",
        ),
        _recorrencia(
            id=3,
            valor=100,
            forma_pagamento="PIX",
            dia_programado=20,
            data_inicio="2026-12-01",
        ),
        _recorrencia(
            id=4,
            valor=300,
            forma_pagamento="Crédito",
            dia_programado=9,
            data_inicio="2026-12-09",
        ),
    ]

    indicadores = analytics.calcular_projecao_anual(
        recorrencias,
        2026,
        date(2026, 12, 2),
    )

    assert indicadores.competencia_inicio == date(2026, 12, 1)
    assert indicadores.competencia_fim == date(2026, 12, 1)
    assert indicadores.quantidade_ocorrencias == 2
    assert indicadores.quantidade_regras == 2
    assert indicadores.despesas_conhecidas == Decimal("175.00")
    assert indicadores.despesas_parciais is False


def test_projecao_anual_contabiliza_valores_desconhecidos_sem_zero_silencioso():
    indicadores = analytics.calcular_projecao_anual(
        [
            _recorrencia(
                id=1,
                tipo="Receita",
                valor=None,
                data_inicio="2027-01-01",
                data_fim="2027-01-31",
            ),
            _recorrencia(
                id=2,
                tipo="Despesa",
                valor=50,
                data_inicio="2027-01-01",
                data_fim="2027-01-31",
            ),
        ],
        2027,
        date(2026, 12, 2),
    )

    assert indicadores.quantidade_ocorrencias_sem_valor == 1
    assert indicadores.quantidade_receitas_sem_valor == 1
    assert indicadores.receitas_conhecidas == Decimal("0.00")
    assert indicadores.despesas_conhecidas == Decimal("50.00")
    assert indicadores.saldo_conhecido == Decimal("-50.00")
    assert indicadores.receitas_parciais is True
    assert indicadores.despesas_parciais is False
    assert indicadores.saldo_parcial is True


@pytest.mark.parametrize(
    ("ano", "mensagem"),
    [
        (2025, "anos anteriores"),
        (2027.0, "Ano da projeção"),
        (True, "Ano da projeção"),
        (10000, "Ano da projeção"),
    ],
)
def test_projecao_anual_rejeita_ano_invalido_ou_passado(ano, mensagem):
    with pytest.raises(ValueError, match=mensagem):
        analytics.calcular_projecao_anual(
            [_recorrencia()],
            ano,
            date(2026, 10, 1),
        )


@pytest.mark.parametrize("referencia", ["2026/10/01", None, 20261001])
def test_indicador_mensal_rejeita_data_de_referencia_invalida(referencia):
    with pytest.raises(ValueError, match="Data de referência"):
        analytics.calcular_indicador_mensal([], referencia)


def test_projecao_anual_rejeita_tipo_de_transacao_desconhecido():
    with pytest.raises(ValueError, match="Tipo de recorrência inválido"):
        analytics.calcular_projecao_anual(
            [
                _recorrencia(
                    tipo="Transferência",
                    data_inicio="2027-01-01",
                    data_fim="2027-01-31",
                )
            ],
            2027,
            date(2026, 12, 2),
        )


def test_credito_pode_estar_no_mes_programado_e_na_competencia_seguinte():
    recorrencia = _recorrencia(
        forma_pagamento="Crédito",
        dia_programado=9,
        valor=120,
        data_inicio="2026-12-09",
        data_fim="2026-12-09",
    )

    mensal = analytics.calcular_indicador_mensal(
        [recorrencia],
        date(2026, 12, 2),
    )
    anual_seguinte = analytics.calcular_projecao_anual(
        [recorrencia],
        2027,
        date(2026, 12, 2),
    )

    assert mensal.competencia_inicio == date(2026, 12, 1)
    assert mensal.despesas_conhecidas == Decimal("120.00")
    assert anual_seguinte.competencia_inicio == date(2027, 1, 1)
    assert anual_seguinte.despesas_conhecidas == Decimal("120.00")


def test_projecao_anual_exclui_credito_que_pertence_a_fatura_do_ano_seguinte():
    indicadores = analytics.calcular_projecao_anual(
        [
            _recorrencia(
                forma_pagamento="Crédito",
                dia_programado=9,
                data_inicio="2027-12-09",
                data_fim="2027-12-09",
            )
        ],
        2027,
        date(2026, 12, 2),
    )

    assert indicadores.quantidade_ocorrencias == 0
    assert indicadores.despesas_conhecidas == Decimal("0.00")
    assert indicadores.saldo_parcial is False


def test_distribuicao_por_categoria_reconcilia_com_despesas_mensais():
    recorrencias = [
        _recorrencia(id=1, categoria="Moradia", valor=100),
        _recorrencia(id=2, categoria="Moradia", valor=None),
        _recorrencia(id=3, categoria="Mercado", valor=50),
        _recorrencia(id=4, categoria="Lazer & Presentes", valor=25),
        _recorrencia(id=5, categoria="Receita ignorada", tipo="Receita", valor=900),
        _recorrencia(id=6, categoria="Pausada", status_recorrencia="Pausada", valor=800),
    ]

    distribuicao = analytics.distribuir_despesas_por_categoria(
        recorrencias,
        date(2026, 10, 2),
    )
    indicadores = analytics.calcular_indicador_mensal(
        recorrencias,
        date(2026, 10, 2),
    )

    assert distribuicao.dimensao == "categoria"
    assert distribuicao.total_conhecido == indicadores.despesas_conhecidas
    assert distribuicao.total_conhecido == Decimal("175.00")
    assert distribuicao.quantidade_ocorrencias == 4
    assert distribuicao.quantidade_sem_valor == 1
    assert distribuicao.parcial is True
    itens = {item.chave: item for item in distribuicao.itens}
    assert itens["Moradia"].valor_conhecido == Decimal("100.00")
    assert itens["Moradia"].quantidade_ocorrencias == 2
    assert itens["Moradia"].quantidade_sem_valor == 1
    assert itens["Moradia"].percentual_conhecido == Decimal("57.14")
    assert itens["Mercado"].percentual_conhecido == Decimal("28.57")
    assert itens["Lazer & Presentes"].percentual_conhecido == Decimal("14.29")


def test_distribuicao_por_forma_preserva_valores_textuais_e_ausencias():
    recorrencias = [
        _recorrencia(id=1, forma_pagamento="PIX", valor=100),
        _recorrencia(id=2, forma_pagamento="Cartão legado", valor=40),
        _recorrencia(id=3, forma_pagamento="Crédito", valor=None),
        _recorrencia(id=4, forma_pagamento="", valor=10),
        _recorrencia(id=5, tipo="Receita", forma_pagamento="Dinheiro", valor=900),
    ]

    distribuicao = analytics.distribuir_despesas_por_forma_pagamento(
        recorrencias,
        "2026-10-02",
    )

    assert distribuicao.dimensao == "forma_pagamento"
    assert distribuicao.total_conhecido == Decimal("150.00")
    assert distribuicao.quantidade_ocorrencias == 4
    assert distribuicao.quantidade_sem_valor == 1
    itens = {item.chave: item for item in distribuicao.itens}
    assert set(itens) == {"PIX", "Cartão legado", "Crédito", "Não informado"}
    assert itens["Cartão legado"].valor_conhecido == Decimal("40.00")
    assert itens["Crédito"].quantidade_sem_valor == 1
    assert itens["Não informado"].valor_conhecido == Decimal("10.00")


def test_distribuicao_sem_despesas_retorna_lista_vazia_sem_divisao_por_zero():
    distribuicao = analytics.distribuir_despesas_por_categoria(
        [_recorrencia(tipo="Receita", valor=100)],
        date(2026, 10, 2),
    )

    assert distribuicao.itens == ()
    assert distribuicao.total_conhecido == Decimal("0.00")
    assert distribuicao.quantidade_ocorrencias == 0
    assert distribuicao.parcial is False


def test_serie_mensal_reconcilia_com_projecao_anual_incluindo_credito_anterior():
    recorrencias = [
        _recorrencia(
            id=1,
            forma_pagamento="Crédito",
            valor=20,
            dia_programado=9,
            data_inicio="2026-10-09",
        ),
        _recorrencia(
            id=2,
            forma_pagamento="PIX",
            valor=30,
            dia_programado=10,
            data_inicio="2026-11-10",
        ),
        _recorrencia(
            id=3,
            tipo="Receita",
            forma_pagamento="Débito",
            valor=10,
            dia_programado=2,
            data_inicio="2026-11-02",
        ),
        _recorrencia(
            id=4,
            forma_pagamento="Dinheiro",
            valor=None,
            dia_programado=15,
            data_inicio="2026-11-15",
            data_fim="2026-11-15",
        ),
    ]

    anual = analytics.calcular_projecao_anual(
        recorrencias,
        2026,
        date(2026, 11, 20),
    )
    serie = analytics.calcular_serie_mensal_projecao_anual(
        recorrencias,
        2026,
        date(2026, 11, 20),
    )

    assert [ponto.competencia for ponto in serie] == [
        date(2026, 11, 1),
        date(2026, 12, 1),
    ]
    assert [ponto.despesas_conhecidas for ponto in serie] == [
        Decimal("50.00"),
        Decimal("50.00"),
    ]
    assert [ponto.receitas_conhecidas for ponto in serie] == [
        Decimal("10.00"),
        Decimal("10.00"),
    ]
    assert [ponto.quantidade_ocorrencias_sem_valor for ponto in serie] == [1, 0]
    assert [ponto.saldo_parcial for ponto in serie] == [True, False]
    assert sum(
        (ponto.receitas_conhecidas for ponto in serie),
        Decimal("0.00"),
    ) == anual.receitas_conhecidas
    assert sum(
        (ponto.despesas_conhecidas for ponto in serie),
        Decimal("0.00"),
    ) == anual.despesas_conhecidas
    assert sum(
        (ponto.saldo_conhecido for ponto in serie),
        Decimal("0.00"),
    ) == anual.saldo_conhecido
    assert sum(
        ponto.quantidade_ocorrencias_sem_valor for ponto in serie
    ) == anual.quantidade_ocorrencias_sem_valor


def test_serie_mensal_mantem_meses_sem_ocorrencias_com_zeros_conhecidos():
    serie = analytics.calcular_serie_mensal_projecao_anual(
        [_recorrencia(data_inicio="2027-12-10")],
        2027,
        date(2026, 12, 2),
    )

    assert len(serie) == 12
    assert all(
        ponto.receitas_conhecidas == Decimal("0.00")
        and ponto.despesas_conhecidas == Decimal("0.00")
        and ponto.saldo_conhecido == Decimal("0.00")
        for ponto in serie[:-1]
    )
    assert serie[-1].despesas_conhecidas == Decimal("100.00")
    assert serie[-1].quantidade_ocorrencias == 1


def test_serie_mensal_do_ano_corrente_comeca_no_mes_de_referencia():
    serie = analytics.calcular_serie_mensal_projecao_anual(
        [_recorrencia(data_inicio="2026-01-10")],
        2026,
        date(2026, 10, 2),
    )

    assert len(serie) == 3
    assert [ponto.competencia for ponto in serie] == [
        date(2026, 10, 1),
        date(2026, 11, 1),
        date(2026, 12, 1),
    ]


def test_percentual_da_distribuicao_tem_duas_casas_decimais():
    distribuicao = analytics.distribuir_despesas_por_categoria(
        [
            _recorrencia(id=1, categoria="A", valor=1),
            _recorrencia(id=2, categoria="B", valor=1),
            _recorrencia(id=3, categoria="C", valor=1),
        ],
        date(2026, 10, 2),
    )

    assert {
        item.percentual_conhecido for item in distribuicao.itens
    } == {Decimal("33.33")}


def test_dataframe_com_textos_ausentes_usa_rotulos_explicitos_na_distribuicao():
    recorrencia = _recorrencia(
        categoria=float("nan"),
        forma_pagamento=float("nan"),
        valor=25,
    )
    distribuicao_categoria = analytics.distribuir_despesas_por_categoria(
        pd.DataFrame([recorrencia]),
        "2026-10-02",
    )
    distribuicao_forma = analytics.distribuir_despesas_por_forma_pagamento(
        pd.DataFrame([recorrencia]),
        "2026-10-02",
    )

    assert distribuicao_categoria.itens[0].chave == "Sem categoria"
    assert distribuicao_forma.itens[0].chave == "Não informado"


def test_alias_conhecido_de_credito_reutiliza_regra_da_fatura_sem_perder_rotulo():
    ocorrencias = analytics.gerar_ocorrencias_do_mes_programado(
        [
            _recorrencia(
                forma_pagamento="Cartão de Crédito",
                dia_programado=9,
                data_inicio="2026-12-09",
            )
        ],
        "2026-12",
    )

    assert len(ocorrencias) == 1
    assert ocorrencias[0].forma_pagamento == "Cartão de Crédito"
    assert ocorrencias[0].competencia_financeira == date(2027, 1, 1)


def test_distribuicao_so_com_valores_desconhecidos_nao_inventa_percentuais():
    distribuicao = analytics.distribuir_despesas_por_categoria(
        [
            _recorrencia(id=1, categoria="Moradia", valor=None),
            _recorrencia(id=2, categoria="Saúde", valor=None),
        ],
        date(2026, 10, 2),
    )

    assert distribuicao.total_conhecido == Decimal("0.00")
    assert distribuicao.parcial is True
    assert distribuicao.quantidade_sem_valor == 2
    assert all(
        item.percentual_conhecido is None
        for item in distribuicao.itens
    )


def test_previsao_financeira_inclui_ocorrencia_futura_nao_materializada():
    previsao = analytics.calcular_previsao_financeira_nao_materializada(
        [_recorrencia(dia_programado=15)],
        pd.DataFrame(),
        date(2026, 12, 31),
        hoje=date(2026, 12, 7),
    )

    assert previsao.receitas == Decimal("0.00")
    assert previsao.despesas == Decimal("100.00")
    assert previsao.quantidade_ocorrencias == 1
    assert previsao.quantidade_sem_valor == 0


def test_previsao_financeira_nao_duplica_ocorrencia_materializada():
    transacoes = pd.DataFrame(
        [{
            "recorrencia_id": 11,
            "competencia_ocorrencia": "2026-12-01",
            "valor": 75,
            "status": "Pendente",
        }]
    )

    previsao = analytics.calcular_previsao_financeira_nao_materializada(
        [_recorrencia(dia_programado=15, valor=100)],
        transacoes,
        date(2026, 12, 31),
        hoje=date(2026, 12, 7),
    )

    assert previsao.despesas == Decimal("0.00")
    assert previsao.quantidade_ocorrencias == 0


def test_previsao_financeira_usa_valor_da_transacao_materializada():
    transacoes = pd.DataFrame(
        [{
            "recorrencia_id": 11,
            "competencia_ocorrencia": "2026-12-01",
            "valor": 75,
            "status": "Pendente",
        }]
    )

    previsao = analytics.calcular_previsao_financeira_nao_materializada(
        [_recorrencia(dia_programado=15, valor=150)],
        transacoes,
        date(2026, 12, 31),
        hoje=date(2026, 12, 7),
    )

    # A regra não corrige nem complementa uma ocorrência já materializada.
    assert previsao.despesas == Decimal("0.00")


def test_previsao_financeira_preserva_valores_desconhecidos():
    previsao = analytics.calcular_previsao_financeira_nao_materializada(
        [
            _recorrencia(id=11, dia_programado=15, valor=100),
            _recorrencia(id=12, dia_programado=20, valor=None),
        ],
        pd.DataFrame(),
        date(2026, 12, 31),
        hoje=date(2026, 12, 7),
    )

    assert previsao.despesas == Decimal("100.00")
    assert previsao.quantidade_ocorrencias == 2
    assert previsao.quantidade_sem_valor == 1


def test_previsao_financeira_nao_reconstroi_competencia_financeira_passada():
    previsao = analytics.calcular_previsao_financeira_nao_materializada(
        [_recorrencia(
            dia_programado=5,
            data_inicio="2026-11-01",
            data_fim="2026-11-05",
        )],
        pd.DataFrame(),
        date(2026, 12, 31),
        hoje=date(2026, 12, 7),
    )

    assert previsao.despesas == Decimal("0.00")
    assert previsao.quantidade_ocorrencias == 0


def test_previsao_financeira_respeita_virada_de_ano_do_credito():
    recorrencia = _recorrencia(
        dia_programado=20,
        forma_pagamento="Crédito",
        data_inicio="2026-12-01",
    )

    dezembro = analytics.calcular_previsao_financeira_nao_materializada(
        [recorrencia],
        pd.DataFrame(),
        date(2026, 12, 31),
        hoje=date(2026, 12, 7),
    )
    janeiro = analytics.calcular_previsao_financeira_nao_materializada(
        [recorrencia],
        pd.DataFrame(),
        date(2027, 1, 31),
        hoje=date(2026, 12, 7),
    )

    assert dezembro.despesas == Decimal("0.00")
    assert janeiro.despesas == Decimal("100.00")
    assert janeiro.quantidade_ocorrencias == 1


def test_previsao_financeira_referencia_passada_nao_projeta_regras():
    previsao = analytics.calcular_previsao_financeira_nao_materializada(
        [_recorrencia(dia_programado=15)],
        pd.DataFrame(),
        date(2026, 11, 30),
        hoje=date(2026, 12, 7),
    )

    assert previsao.despesas == Decimal("0.00")
    assert previsao.quantidade_ocorrencias == 0


def test_previsao_financeira_inclui_ocorrencia_do_mes_ainda_nao_materializada():
    previsao = analytics.calcular_previsao_financeira_nao_materializada(
        [_recorrencia(dia_programado=5)],
        pd.DataFrame(),
        date(2026, 12, 31),
        hoje=date(2026, 12, 7),
    )

    assert previsao.despesas == Decimal("100.00")
    assert previsao.quantidade_ocorrencias == 1


def test_previsao_financeira_considera_credito_do_mes_anterior_na_fatura_atual():
    recorrencia = _recorrencia(
        dia_programado=20,
        forma_pagamento="Crédito",
        data_inicio="2026-11-01",
        data_fim="2026-11-30",
    )

    previsao = analytics.calcular_previsao_financeira_nao_materializada(
        [recorrencia],
        pd.DataFrame(),
        date(2026, 12, 31),
        hoje=date(2026, 12, 7),
    )

    assert previsao.despesas == Decimal("100.00")
    assert previsao.quantidade_ocorrencias == 1

def test_previsao_financeira_disponibiliza_itens_exatos_ainda_nao_materializados():
    transacoes = pd.DataFrame(
        [{
            "recorrencia_id": 11,
            "competencia_ocorrencia": "2026-12-01",
            "valor": 75,
            "status": "Pendente",
        }]
    )
    recorrencias = [
        _recorrencia(id=11, descricao="Já materializada", valor=100),
        _recorrencia(id=12, descricao="Sem valor", valor=None),
        _recorrencia(id=13, descricao="Outra conta", valor=50),
    ]

    previsao = analytics.calcular_previsao_financeira_nao_materializada(
        recorrencias,
        transacoes,
        date(2026, 12, 31),
        hoje=date(2026, 12, 7),
    )

    assert previsao.despesas == Decimal("50.00")
    assert previsao.quantidade_ocorrencias == 2
    assert previsao.quantidade_sem_valor == 1
    assert [item.recorrencia_id for item in previsao.itens] == [12, 13]
    assert [item.descricao for item in previsao.itens] == [
        "Sem valor",
        "Outra conta",
    ]
    assert previsao.itens[0].valor is None
    assert previsao.itens[1].valor == Decimal("50.00")
