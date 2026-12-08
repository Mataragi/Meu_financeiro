"""Configuração e utilitários de logging do Financeiro Pro."""

import logging


LOGGER_NAMESPACE = "financeiro_pro"
_HANDLER_MARKER = "_financeiro_pro_handler"


def configurar_logging() -> logging.Logger:
    """Configura um logger próprio, sem duplicar handlers em reruns Streamlit."""
    logger = logging.getLogger(LOGGER_NAMESPACE)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    possui_handler_proprio = any(
        getattr(handler, _HANDLER_MARKER, False) for handler in logger.handlers
    )
    if not possui_handler_proprio:
        handler = logging.StreamHandler()
        handler.setLevel(logging.INFO)
        handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s %(levelname)s [%(name)s] %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )
        setattr(handler, _HANDLER_MARKER, True)
        logger.addHandler(handler)

    return logger


def obter_logger(nome: str) -> logging.Logger:
    """Retorna um logger isolado no namespace da aplicação."""
    nome = str(nome).strip().strip(".").strip()
    if not nome:
        raise ValueError("O nome do logger é obrigatório.")
    return logging.getLogger(f"{LOGGER_NAMESPACE}.{nome}")


def registrar_falha_segura(
    logger: logging.Logger, mensagem: str, erro: BaseException
) -> None:
    """Registra tipo e frames da falha sem expor a mensagem da exceção.

    Mensagens de clientes HTTP/PostgREST podem conter detalhes de consultas,
    respostas remotas ou dados do usuário. Por isso, não usamos logger.exception
    nem formatamos str(erro) neste caminho.
    """
    frames = []
    quadro = erro.__traceback__
    while quadro is not None:
        codigo = quadro.tb_frame.f_code
        frames.append(
            f"arquivo={codigo.co_filename} funcao={codigo.co_name} "
            f"linha={quadro.tb_lineno}"
        )
        quadro = quadro.tb_next

    detalhe_frames = "\n".join(frames)
    logger.error(
        "%s tipo=%s%s",
        mensagem,
        type(erro).__name__,
        f"\n{detalhe_frames}" if detalhe_frames else "",
    )
