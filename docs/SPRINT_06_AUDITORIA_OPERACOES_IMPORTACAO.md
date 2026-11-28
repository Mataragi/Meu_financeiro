# Sprint 06 — Auditoria de Operações e Importação

**Data:** 27 de novembro de 2026  
**Status:** Implementação e validação concluídas  
**Escopo:** regras de Crédito no banco, validação de valores, recorrências, parser CSV, backup e caminhos ativos da interface.

---

## 1. Principais achados

1. A RPC de liquidação aceitava compras no Crédito sem distinguir baixa genérica de pagamento de fatura. A camada Python bloqueava o caminho comum, mas a função SQL não repetia a regra.
2. A criação comum e a edição não rejeitavam todos os valores negativos ou não finitos.
3. O modelo permitia registrar uma Receita com forma de pagamento Crédito, embora a ação de pagamento da fatura aceite somente Despesas.
4. O parser CSV dependia da posição das colunas e da representação textual dos valores. Um arquivo com ordem diferente poderia ser interpretado incorretamente.
5. A interface de importação do sidebar não é carregada pelo entrypoint atual, que inicializa somente a interface Mobile.
6. O backup CSV contém somente transações, mas a tela não explicava esse escopo. A restauração era aditiva e podia duplicar todo o histórico quando repetida.
7. A documentação dizia que Recorrências ainda não materializava ocorrências, apesar do MVP já fazer isso.
8. O Debt Service normalizava status, mas não validava valor, pessoa, descrição, tipo ou campos de sistema nas edições.
8. O Debt Service normalizava status, mas não validava valores, pessoa, descrição, tipo ou campos de sistema nas edições.

## 2. Correções implementadas

### 2.1 Liquidação no PostgreSQL

- Criada a migration 20261128143239_enforce_credit_invoice_settlement.sql.
- A RPC liquidar_transacoes recebe p_permitir_credito, falso por padrão.
- Baixa comum rejeita registros já identificados como Crédito e também rejeita a conversão para Crédito dentro do payload de baixa.
- Pagamento de fatura habilita explicitamente o modo especializado.
- O modo especializado exige registros exclusivamente de Crédito, tipo Despesa e uma única competência.
- A validação SQL reconhece aliases históricos de tipo e forma de pagamento (Saída/Saida e Cartão/Cartão de Crédito), mantendo compatibilidade sem migração destrutiva.
- A função não permite alterar forma de pagamento durante a baixa da fatura.
- EXECUTE continua restrito a service_role.

### 2.2 Invariantes de transação

- Novas transações e edições rejeitam valores negativos, NaN e infinito.
- Uma nova transação paga exige valor conhecido e data efetiva de liquidação.
- Compras no Crédito só podem ser Despesas.
- A mesma regra foi aplicada ao cadastro e edição de regras recorrentes.

### 2.3 Parser CSV

- Valores numéricos, 100.00, 100,00, 1.234 e 1.234,56 são tratados sem remover indevidamente o separador decimal.
- Quando há cabeçalhos, as colunas são localizadas por nome e podem estar em ordem diferente.
- Um layout nomeado incompleto é rejeitado em vez de adivinhar colunas.
- Linhas com entrada e saída simultâneas são tratadas como ambíguas e não geram movimento.
- read_csv não descarta linhas malformadas silenciosamente no carregamento.

O parser ainda não fornece relatório de linhas descartadas nem deduplicação persistente; por isso, não foi reativado na interface.

### 2.4 Dívidas informais

- Criada validação de domínio para pessoa e descrição obrigatórias, valor finito e maior que zero, tipo restrito e status normalizado.
- Edição aceita somente campos de domínio e rejeita ID, timestamps e campos desconhecidos.
- Lotes são validados integralmente antes da escrita.
- A interface apresenta erros de domínio sem interromper a execução.

### 2.5 Permissões da função auxiliar de RLS

- A migration 20261128143504_restrict_rls_auto_enable_execution.sql removeu a execução direta de rls_auto_enable() para PUBLIC, anon, authenticated e service_role.
- A função permanece associada ao event trigger PostgreSQL e executável pelo proprietário postgres.
- O alerta do Security Advisor sobre execução pública de função SECURITY DEFINER foi eliminado.

### 2.6 Backup e restauração

- A restauração exige que transacoes esteja vazia por meio de RPC atômica no PostgreSQL. A função bloqueia a tabela, verifica a condição e insere o lote na mesma transação, serializando tentativas concorrentes.
- A tentativa de restaurar sobre uma tabela ocupada é recusada antes de qualquer INSERT.
- Ocorrências recorrentes retornam como registros históricos independentes, sem referências a regras que não acompanham o CSV.
- A interface informa que o arquivo contém somente transações e não inclui dívidas, regras de recorrência ou saldo inicial.
- O endurecimento posterior do contrato de backup está registrado no documento SPRINT_07_BACKUP_RESTORATION_HARDENING.md.

## 3. Caminhos de interface confirmados

- app.py inicia render_mobile.
- components/sidebar.py não é chamado pelo entrypoint e sua interface antiga de importação não está ativa.
- components/mobile_tools.py mantém exportação e restauração de backup de transações.
- O parser permanece isolado, mas só deve ser reexposto depois da prévia e das proteções de duplicidade.

## 4. Testes

- Testes unitários de transações e recorrências para valores, tipo Crédito e restauração.
- 17 testes do Debt Service para valores, campos obrigatórios, tipos, status, edição parcial e lotes inválidos.
- Testes do Repository para o novo parâmetro da RPC.
- Testes reais da migração e da RPC em PostgreSQL Docker isolado, incluindo:
  - rejeição de compra de Crédito pela baixa genérica;
  - aceitação de pagamento especializado de uma única competência;
  - rejeição de competências mistas;
  - rejeição de Receita no Crédito;
  - privilégios das funções restritos a service_role;
  - restauração em base vazia, rejeição de base ocupada, rollback de lote inválido e serialização de restaurações concorrentes.
- Testes de parser com coluna em ordem variável, valores numéricos e notação brasileira.

## 5. Limites e segurança

- A migration foi testada somente em PostgreSQL Docker efêmero; não foi aplicada em produção nem no projeto demo.
- A aplicação atual passa a enviar p_permitir_credito; portanto, a migration deve ser aplicada antes de qualquer deploy dessa versão.
- Nenhuma escrita em banco Supabase.
- Nenhuma alteração de credenciais.
- Nenhum commit, push ou deploy.

## 6. Pontos ainda planejados

- Importação CSV inteligente adiada, sem prioridade definida. O parser legado permanece isolado e fora da interface Mobile; qualquer retomada exige prévia, relatório por linha, seleção e deduplicação persistente.
- Desenvolver backup integral com transações, dívidas, regras de recorrência e saldo inicial.
- Definir uma experiência de merge/reconciliação de backup sem falsos positivos para transações legítimas idênticas.

## 7. Resultado da validação final

422 testes aprovados, zero ignorados, com integração PostgreSQL ativada. compileall e git diff --check sem erros.
