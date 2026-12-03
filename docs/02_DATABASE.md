# Financeiro Pro

# Database Documentation

**Versão:** 1.2
**Status:** Documento Vivo
**Última atualização:** 02 de dezembro de 2026

---

# 1. Objetivo

Este documento descreve toda a estrutura do banco de dados utilizada pelo Financeiro Pro.

Seu objetivo é documentar:

- tabelas;
- responsabilidades;
- relacionamentos;
- regras de negócio;
- fluxo dos dados;
- futuras expansões.

Este documento é a referência oficial para qualquer alteração estrutural no banco.

---

# 2. Filosofia do Banco

O banco foi projetado seguindo alguns princípios fundamentais.

## Fonte única da verdade

Sempre que possível, uma informação deverá existir em apenas um lugar.

Evitar duplicação de dados é prioridade.

---

## Histórico permanente

Movimentações financeiras representam eventos ocorridos.

Sempre que possível, devem ser preservadas.

Evitar apagar dados históricos.

---

## Separação de Domínios

Cada tabela representa apenas um domínio do sistema.

Exemplos:

- Fluxo financeiro
- Dívidas
- Patrimônio
- Recorrências

Misturar conceitos em uma única tabela deve ser evitado.

---

# 3. Modelo Atual

O banco utiliza quatro tabelas no fluxo atual da aplicação:

- `transacoes`: fatos do fluxo financeiro;
- `recorrencias`: regras de geração de ocorrências;
- `dividas_informais`: controle separado de empréstimos entre pessoas;
- `configuracao_disponibilidade`: configuração consolidada do saldo inicial e data-base.

A tabela `usuarios`, criada pelo schema inicial, permanece como legado e não
participa da autenticação nem do fluxo atual. O produto ainda não possui
Supabase Auth nem isolamento multiusuário.

---

# 4. Tabela: transacoes

## Responsabilidade

Armazenar toda movimentação financeira do usuário.

Esta é a tabela mais importante do sistema.

Ela representa o fluxo financeiro.

---

## Utilizada por

- Dashboard
- Timeline
- Cadastro
- Parcelamentos
- Importação
- Backup
- Relatórios futuros

---

## Campos

| Campo | Finalidade |
|--------|------------|
| id | Identificador único |
| criado_em | Instante em que o registro foi criado |
| data_transacao | Data real em que a operação aconteceu ou a compra foi realizada |
| data_liquidacao | Data efetiva em que o dinheiro entrou ou saiu |
| ano | Ano da competência/ciclo financeiro |
| mes | Mês da competência/ciclo financeiro |
| descricao | Nome da movimentação |
| valor | Valor financeiro |
| tipo | Receita ou Despesa; Entrada/Saída são nomenclaturas históricas normalizadas |
| status | Pago ou Pendente |
| categoria | O que foi gasto ou recebido |
| forma_pagamento | Como a movimentação foi paga ou recebida |
| vencimento | Dia do vencimento da obrigação |
| parcela_atual | Parcela corrente |
| total_parcelas | Quantidade de parcelas |
| grupo_parcelamento | Identificador do grupo |
| recorrencia_id | Regra de recorrência que originou o lançamento, quando aplicável |
| competencia_ocorrencia | Período lógico da ocorrência recorrente, quando aplicável |

`data_transacao`, `criado_em` e `data_liquidacao` possuem significados diferentes:
- `criado_em` registra quando o sistema criou o registro;
- `data_transacao` registra quando a operação/compra ocorreu;
- `data_liquidacao` registra quando o dinheiro efetivamente entrou ou saiu.

`mes` e `ano` representam a competência financeira do lançamento. Para compras
no Crédito, representam a competência da fatura. A competência não deve ser
tratada automaticamente como data da compra ou data da liquidação.

A semântica e o uso desses campos na Timeline estão definidos na DEC-028 de
`docs/06_DECISIONS.md`.

---

## Regras

Uma transação representa apenas um evento financeiro.

Nunca deve representar patrimônio.

Nunca deve representar saldo bancário.

Nunca deve representar saldo de investimentos.

A categoria e a forma de pagamento são conceitos independentes.

---

## Liquidação por RPC

A função public.liquidar_transacoes(bigint[], date, jsonb, boolean) é a porta
atômica de liquidação. O parâmetro p_permitir_credito deve permanecer falso
para baixas comuns. Somente liquidar_fatura_cartao deve enviar verdadeiro; nesse
modo a função valida no banco forma Crédito, tipo Despesa e competência única.
A função tem EXECUTE concedido somente a service_role.

A migração 20261128143239_enforce_credit_invoice_settlement.sql substitui a
assinatura anterior. Ela deve ser aplicada antes do deploy do código que envia
o novo parâmetro. Nenhuma migração foi aplicada em produção ou no projeto demo
nesta etapa.

---

## Restauração atômica de backup

A função public.restaurar_backup_transacoes(jsonb) recebe um lote de
transações e exige que public.transacoes esteja vazia. Ela usa um lock
SHARE ROW EXCLUSIVE antes de verificar a tabela e inserir todo o conjunto
em uma única transação. Assim, duas restaurações concorrentes não conseguem
passar simultaneamente pela condição de tabela vazia.

A função insere somente as colunas financeiras permitidas; IDs e timestamps de
criação são gerados pelo banco. EXECUTE é concedido somente a service_role.
A migration 20261128143239_enforce_credit_invoice_settlement.sql instala esta
função junto à atualização da RPC de liquidação.

Antes da chamada, o Transaction Service valida o CSV de backup versão 1:
colunas conhecidas, UUID do arquivo, quantidade esperada, IDs de origem únicos
e SHA-256. A RPC recebe somente os campos persistíveis, sem metadados do arquivo,
IDs de origem ou vínculos com regras de recorrência que não acompanham o CSV.
CSV legados sem versão continuam aceitos sob o contrato de colunas conhecido.

---

## Estados permitidos

Status

- Pago
- Pendente

Tipo

- Receita
- Despesa

Os valores históricos `Entrada` e `Saída` são normalizados para a nomenclatura
oficial. Consulte DEC-024.

Forma de pagamento

- PIX
- Débito
- Crédito
- Dinheiro
- Outro

Para uma nova compra com forma de pagamento `Crédito`, o status inicial é
`Pendente`. A compra preserva `data_transacao` e pertence à competência da
fatura em `mes` + `ano`. Após o pagamento da fatura, o fluxo oficial altera o
status para `Pago` e grava a data efetiva em `data_liquidacao`.

Um registro `Pago` sem `data_liquidacao` é permitido somente como legado
histórico. Não se deve preencher esse campo usando `data_transacao`, `criado_em`
ou a competência sem evidência da data efetiva. Consulte DEC-028.

---

## Origens possíveis

Uma transação pode ser criada por:

- Cadastro manual
- Parcelamento
- Clonagem
- Importação de extrato
- Futuras recorrências
- Futuras fontes externas

---

## Destinos

A tabela alimenta:

- Dashboard
- Timeline
- Relatórios
- Indicadores
- Fluxo de Caixa

---

# 5. Parcelamentos

Parcelamentos não possuem tabela própria.

Cada parcela é armazenada como uma transação independente.

Todas compartilham o mesmo:

```
grupo_parcelamento
```

Exemplo

Compra

R$ 1.200

12 parcelas

↓

12 registros

↓

Mesmo UUID

↓

Parcelas individuais

---

## Motivo

Essa abordagem simplifica:

- filtros
- vencimentos
- baixa
- relatórios

---

# 6. Tabela: recorrencias

## Responsabilidade

Armazenar regras mensais de geração futura. A tabela não armazena pagamentos
nem substitui a tabela `transacoes`.

## Campos

| Campo | Finalidade |
|--------|------------|
| id | Identificador da regra |
| descricao | Descrição base do lançamento |
| valor | Valor fixo ou nulo quando ainda desconhecido |
| tipo | Receita ou Despesa |
| categoria | Categoria oficial |
| forma_pagamento | Forma oficial de pagamento |
| vencimento | Dia da obrigação, quando aplicável |
| periodicidade | Nesta etapa, somente Mensal |
| dia_programado | Dia da ocorrência mensal |
| data_inicio | Primeiro período permitido |
| data_fim | Último período permitido, opcional e inclusivo |
| status_recorrencia | Ativa, Pausada ou Cancelada |
| criado_em | Data de criação da regra |
| atualizado_em | Data da última alteração da regra |

`dia_programado` é separado de `vencimento`: vencimento continua representando
o dia da obrigação financeira, enquanto o novo campo representa o calendário
da regra recorrente.

As transações geradas recebem `recorrencia_id` e `competencia_ocorrencia`.
Transações manuais mantêm ambos os campos nulos.

Uma restrição única em `(recorrencia_id, competencia_ocorrencia)` prepara a
materialização idempotente. Como os dois campos são nulos para transações
manuais, a restrição não as agrupa como ocorrências recorrentes.

O MVP materializa as ocorrências mensais elegíveis por meio de
services/recurrence_service.py, delegando a escrita da transação ao
transaction_service. A sincronização atual é acionada pela aplicação e
materializa somente o mês corrente; não há scheduler externo nesta etapa.

---

# 7. Tabela: configuracao_disponibilidade

## Responsabilidade

Armazenar a única configuração consolidada de disponibilidade do produto.
Não representa transação, conta individual ou patrimônio.

## Campos

| Campo | Finalidade |
|--------|------------|
| id | Chave fixa, atualmente restrita ao valor 1 |
| saldo_inicial | Valor consolidado disponível na data-base |
| data_base | Início do dia a partir do qual o saldo informado é válido |
| criado_em | Instante de criação |
| atualizado_em | Instante da última atualização |

A tabela foi criada pela migration
`20261114182454_add_financial_position_foundation.sql` e possui RLS habilitado.
A aplicação utiliza somente o backend Streamlit com `service_role`; os papéis
`anon` e `authenticated` não recebem acesso. `services/disponibilidade_service.py`
valida os valores, persiste a configuração `id=1` e invalida seu cache após
uma gravação bem-sucedida. Ausência de configuração é diferente de saldo zero.
Consulte `docs/10_FINANCIAL_INDICATORS.md`.

---

# 8. Tabela: dividas_informais

## Responsabilidade

Registrar empréstimos entre pessoas.

Esta tabela é completamente independente das transações.

---

## Campos

| Campo | Finalidade |
|--------|------------|
| id | Identificador |
| criado_em | Data |
| pessoa | Nome da pessoa |
| descricao | Descrição |
| valor | Valor |
| tipo | Eu devo / Me devem |
| status | Pago / Pendente |
| observacao | Texto livre |

---

## Utilização

A tabela é utilizada exclusivamente pelo módulo de Dívidas Informais.

O Debt Service valida pessoa e descrição obrigatórias, valor finito e maior
que zero, tipo restrito a Eu devo/Me devem e status normalizado para
Pago/Pendente. A observação é opcional. Campos de sistema não podem ser
alterados pelo payload de edição. Consulte DEC-033.

---

# 9. Relacionamentos

As tabelas históricas não possuíam chaves estrangeiras entre si. A fundação de
Recorrências introduziu uma chave estrangeira opcional de `transacoes` para
`recorrencias`, usada somente por lançamentos recorrentes. A relação é protegida
por `transacoes.recorrencia_id` e pela chave única composta com
`competencia_ocorrencia`; consulte a seção de Recorrências e a DEC-025.

Há dois vínculos distintos no domínio de transações:

**Recorrências:** uma regra em `recorrencias` pode originar várias transações;
cada ocorrência mantém `recorrencia_id` e `competencia_ocorrencia` enquanto
estiver vinculada à regra. Na exclusão da regra, os vínculos são removidos e as
transações históricas permanecem independentes, conforme DEC-035. A operação
utiliza a RPC `public.excluir_recorrencia(bigint)`, instalada pela migration
`20261202000000_add_atomic_recurrence_deletion.sql`. A função bloqueia a regra,
desvincula as ocorrências e exclui a regra na mesma transação; a execução é
concedida somente a `service_role`.

**Parcelamentos:** várias transações independentes podem compartilhar o mesmo
`grupo_parcelamento`. Esse identificador agrupa parcelas relacionadas, sem
transformá-las em uma única transação.

---

# 10. Fluxo das Informações

Cadastro

↓

Validação

↓

Service

↓

Supabase

↓

Tabela

↓

Cache

↓

Interface

---

# 11. Convenções

Todos os novos campos devem seguir:

- nomes em português;
- snake_case;
- significado claro;
- evitar abreviações.

---

# 12. Regras de Evolução

Novas funcionalidades devem criar novas tabelas apenas quando representarem um novo domínio.

Nunca criar tabelas apenas para facilitar consultas.

Alterações estruturais em `transacoes` devem preservar dados históricos sempre que possível.

---

# 13. Domínios Planejados

O Financeiro Pro deverá crescer através de novos domínios.

Não através da expansão infinita da tabela transacoes.

---

## Patrimônio

Responsável por armazenar ativos.

Exemplos

- Conta Corrente
- Poupança
- Corretora
- Criptomoedas
- Outros investimentos

---

## Metas Financeiras

Objetivos financeiros.

---

## Categorias Inteligentes

Regras automáticas de classificação.

---

## Caixa de Entrada Bancária

Movimentações importadas.

Ainda não categorizadas.

---

# 14. Decisão Arquitetural Importante

A tabela transacoes representa fluxo financeiro.

Ela NÃO representa patrimônio.

Exemplo

Salário

↓

Entrada

✔

Compra de Mercado

↓

Saída

✔

Transferência para Corretora

↓

Não é gasto.

É movimentação patrimonial.

No futuro será tratada por outro domínio.

Essa decisão evita distorções em:

- saldo
- indicadores
- relatórios

---

# 15. Expansão Planejada

Arquitetura futura

```
transacoes

↓

Fluxo Financeiro
```

```
dividas_informais

↓

Empréstimos
```

```
patrimonio

↓

Ativos
```

```
recorrencias

↓

Regras Automáticas
```

```
movimentacoes_bancarias

↓

Importações
```

```
metas

↓

Objetivos Financeiros
```

Cada tabela possuirá responsabilidade única.

---

# 16. Princípios

O banco seguirá permanentemente os seguintes princípios.

✅ Não duplicar dados.

✅ Separar domínios.

✅ Preservar histórico.

✅ Evitar campos genéricos.

✅ Priorizar simplicidade.

---

# 17. Considerações Finais

O banco de dados do Financeiro Pro foi projetado para evoluir junto com o produto.

A expansão ocorrerá através da criação de novos domínios especializados e não pelo crescimento descontrolado da tabela principal.

Essa abordagem mantém a arquitetura organizada, reduz dívida técnica e prepara o sistema para futuras funcionalidades sem comprometer a simplicidade da aplicação.
