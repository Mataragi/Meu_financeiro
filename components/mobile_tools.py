import pandas as pd
import streamlit as st

from services.logging_config import obter_logger, registrar_falha_segura
from services.transaction_service import (
    gerar_backup_transacoes,
    validar_backup_csv,
    restaurar_backup_historico,
)

LOGGER = obter_logger(__name__)


def render_mobile_tools():
    with st.expander("⚙️ Ferramentas"):
        st.subheader("💾 Backup de transações")
        st.caption(
            "O CSV inclui somente lançamentos da tabela de transações. "
            "Dívidas informais, regras de recorrência e saldo inicial não são incluídos."
        )
        preparar_backup = st.button(
            "📦 Gerar backup",
            key="preparar_backup_mobile",
            use_container_width=True,
        )

        # O backup é uma operação explícita. O expander executa seu conteúdo
        # em todo rerun, mesmo fechado; portanto, nunca gerar o CSV durante
        # a simples renderização da barra lateral.
        if not preparar_backup:
            st.session_state.pop("backup_transacoes_preparado_mobile", None)
        else:
            try:
                backup = gerar_backup_transacoes()
            except Exception as exc:
                registrar_falha_segura(
                    LOGGER,
                    "Falha ao gerar backup de transações.",
                    exc,
                )
                st.error(
                    "Não foi possível gerar o backup. Verifique a conexão e se o "
                    "contrato de exportação está atualizado com o banco de dados."
                )
                st.session_state.pop("backup_transacoes_preparado_mobile", None)
            else:
                if backup:
                    st.session_state["backup_transacoes_preparado_mobile"] = backup
                    st.success("Backup preparado. Faça o download abaixo.")
                else:
                    st.session_state.pop("backup_transacoes_preparado_mobile", None)
                    st.info("Nenhum dado disponível para gerar backup.")

        backup_preparado = st.session_state.get("backup_transacoes_preparado_mobile")
        if backup_preparado:
            st.download_button(
                "📥 Baixar backup",
                backup_preparado,
                "backup_financeiro_pro_v1.csv",
                use_container_width=True,
                on_click="ignore",
                key="baixar_backup_preparado_mobile",
            )

        st.divider()
        st.subheader("♻️ Restaurar backup de transações")
        st.warning(
            "A restauração só é permitida quando a tabela de transações está vazia. "
            "Ela não mescla nem sobrescreve dados existentes. Ocorrências recorrentes "
            "retornam como lançamentos históricos independentes; as regras de "
            "recorrência não acompanham este CSV."
        )
        arquivo_backup = st.file_uploader(
            "Upload do backup (.csv)",
            type="csv",
            key="restore_backup_mobile",
            max_upload_size=50,
        )

        if arquivo_backup:
            try:
                # Valida o lote inteiro antes de oferecer a ação de restauração.
                dados_validos = validar_backup_csv(arquivo_backup.getvalue())
            except (UnicodeDecodeError, ValueError) as exc:
                st.error(f"Arquivo de backup inválido: {exc}")
            else:
                st.caption(
                    f"{len(dados_validos)} lançamentos identificados. "
                    "A restauração será integral ou não será aplicada."
                )
                st.dataframe(pd.DataFrame(dados_validos).head(10), use_container_width=True)
                st.warning(
                    "IDs e datas de criação serão recriados. Ocorrências de "
                    "recorrência serão restauradas como lançamentos históricos "
                    "independentes."
                )

                if st.button("♻️ Restaurar Backup", use_container_width=True):
                    try:
                        quantidade = restaurar_backup_historico(dados_validos)
                    except ValueError as exc:
                        st.error(f"Backup não restaurado: {exc}")
                    except Exception as exc:
                        registrar_falha_segura(
                            LOGGER,
                            "Falha ao restaurar backup de transações.",
                            exc,
                        )
                        st.error(
                            "Não foi possível confirmar a conclusão da restauração. "
                            "Antes de tentar novamente, verifique se a tabela de "
                            "transações continua vazia: uma falha de comunicação "
                            "pode acontecer depois de o banco concluir a operação."
                        )
                    else:
                        st.success(f"{quantidade} registros restaurados 🚀")
                        st.rerun()