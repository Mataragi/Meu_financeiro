"""Instrumentação leve de duração para diagnóstico de performance.

Não registra argumentos, dados financeiros ou conteúdo de transações.
"""

from contextvars import ContextVar
from functools import wraps
from time import perf_counter

from services.logging_config import obter_logger


_INTERACAO_ATIVA = ContextVar("financeiro_pro_interacao", default=None)
LOGGER = obter_logger(__name__)


def registrar_consulta_supabase():
    """Conta uma chamada real a execute() dentro da interação atual."""
    contexto = _INTERACAO_ATIVA.get()
    if contexto is not None:
        contexto["consultas_supabase"] += 1


def registrar_calculo(nome):
    """Conta uma execução de cálculo relevante na interação atual."""
    contexto = _INTERACAO_ATIVA.get()
    if contexto is not None:
        calculos = contexto["calculos"]
        calculos[nome] = calculos.get(nome, 0) + 1


def medir_calculo(nome):
    """Decorator para contar cálculos relevantes sem registrar dados."""
    def decorar(funcao):
        @wraps(funcao)
        def executar(*args, **kwargs):
            registrar_calculo(nome)
            return funcao(*args, **kwargs)
        return executar
    return decorar


def medir_interacao(nome):
    """Agrupa duração e chamadas Supabase de um rerun ou fragmento Streamlit.

    Chamadas aninhadas compartilham o contexto externo para que um rerun
    completo contabilize também os fragments renderizados nele.
    """
    def decorar(funcao):
        @wraps(funcao)
        def executar(*args, **kwargs):
            contexto_atual = _INTERACAO_ATIVA.get()
            if contexto_atual is not None:
                return funcao(*args, **kwargs)

            contexto = {"consultas_supabase": 0, "calculos": {}}
            token = _INTERACAO_ATIVA.set(contexto)
            inicio = perf_counter()
            resultado = "ok"
            try:
                return funcao(*args, **kwargs)
            except Exception:
                resultado = "erro"
                raise
            finally:
                duracao_ms = (perf_counter() - inicio) * 1000
                _INTERACAO_ATIVA.reset(token)
                LOGGER.info(
                    "[PERF] interacao=%s duracao_ms=%.2f consultas_supabase=%d "
                    "calculos=%d detalhe_calculos=%s resultado=%s",
                    nome,
                    duracao_ms,
                    contexto["consultas_supabase"],
                    sum(contexto["calculos"].values()),
                    contexto["calculos"],
                    resultado,
                )

        return executar
    return decorar


def medir_execucao(nome):
    """Registra duração e resultado no logger, sem expor argumentos."""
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
