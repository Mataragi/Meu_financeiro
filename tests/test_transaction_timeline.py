from datetime import date

import pandas as pd

from services.timeline_service import (
    preparar_pendentes_por_vencimento,
    preparar_timeline_pagos,
)


def test_timeline_pagos_usa_data_liquidacao_e_nao_competencia():
    df = pd.DataFrame([
        {
            "id": 1, "descricao": "Conta paga em novembro", "status": "Pago",
            "data_liquidacao": "2026-11-18", "ano": 2026, "mes": "OUTUBRO",
        },
        {
            "id": 2, "descricao": "Conta paga em dezembro", "status": "Pago",
            "data_liquidacao": "2026-12-02", "ano": 2026, "mes": "NOVEMBRO",
        },
        {
            "id": 3, "descricao": "Pendente", "status": "Pendente",
            "data_liquidacao": None, "ano": 2026, "mes": "NOVEMBRO",
        },
    ])

    resultado, sem_data = preparar_timeline_pagos(df, 2026, "NOVEMBRO")

    assert resultado["id"].tolist() == [1]
    assert resultado.iloc[0]["_timeline_date"] == date(2026, 11, 18)
    assert sem_data == 0


def test_timeline_contabiliza_pago_legado_sem_data_sem_inventar_data():
    df = pd.DataFrame([
        {
            "id": 1, "status": "Pago", "data_liquidacao": None,
            "ano": 2026, "mes": "NOVEMBRO",
        },
        {
            "id": 2, "status": "Pago", "data_liquidacao": "2026-11-20",
            "ano": 2026, "mes": "OUTUBRO",
        },
    ])

    resultado, sem_data = preparar_timeline_pagos(df, 2026, "NOVEMBRO")

    assert resultado["id"].tolist() == [2]
    assert sem_data == 1


def test_timeline_pagos_ordena_mais_recentes_primeiro():
    df = pd.DataFrame([
        {"id": 1, "status": "Pago", "data_liquidacao": "2026-11-10"},
        {"id": 2, "status": "Pago", "data_liquidacao": "2026-11-25"},
    ])

    resultado, _ = preparar_timeline_pagos(df, 2026, "NOVEMBRO")

    assert resultado["id"].tolist() == [2, 1]


def test_pendentes_sao_ordenados_por_vencimento_crescente():
    df = pd.DataFrame([
        {
            "id": 1, "status": "Pendente", "ano": 2026,
            "mes": "NOVEMBRO", "vencimento": 28,
        },
        {
            "id": 2, "status": "Pendente", "ano": 2026,
            "mes": "NOVEMBRO", "vencimento": 5,
        },
        {
            "id": 3, "status": "Pago", "ano": 2026,
            "mes": "NOVEMBRO", "vencimento": 1,
        },
    ])

    resultado = preparar_pendentes_por_vencimento(df)

    assert resultado["id"].tolist() == [2, 1]
    assert resultado["_timeline_date"].tolist() == [
        date(2026, 11, 5),
        date(2026, 11, 28),
    ]


def test_vencimento_invalido_e_mantido_sem_data_no_fim():
    df = pd.DataFrame([
        {
            "id": 1, "status": "Pendente", "ano": 2026,
            "mes": "FEVEREIRO", "vencimento": None,
        },
        {
            "id": 2, "status": "Pendente", "ano": 2026,
            "mes": "FEVEREIRO", "vencimento": 31,
        },
    ])

    resultado = preparar_pendentes_por_vencimento(df)

    assert resultado["id"].tolist() == [2, 1]
    assert resultado.iloc[0]["_timeline_date"] == date(2026, 2, 28)
    assert pd.isna(resultado.iloc[1]["_timeline_date"])



def test_timeline_unificada_mescla_status_pela_data_de_referencia():
    from services.timeline_service import preparar_timeline_unificada

    df = pd.DataFrame([
        {
            "id": 1, "descricao": "Compra paga", "status": "Pago",
            "data_liquidacao": "2026-11-10", "data_transacao": "2026-10-29",
            "ano": 2026, "mes": "OUTUBRO", "vencimento": 5,
        },
        {
            "id": 2, "descricao": "Conta pendente", "status": "Pendente",
            "data_liquidacao": None, "data_transacao": "2026-11-02",
            "criado_em": "2026-11-12T08:30:00+00:00",
            "ano": 2026, "mes": "NOVEMBRO", "vencimento": 30,
        },
        {
            "id": 3, "descricao": "Compra paga em dezembro", "status": "Pago",
            "data_liquidacao": "2026-12-02", "data_transacao": "2026-11-28",
            "ano": 2026, "mes": "NOVEMBRO", "vencimento": 10,
        },
    ])

    resultado, sem_data = preparar_timeline_unificada(
        df, 2026, "NOVEMBRO", status_view="Todos"
    )

    assert resultado["id"].tolist() == [2, 1]
    assert resultado["_timeline_date"].tolist() == [
        date(2026, 11, 12),
        date(2026, 11, 10),
    ]
    assert sem_data == {"Pago": 0, "Pendente": 0}


def test_timeline_unificada_filtra_status_sem_alterar_data_de_referencia():
    from services.timeline_service import preparar_timeline_unificada

    df = pd.DataFrame([
        {
            "id": 1, "status": "Pago", "data_liquidacao": "2026-11-20",
            "data_transacao": "2026-11-01", "ano": 2026, "mes": "NOVEMBRO",
        },
        {
            "id": 2, "status": "Pendente", "data_liquidacao": None,
            "data_transacao": "2026-11-01", "criado_em": "2026-11-15T09:00:00+00:00",
            "ano": 2026, "mes": "NOVEMBRO",
        },
    ])

    pagos, _ = preparar_timeline_unificada(df, 2026, "NOVEMBRO", "Pagos")
    pendentes, _ = preparar_timeline_unificada(df, 2026, "NOVEMBRO", "Pendentes")

    assert pagos["id"].tolist() == [1]
    assert pagos.iloc[0]["_timeline_date"] == date(2026, 11, 20)
    assert pendentes["id"].tolist() == [2]
    assert pendentes.iloc[0]["_timeline_date"] == date(2026, 11, 15)


def test_timeline_unificada_preserva_registros_sem_data_no_grupo_final():
    from services.timeline_service import preparar_timeline_unificada

    df = pd.DataFrame([
        {
            "id": 1, "status": "Pago", "data_liquidacao": None,
            "data_transacao": "2026-10-20", "ano": 2026, "mes": "OUTUBRO",
        },
        {
            "id": 2, "status": "Pendente", "data_liquidacao": None,
            "data_transacao": None, "ano": 2026, "mes": "NOVEMBRO",
        },
        {
            "id": 3, "status": "Pendente", "data_liquidacao": None,
            "data_transacao": "2026-11-01", "criado_em": "2026-11-03T07:00:00+00:00",
            "ano": 2026, "mes": "NOVEMBRO",
        },
    ])

    resultado, sem_data = preparar_timeline_unificada(
        df, 2026, "NOVEMBRO", "Todos"
    )

    assert resultado["id"].tolist() == [3, 2]
    assert bool(resultado.iloc[-1]["_timeline_sem_data"]) is True
    assert sem_data == {"Pago": 0, "Pendente": 1}


def test_data_cadastro_considera_fuso_horario_de_sao_paulo():
    from services.timeline_service import _data_cadastro

    # 02:30 UTC ainda corresponde ao dia anterior no horário de São Paulo.
    assert _data_cadastro("2026-11-27T02:30:00+00:00") == date(2026, 11, 26)
    assert _data_cadastro("2026-11-27T03:30:00+00:00") == date(2026, 11, 27)


def test_timeline_unificada_com_mes_todos_mostra_todo_o_ano():
    from services.timeline_service import preparar_timeline_unificada

    df = pd.DataFrame([
        {
            "id": 1, "status": "Pago", "data_liquidacao": "2026-01-05",
            "ano": 2025, "mes": "DEZEMBRO",
        },
        {
            "id": 2, "status": "Pendente", "data_liquidacao": None,
            "data_transacao": "2026-11-01", "criado_em": "2026-11-12T08:30:00+00:00",
            "ano": 2026, "mes": "NOVEMBRO",
        },
    ])

    resultado, _ = preparar_timeline_unificada(df, 2026, "TODOS", "Todos")

    assert resultado["id"].tolist() == [2, 1]

def test_timeline_todos_respeita_competencia_dos_pendentes_cadastrados_em_lote():
    from services.timeline_service import preparar_timeline_unificada

    df = pd.DataFrame([
        {
            "id": 1, "descricao": "Parcela outubro", "status": "Pendente",
            "criado_em": "2026-11-10T10:00:00+00:00",
            "data_transacao": "2026-11-10", "ano": 2026, "mes": "OUTUBRO",
        },
        {
            "id": 2, "descricao": "Parcela novembro", "status": "Pendente",
            "criado_em": "2026-11-10T10:00:00+00:00",
            "data_transacao": "2026-11-10", "ano": 2026, "mes": "NOVEMBRO",
        },
        {
            "id": 3, "descricao": "Pagamento novembro", "status": "Pago",
            "data_liquidacao": "2026-11-12", "ano": 2026, "mes": "OUTUBRO",
        },
        {
            "id": 4, "descricao": "Pagamento outubro", "status": "Pago",
            "data_liquidacao": "2026-10-12", "ano": 2026, "mes": "OUTUBRO",
        },
    ])

    resultado, _ = preparar_timeline_unificada(
        df, 2026, "NOVEMBRO", status_view="Todos"
    )

    # Pendentes entram pela competência; pagos entram pela liquidação.
    assert resultado["id"].tolist() == [3, 2]

def test_pago_legado_sem_liquidacao_fica_na_competencia_sem_data_ficticia():
    from services.timeline_service import preparar_timeline_unificada

    df = pd.DataFrame([{
        "id": 10,
        "descricao": "Financiamento Carro",
        "status": "Pago",
        "data_liquidacao": None,
        "data_transacao": "2026-10-06",
        "ano": 2026,
        "mes": "NOVEMBRO",
    }])

    novembro, sem_data_novembro = preparar_timeline_unificada(
        df, 2026, "NOVEMBRO", "Todos"
    )
    outubro, sem_data_outubro = preparar_timeline_unificada(
        df, 2026, "OUTUBRO", "Todos"
    )

    assert novembro["id"].tolist() == [10]
    assert pd.isna(novembro.iloc[0]["_timeline_date"])
    assert novembro.iloc[0]["_timeline_date_source"] == "data_liquidacao_ausente"
    assert novembro.iloc[0]["_timeline_group_key"] == "__PAGO_SEM_DATA_LIQUIDACAO__"
    assert sem_data_novembro == {"Pago": 1, "Pendente": 0}
    assert outubro.empty
    assert sem_data_outubro == {"Pago": 0, "Pendente": 0}


def test_lote_legado_de_credito_permanece_na_competencia_da_fatura():
    from services.timeline_service import preparar_timeline_unificada

    df = pd.DataFrame([
        {
            "id": indice,
            "status": "Pago",
            "forma_pagamento": "Crédito",
            "data_liquidacao": None,
            "data_transacao": "2026-10-15",
            "ano": 2026,
            "mes": "NOVEMBRO",
        }
        for indice in range(1, 78)
    ])

    novembro, sem_data = preparar_timeline_unificada(
        df, 2026, "NOVEMBRO", "Todos"
    )
    outubro, _ = preparar_timeline_unificada(
        df, 2026, "OUTUBRO", "Todos"
    )

    assert len(novembro) == 77
    assert novembro["_timeline_date"].eq(date(2026, 11, 5)).all()
    assert novembro["_timeline_date_source"].eq("regra_credito_dia_05").all()
    assert sem_data == {"Pago": 0, "Pendente": 0}
    assert outubro.empty


def test_pago_legado_sem_liquidacao_e_sem_operacao_permanece_sem_data():
    from services.timeline_service import preparar_timeline_unificada

    df = pd.DataFrame([{
        "id": 11,
        "status": "Pago",
        "data_liquidacao": None,
        "data_transacao": None,
        "ano": 2026,
        "mes": "NOVEMBRO",
    }])

    resultado, sem_data = preparar_timeline_unificada(
        df, 2026, "NOVEMBRO", "Todos"
    )

    assert resultado["id"].tolist() == [11]
    assert bool(resultado.iloc[0]["_timeline_sem_data"]) is True
    assert sem_data == {"Pago": 1, "Pendente": 0}



def test_credito_pago_sem_liquidacao_usa_dia_cinco_da_competencia():
    from services.timeline_service import preparar_timeline_unificada

    df = pd.DataFrame([
        {
            "id": 1, "status": "Pago", "forma_pagamento": "Crédito",
            "data_liquidacao": None, "data_transacao": "2026-10-15",
            "ano": 2026, "mes": "NOVEMBRO",
        },
        {
            "id": 2, "status": "Pago", "forma_pagamento": "Cartão de Crédito",
            "data_liquidacao": None, "ano": 2026, "mes": "NOVEMBRO",
        },
    ])

    resultado, sem_data = preparar_timeline_unificada(
        df, 2026, "NOVEMBRO", "Todos"
    )

    assert resultado["id"].tolist() == [2, 1]
    assert resultado["_timeline_date"].tolist() == [
        date(2026, 11, 5), date(2026, 11, 5)
    ]
    assert resultado["_timeline_date_source"].tolist() == [
        "regra_credito_dia_05", "regra_credito_dia_05"
    ]
    assert resultado["_timeline_group_key"].tolist() == [
        "2026-11-05", "2026-11-05"
    ]
    assert resultado["_timeline_sem_data"].eq(False).all()
    assert sem_data == {"Pago": 0, "Pendente": 0}
    assert resultado.iloc[0]["data_liquidacao"] is None


def test_regra_dia_cinco_nao_afeta_nao_credito_ou_pendentes():
    from services.timeline_service import preparar_timeline_unificada

    df = pd.DataFrame([
        {
            "id": 1, "status": "Pago", "forma_pagamento": "Débito",
            "data_liquidacao": None, "ano": 2026, "mes": "NOVEMBRO",
        },
        {
            "id": 2, "status": "Pendente", "forma_pagamento": "Crédito",
            "data_liquidacao": None, "ano": 2026, "mes": "NOVEMBRO",
        },
    ])

    resultado, sem_data = preparar_timeline_unificada(
        df, 2026, "NOVEMBRO", "Todos"
    )

    assert resultado["id"].tolist() == [2, 1]
    assert resultado["_timeline_date"].isna().all()
    assert resultado["_timeline_date_source"].tolist() == [
        "criado_em_ausente", "data_liquidacao_ausente"
    ]
    assert sem_data == {"Pago": 1, "Pendente": 1}
