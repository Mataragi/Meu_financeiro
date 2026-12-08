# Sprint 12.3 — Testes Funcionais dos Fluxos Financeiros

**Data:** 07 de dezembro de 2026
**Status:** implementação testada localmente e pelo CI hospedado; integração pelo PR #5.
**Branch:** `feat/sprint-12-fluxos-financeiros-e2e`

## 1. Objetivo

Validar sequências funcionais que atravessam mais de uma camada do Financeiro Pro. O foco é comprovar que a interface Mobile envia os dados corretos, os Services aplicam as invariantes, o repositório recebe o estado normalizado e os indicadores refletem os registros persistidos.

## 2. Cenários cobertos

### 2.1 Cadastro Mobile, persistência e indicadores

- Registra uma Receita paga pela interface Mobile, com data real da operação e data efetiva de liquidação.
- Registra uma Despesa pendente pela mesma interface.
- Usa o Transaction Service real e um repositório de teste persistente em memória.
- Confirma que a Receita altera o caixa, enquanto a Despesa pendente não reduz o saldo disponível.
- Confirma que a Despesa pendente integra a projeção e permanece identificada na lista de pendências.
- Verifica a reconciliação entre saldo disponível, resultado por competência e saldo projetado.

### 2.2 Compra no Crédito e pagamento da fatura

- Cria compra pelo formulário Mobile com data após o fechamento.
- Confirma a competência calculada, status Pendente e ausência de data de liquidação antes do pagamento.
- Confirma que a baixa genérica rejeita a compra no Crédito.
- Liquida pelo fluxo especializado da fatura, com data efetiva.
- Confirma que a operação atualiza a compra existente e não cria uma segunda despesa.
- Verifica saldo disponível, resultado acumulado e saldo projetado após a liquidação.

### 2.3 Parcelamento e virada de ano

- Cria parcelamento real pelo Transaction Service com três parcelas atravessando dezembro/janeiro.
- Confirma competência, identificador de grupo, valores e soma total.
- Exclui o grupo pelo fluxo oficial e confirma a remoção integral das parcelas.

## 3. Estratégia de isolamento

Os testes usam `AppTest` para executar o formulário Mobile real e um repositório em memória que implementa o contrato utilizado pelo Transaction Service. Os cálculos são executados pelo Financial Service real. Nenhuma credencial, escrita ou conexão com o Supabase remoto é utilizada.

O repositório em memória é um test double: valida a integração entre camadas e o contrato esperado, mas não substitui os testes PostgreSQL existentes para atomicidade, concorrência, RPCs e privilégios.

## 4. Fora do escopo

- Testes contra dados reais ou Supabase de produção.
- Alterações de schema, migrations ou políticas.
- Repetição dos testes unitários de regras financeiras já cobertos por `test_transaction_service.py`, `test_financial_service.py` e `test_recurrence_service.py`.
- Testes visuais manuais em dispositivos físicos.

## 5. Validação

Validação executada em 07/12/2026:

- Testes funcionais desta Sprint: **3 aprovados**.
- Suíte completa com `FINANCEIRO_PRO_TEST_POSTGRES=1`: **577 aprovados em 40,09 s**, incluindo os testes PostgreSQL de integração.
- Ruff 0.17.6: **aprovado**.
- `compileall`: **aprovado**.
- `pip check`: **nenhuma dependência quebrada**.
- `git diff --check`: **aprovado**.

Nenhuma migration, credencial ou operação de escrita no Supabase remoto foi executada. O PR #5 foi integrado à main pelo merge commit 74615e0303957b46a353ce7b08f2daa91debeba2; a execução hospedada do CI no PR concluiu com sucesso, registrando 577 testes aprovados.
