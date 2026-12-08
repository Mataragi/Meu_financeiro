# Sprint 12.2 — Padronização de Logs e Tratamento de Erros

**Data:** 07 de dezembro de 2026
**Status:** implementação validada localmente; integração e CI do Pull Request pendentes.
**Branch:** `feat/sprint-12-padronizacao-logs`

## 1. Objetivo

Padronizar o registro de eventos e melhorar a investigação de falhas sem expor dados financeiros, informações pessoais, secrets ou mensagens brutas de serviços externos.

## 2. Entregas

- `services/logging_config.py` centraliza a configuração idempotente do logger `financeiro_pro`, a criação de loggers por módulo e o registro seguro de falhas.
- `app.py` inicializa o logging antes de renderizar a interface. A configuração evita a criação de handlers duplicados nos reruns do Streamlit.
- Os eventos `[PERF]` de `services/performance.py` e `components/mobile_transactions.py` usam `logging` com parâmetros formatados, preservando duração, consultas, cálculos e contagens.
- Componentes de saldo inicial, backup e liquidação usam loggers no namespace da aplicação.
- Falhas inesperadas de salvar saldo inicial, gerar backup e restaurar backup registram tipo da exceção e localização dos frames, sem incluir a mensagem da exceção ou o texto-fonte das linhas.
- Feedback de validações esperadas permanece na interface, sem ser convertido em erro técnico.
- Testes cobrem configuração/idempotência, omissão de conteúdo sensível, instrumentação de desempenho e registro de falha inesperada no backup.

## 3. Regras de privacidade dos logs

Os logs não devem conter tokens, secrets, payloads, descrições de transações, valores financeiros, dados pessoais ou respostas brutas de APIs. `registrar_falha_segura()` registra apenas a mensagem operacional constante, a classe da exceção e os frames (arquivo, função e linha). Não utiliza `logger.exception()` nesse caminho porque a mensagem da exceção pode carregar conteúdo sensível.

## 4. Fora do escopo

- Sentry, OpenTelemetry, Grafana ou outros serviços externos.
- Alterações de schema, migrations, políticas, credenciais ou dados do Supabase.
- Mudanças de regra financeira ou de comportamento da interface.
- Refatoração ampla de tratamento de exceções fora dos pontos auditados.

## 5. Validação

Validação executada em 07/12/2026, na branch desta Sprint:

- Testes direcionados (`test_logging_config.py`, `test_performance.py` e `test_mobile_tools.py`): **16 aprovados**.
- Suíte completa com `FINANCEIRO_PRO_TEST_POSTGRES=1`: **574 aprovados em 41,81 s**, incluindo os 16 testes PostgreSQL de integração.
- Ruff 0.17.6: **aprovado**.
- `compileall`: **aprovado**.
- `pip check`: **nenhuma dependência quebrada**.
- `git diff --check`: **aprovado**.

Nenhuma migration, credencial ou operação de escrita no Supabase remoto foi executada. A integração permanece condicionada à revisão do Pull Request e ao CI hospedado.
