"""Instrumentação leve de duração para diagnóstico de performance.

Não registra argumentos, dados financeiros ou conteúdo de transações.
"""

from functools import wraps
from time import perf_counter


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
