from streamlit.testing.v1 import AppTest

from components import mobile_tools


def _app():
    script = (
        "import streamlit as st\n"
        "from components.mobile_tools import render_mobile_tools\n"
        "render_mobile_tools()\n"
        "st.button('Interação independente', key='interacao_independente')\n"
    )
    return AppTest.from_string(script)


def test_backup_nao_e_gerado_durante_renderizacao_normal(monkeypatch):
    gerar = []
    monkeypatch.setattr(
        mobile_tools,
        "gerar_backup_transacoes",
        lambda: gerar.append("gerado") or b"backup-csv",
    )

    app = _app().run()

    assert gerar == []
    assert app.button("preparar_backup_mobile").label == "📦 Gerar backup"


def test_backup_e_gerado_somente_apos_acao_explicita(monkeypatch):
    gerar = []
    monkeypatch.setattr(
        mobile_tools,
        "gerar_backup_transacoes",
        lambda: gerar.append("gerado") or b"backup-csv",
    )

    app = _app().run()
    app.button("preparar_backup_mobile").click().run()

    assert gerar == ["gerado"]
    assert app.get("download_button")
    assert app.get("download_button")[0].label == "📥 Baixar backup"


def test_snapshot_de_backup_e_descartado_no_proximo_rerun(monkeypatch):
    gerar = []
    monkeypatch.setattr(
        mobile_tools,
        "gerar_backup_transacoes",
        lambda: gerar.append("gerado") or b"backup-csv",
    )

    app = _app().run()
    app.button("preparar_backup_mobile").click().run()
    assert app.get("download_button")

    app.button("interacao_independente").click().run()

    assert gerar == ["gerado"]
    assert not app.get("download_button")


def test_backup_vazio_mantem_mensagem_sem_download(monkeypatch):
    monkeypatch.setattr(
        mobile_tools,
        "gerar_backup_transacoes",
        lambda: None,
    )

    app = _app().run()
    app.button("preparar_backup_mobile").click().run()

    assert not app.get("download_button")
    assert any("Nenhum dado disponível" in item.value for item in app.info)