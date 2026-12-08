import logging
from io import StringIO

import pytest

from services.logging_config import (
    LOGGER_NAMESPACE,
    configurar_logging,
    obter_logger,
    registrar_falha_segura,
)


def test_obter_logger_aplica_namespace_da_aplicacao():
    logger = obter_logger("components.mobile_tools")
    assert logger.name == f"{LOGGER_NAMESPACE}.components.mobile_tools"


def test_obter_logger_rejeita_nome_vazio():
    with pytest.raises(ValueError, match="nome do logger"):
        obter_logger("  ..  ")


def test_configurar_logging_e_idempotente():
    logger = logging.getLogger(LOGGER_NAMESPACE)
    handlers_anteriores = list(logger.handlers)
    nivel_anterior = logger.level
    propagacao_anterior = logger.propagate
    try:
        configurar_logging()
        configurar_logging()
        handlers_proprios = [
            handler for handler in logger.handlers
            if getattr(handler, "_financeiro_pro_handler", False)
        ]
        assert len(handlers_proprios) == 1
        assert logger.level == logging.INFO
        assert logger.propagate is False
        assert handlers_proprios[0].level == logging.INFO
    finally:
        for handler in list(logger.handlers):
            if getattr(handler, "_financeiro_pro_handler", False):
                logger.removeHandler(handler)
                handler.close()
        logger.handlers[:] = handlers_anteriores
        logger.setLevel(nivel_anterior)
        logger.propagate = propagacao_anterior


def test_registrar_falha_segura_omite_mensagem_da_excecao_e_registra_frames():
    logger = obter_logger("tests.logging")
    stream = StringIO()
    handler = logging.StreamHandler(stream)
    nivel_anterior = logger.level
    propagacao_anterior = logger.propagate
    logger.addHandler(handler)
    logger.setLevel(logging.ERROR)
    logger.propagate = False
    try:
        try:
            raise RuntimeError("conteudo financeiro confidencial R$ 9876,54")
        except RuntimeError as exc:
            registrar_falha_segura(logger, "Falha controlada para teste.", exc)
        saida = stream.getvalue()
        assert "Falha controlada para teste." in saida
        assert "tipo=RuntimeError" in saida
        assert "Traceback" not in saida
        assert "conteudo financeiro confidencial" not in saida
        assert "R$ 9876,54" not in saida
        assert "test_registrar_falha_segura" in saida
    finally:
        logger.removeHandler(handler)
        handler.close()
        logger.setLevel(nivel_anterior)
        logger.propagate = propagacao_anterior
