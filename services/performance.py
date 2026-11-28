"""Instrumentação leve de duração para diagnóstico de performance.

Não registra argumentos, dados financeiros ou conteúdo de transações.
"""

from functools import wraps
import logging
from time import perf_counter


LOGGER = logging.getLogger("financeiro_pro.performance")
# Streamlit Cloud pode iniciar o logging em WARNING; force INFO neste logger.
LOGGER.setLevel(logging.INFO)


def medir_execucao(nome):
    """Registra duração e resultado de uma função sem expor seus argumentos."""
    def decorar(funcao):
        @wraps(funcao)
        def executar(*args, **kwargs):
            inicio = perf_counter()
            resultado = "ok"
            try:
                return funcao(*args, **kwargs)
            except Exception:
                resultado = "erro"
                raise
            finally:
                duracao_ms = (perf_counter() - inicio) * 1000
                LOGGER.info(
                    "[PERF] etapa=%s duracao_ms=%.2f resultado=%s",
                    nome,
                    duracao_ms,
                    resultado,
                )
        # Preserva a interface usada pelo cache do Streamlit (clear, etc.).
        for atributo in ("clear",):
            if hasattr(funcao, atributo):
                setattr(executar, atributo, getattr(funcao, atributo))
        return executar
    return decorar
