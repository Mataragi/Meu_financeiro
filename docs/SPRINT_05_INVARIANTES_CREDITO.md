# Sprint 05: Invariantes de Crédito

**Data:** 27 de novembro de 2026  
**Status:** Concluída; suíte completa e verificações estáticas aprovadas  
**Escopo:** criação, edição, parcelamento, recorrência, integração externa, importação bancária, restauração histórica e pagamento de fatura.

---

## 1. Objetivo

Garantir que as regras de compras no Crédito sejam aplicadas pelo Transaction Service, independentemente da interface ou origem dos dados, mantendo a competência da fatura coerente com a data real da compra e sem reescrever registros históricos.

Contrato vigente: DEC-029, complementar às decisões DEC-019 e DEC-028.

## 2. Auditoria dos caminhos de entrada

| Caminho | Resultado da auditoria | Tratamento |
|---|---|---|
| Cadastro Mobile | Já utilizava inserir_parcelado; a interface força Crédito pendente | Regra também protegida no Service |
| Parcelamentos | Competência da primeira parcela e progressão mensal já eram calculadas no Service | Preservada a competência de cada parcela; não recalcular todas pela mesma data |
| Recorrências | Regra mensal calcula competência pela data programada e grava por fluxo idempotente | Passa pelo normalizador central e recalcula pela data programada |
| Integração externa | Já forçava Crédito pendente, mas deduplicava antes de garantir a competência correta | Normaliza competência antes da deduplicação |
| Inserção comum | Podia receber Crédito como Pago se viesse com data de liquidação válida | Novo normalizador força Pendente e rejeita data_liquidacao no cadastro |
| CSV bancário | Parser importa movimentos de extrato bancário e usa a data do extrato como operação e liquidação | Mantido. Não é importação de fatura de cartão |
| Restauração de backup | Fluxo controlado já preservava registros históricos pagos | Mantido separado para preservar status, competência e datas de origem |
| UI Desktop antiga | Componente legado, não integrado ao app.py; somente render_mobile é inicializado | Fora do fluxo ativo; não adicionar funcionalidades nem refatorar sem necessidade |

## 3. Implementação

### 3.1 Normalização central

Criada a função **normalizar_novo_lancamento()** em **services/transaction_service.py**. A função normaliza dados e aplica a invariável de que novas compras no Crédito começam como **Pendente**, sem **data_liquidacao**. A restauração histórica continua usando a função de normalização geral, por uma rota separada.

A inserção em lote normaliza todos os registros antes de chamar o Repository, evitando persistência parcial por erro de validação.

### 3.2 Competência

- Inserção comum, recorrências e integrações externas derivam a competência quando possuem data_transacao e o fluxo requer essa derivação.
- Parcelamentos preservam a progressão calculada: a data da compra é igual nas parcelas, mas cada parcela pertence a uma competência diferente.
- Duplicação e clonagem preservam a competência de destino e não copiam a data da compra de Crédito original para uma nova obrigação.
- A edição de data_transacao em compra no Crédito recalcula mes + ano. A interface mostra a nova competência antes do salvamento.
- Corrigir somente a forma de pagamento em registro já pago mantém status, competência e data_liquidacao, conforme DEC-028.

### 3.3 Liquidação

A liquidação genérica rejeita compras no Crédito. O fluxo especializado de pagamento da fatura é o único autorizado a liquidá-las, validando forma de pagamento, tipo Despesa e competência única. A edição genérica também não pode alterar a data_liquidacao de uma compra no Crédito já paga. A baixa continua atualizando os lançamentos existentes, sem criar despesa consolidada.

### 3.4 Importação e histórico

A importação CSV existente é de extrato bancário. Não foi criada importação de fatura de cartão nesta Sprint. Uma futura importação de compras de cartão deverá separar data da compra, competência da fatura e data do pagamento da fatura.

A restauração de backup continua preservando compras históricas no Crédito, inclusive registros pagos, sem aplicar invariantes de criação nova.

## 4. Testes adicionados

- Inserção comum no Crédito força status Pendente e calcula competência quando solicitado.
- Inserção no Crédito com data de liquidação é rejeitada.
- Ocorrência recorrente no Crédito passa pelo normalizador central.
- Integração externa recalcula competência antes da deduplicação.
- Edição da data da compra recalcula competência.
- Remoção da data necessária para recálculo é rejeitada.
- Correção isolada da forma de pagamento em registro Pago preserva competência.
- Edição e baixa genérica não conseguem liquidar compra no Crédito.
- Pagamento oficial da fatura continua liquidando compras existentes.
- Backup histórico preserva compra de Crédito já paga.
- Duplicação de compra no Crédito não reaproveita data de compra antiga.

## 5. Limites e segurança

- Nenhuma alteração de schema ou migração de banco.
- Nenhuma escrita no Supabase de produção ou no projeto demo.
- Nenhum backfill de data_liquidacao.
- Nenhum commit, push ou deploy nesta etapa.

## 6. Validação

Validação final: 375 testes aprovados, 6 ignorados; compileall concluído; git diff --check sem erros. A importação de faturas de cartão permanece uma funcionalidade futura, fora do escopo desta Sprint.
