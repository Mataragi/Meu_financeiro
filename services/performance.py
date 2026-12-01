"""Instrumentação leve de duração para diagnóstico de performance.

Não registra argumentos, dados financeiros ou conteúdo de transações.
"""

from contextvars import ContextVar
from functools import wraps
from time import perf_counter


_INTERACAO_ATIVA = ContextVar("financeiro_pro_interacao", default=None)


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
                print(
                    f"[PERF] interacao={nome} duracao_ms={duracao_ms:.2f} "
                    f"consultas_supabase={contexto['consultas_supabase']} "
                    f"calculos={sum(contexto['calculos'].values())} "
                    f"detalhe_calculos={contexto['calculos']} "
                    f"resultado={resultado}",
                    flush=True,
                )

        return executar
    return decorar


def medir_execucao(nome):
    """Registra duração e resultado diretamente no stdout, sem expor argumentos."""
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
                print(
                    f"[PERF] etapa={nome} duracao_ms={duracao_ms:.2f} "
                    f"resultado={resultado}",
                    flush=True,
                )

        # Preserva a interface usada pelo cache do Streamlit (clear, etc.).
        for atributo in ("clear",):
            if hasattr(funcao, atributo):
                setattr(executar, atributo, getattr(funcao, atributo))
        return executar
    return decorar
