# Auditoria do Modelo Financeiro e da Timeline

**Data:** 27/11/2026  
**Etapa:** 2 — Consolidação arquitetural e auditoria histórica  
**Status:** Correções locais implementadas e suíte automatizada aprovada; validação visual manual pendente.
**Decisão normativa:** `DEC-028` em `docs/06_DECISIONS.md`.

## 1. Objetivo e limites

Esta auditoria foi deliberadamente delimitada ao modelo financeiro que sustenta
a Timeline: data da operação, competência, vencimento, cadastro, status, forma
de pagamento e liquidação. Foram revisados os documentos de decisões, banco,
indicadores, funcionalidades, Roadmap, Changelog, guias de desenvolvimento e
Sprints 02, 03 e 04, além dos fluxos relevantes em Components, Services e Utils.

Não é uma auditoria integral de todos os módulos, telas e integrações do
Financeiro Pro. Os achados fora do domínio da Timeline foram registrados como
riscos para etapas posteriores, sem expandir esta entrega para uma refatoração
geral.

## 2. Contrato financeiro consolidado

A decisão vigente é a `DEC-028`. Os campos representam fatos diferentes:

| Campo | Significado oficial |
|---|---|
| `data_transacao` | Data real em que a operação/compra aconteceu |
| `mes` + `ano` | Competência financeira; para Crédito, competência da fatura |
| `vencimento` | Dia de vencimento da obrigação dentro da competência |
| `criado_em` | Instante de criação do registro no sistema |
| `status` | Estado da obrigação: Pago ou Pendente |
| `data_liquidacao` | Data em que o dinheiro efetivamente entrou ou saiu |

Esses campos não são substitutos entre si. Em especial, `data_transacao` não
comprova quando a fatura foi paga.

### 2.1 Compra no Crédito

Uma compra feita em outubro pode pertencer à fatura de novembro. A compra
mantém a data de outubro em `data_transacao`; a competência da fatura é
representada por `mes` + `ano`; permanece Pendente até a quitação da fatura.
Quando a fatura é paga, os lançamentos existentes passam a Pago e recebem a
data efetiva em `data_liquidacao`. Nenhuma despesa consolidada extra é criada.

A regra de fechamento da DEC-019 permanece: compra do dia 1 ao 4 entra na
fatura do próprio mês; compra a partir do dia 5 entra na fatura seguinte.

### 2.2 Timeline

- **Pagos com data_liquidacao:** filtrados pelo mês/ano da liquidação e
  ordenados pelo dia efetivo do pagamento.
- **Pagos legados sem data_liquidacao:** mantidos visíveis pela competência,
  em grupo próprio e sem data cronológica. `data_transacao` aparece somente
  como informação da operação.
- **Pendentes:** incluídos pela competência e ordenados por `criado_em`,
  convertido para a data civil de São Paulo.
- **Todos:** união das duas regras anteriores. `Pagos` e `Pendentes` aplicam
  suas regras isoladamente.
- **Mês = TODOS:** considera o ano selecionado, usando o ano da liquidação
  para pagamentos com data conhecida e a competência para pendentes e pagos
  legados sem liquidação.

### 2.3 Gráfico

O gráfico de despesas por categoria é uma análise por competência, construída
com a base mensal (`df_base`) e os filtros de status, tipo, categoria, forma
de pagamento e busca. Ele não precisa somar os mesmos cartões visíveis no
recorte cronológico da Timeline. A interface agora explica essa diferença.

## 3. Incoerências encontradas e corrigidas

| Ref. | Achado | Correção |
|---|---|---|
| AUD-01 | A Timeline usava `data_transacao` como fallback para localizar pagamentos sem `data_liquidacao`. Isso confundia compra com pagamento e deslocava compras de Crédito para o mês da compra. | Removido o fallback. Pagos legados sem liquidação permanecem pela competência em grupo sem data. |
| AUD-02 | A lista e o gráfico eram tratados anteriormente como se devessem usar o mesmo recorte cronológico. | Separadas as bases: Timeline pelo evento/competência de compatibilidade; gráfico pela competência mensal. |
| AUD-03 | A contagem de registros sem data podia incluir itens escondidos por filtros adicionais. | Aviso agora conta os registros já filtrados na Timeline. |
| AUD-04 | O Decisions Log tinha numeração duplicada `DEC-023`. | Recorrências renumerada como DEC-025; decisões históricas de Timeline renumeradas como DEC-026/027; contrato vigente registrado como DEC-028. |
| AUD-05 | Uma decisão inicial da Timeline permitia fallback por data da compra. | Marcada como substituída; DEC-028 passa a ser normativa. |
| AUD-06 | O Roadmap dizia que gráfico e Timeline compartilhavam o mesmo recorte. | Roadmap corrigido para distinguir competência e caixa. |
| AUD-07 | A documentação de banco não listava `data_liquidacao` no contrato de campos. | Campo e semântica adicionados a `docs/02_DATABASE.md`. |
| AUD-08 | Features descrevia Timeline como futura e a data de compra no Crédito como modelagem não implementada. | Features atualizado para o estado atual e para a semântica vigente. |
| AUD-09 | Não havia hierarquia documental clara; documentos auxiliares podiam contradizer decisões. | Incluída hierarquia em `docs/06_DECISIONS.md` e `docs/08_DEVELOPMENT_GUIDE.md`. |
| AUD-10 | Features/Roadmap descreviam Recorrências como planejada, apesar de UI e materialização idempotente já existirem. | Status atualizado para MVP implementado e nota histórica acrescentada à DEC-025. |
| AUD-11 | Indicadores usavam uma aproximação histórica de caixa sem deixar suficientemente explícito que não era data efetiva. | `docs/10_FINANCIAL_INDICATORS.md` agora identifica o primeiro dia da competência como aproximação técnica, vedando seu uso como data real em Timeline/extratos. |
| AUD-12 | `components/transaction_timeline.py` continha transformação de datas, competência, inclusão de período e ordenação dentro da camada de UI. | Resolvido nesta etapa: lógica movida para `services/timeline_service.py`; imports atualizados e testes preservados. |

## 4. Correção da Timeline implementada

Arquivos principais:

- `services/timeline_service.py`
- `components/mobile_transactions.py`
- `tests/test_transaction_timeline.py`
- `tests/test_mobile.py`

Comportamento corrigido:

1. `data_liquidacao` é a única fonte de data cronológica para pagos.
2. Pagos legados sem liquidação usam a competência somente para visibilidade,
   em grupo `Pagos sem data de liquidação`.
3. A data da compra pode aparecer como detalhe complementar, mas nunca como
   data efetiva de pagamento.
4. Pendentes continuam vinculados à competência e ordenados por cadastro.
5. Pendentes sem cadastro ficam em grupo separado.
6. O gráfico permanece por competência.
7. O aviso de datas ausentes respeita os filtros de tipo, categoria, forma
   de pagamento e busca.

Foi acrescentado teste específico para um lote de 77 compras no Crédito com
competência de novembro, data de compra em outubro e ausência de liquidação:
todas permanecem visíveis em novembro, sem atribuição de data fictícia, e não
são deslocadas para outubro.

## 5. Riscos e dívidas técnicas que permanecem

Estes itens foram identificados, mas não foram alterados nesta etapa para
evitar ampliar o escopo ou modificar regras financeiras sem decisão específica.

### RISCO-01 — Pagamentos legados sem data efetiva

Consulta somente de leitura realizada em 27/11/2026 na tabela
`public.transacoes` da produção confirmou **697 registros** com status Pago e
`data_liquidacao` ausente em 2026, somando **R$ 139.121,64**.

Desses registros:
- 140 têm forma de pagamento Crédito, totalizando R$ 6.624,23;
- 471 não possuem forma de pagamento informada;
- 484 não possuem `data_transacao`;
- todos os 697 possuem `criado_em`;
- 213 possuem simultaneamente `data_transacao` e `criado_em`.

Na competência NOVEMBRO/2026 há 111 registros sem liquidação, total de
R$ 18.890,12. O subconjunto Crédito dessa competência contém 77 registros,
total de R$ 3.886,18. Portanto, os 77 registros anteriormente destacados são
apenas uma parte do universo legado.

A consulta mensal completa e a consulta detalhada para reconciliação estão
registradas em `scripts/audit_legacy_liquidations.sql`. A Timeline mantém os
registros visíveis em grupos sem data, mas nenhum desses campos permite
reconstruir sozinho o dia real do pagamento.

**Próxima etapa:** reconciliar individualmente com extratos/comprovantes e
registrar a origem da evidência. Não executar preenchimento em massa por
inferência.

### RISCO-02 — Aproximação legada nos indicadores

`services/financial_service.py` usa o primeiro dia da competência como
aproximação técnica para calcular caixa de registros Pago sem
`data_liquidacao`. Isso mantém compatibilidade histórica, mas pode deslocar
o caixa entre meses. A aproximação não é usada pela Timeline e não representa
o dia efetivo de pagamento.

**Próxima etapa:** decidir como reconciliar os indicadores após a recuperação
histórica; não remover a compatibilidade antes de medir o impacto nos saldos.

### RISCO-03 — Invariante de Crédito distribuída entre portas de entrada

A UI Mobile, `inserir_parcelado()`, `external_transaction_service` e o fluxo
de recorrências aplicam regras relacionadas a Crédito, mas `inserir_dados()`
é uma porta genérica e não centraliza explicitamente a invariante de que novas
compras no Crédito começam Pendente. Novos caminhos de criação podem esquecer
essa regra.

**Próxima etapa:** centralizar a política no domínio/Transaction Service,
mantendo a exceção controlada de restauração histórica e sem quebrar registros
legados.

### RISCO-04 — Código legado da antiga interface Desktop

`components/sidebar.py` ainda contém um formulário antigo que pode selecionar
Pago sem coletar `data_liquidacao`. Esse componente não é carregado pelo
entrypoint atual: `app.py` inicializa exclusivamente `render_mobile()`, que
coleta a data efetiva no fluxo de baixa.

O formulário antigo não representa um risco operacional no fluxo ativo enquanto
permanecer fora do entrypoint. Deve ser tratado como código legado e não deve
receber novas funcionalidades. Uma eventual remoção exige verificar dependências
antes de excluir arquivos ou funções compartilhadas.

### RISCO-05 — Alterar a data da compra no Crédito

O formulário permite alterar `data_transacao`, mas `atualizar_registro()`
não recalcula automaticamente `mes` + `ano`. Para Crédito, DEC-019 define
a competência da fatura em função da data da compra e do fechamento.

**Próxima etapa:** definir se a edição de `data_transacao` em Crédito deve
recalcular competência automaticamente, pedir confirmação ou oferecer ação
explícita. Não alterar competência silenciosamente nesta etapa.

### RISCO-06 — Importação de extrato bancário versus fatura de cartão

O parser de extrato de conta utiliza a data do lançamento bancário para
`data_transacao` e `data_liquidacao`, o que é coerente para movimentação em
conta. Essa regra não deve ser reutilizada para uma compra de cartão, pois
a compra não é a liquidação da fatura.

**Próxima etapa:** especificar separadamente importação de conta bancária e
importação de fatura/cartão antes de implementar o segundo fluxo.

### RISCO-07 — Pagamentos parciais

O modelo atual contém um único valor, status e `data_liquidacao` por
transação. Pagamentos parciais não são suportados com segurança. A
documentação de indicadores já descreve a necessidade de uma entidade filha
de liquidações antes de oferecer esse recurso.

## 6. Regras para futuras implementações

Antes de alterar código que toque em datas, crédito ou caixa:

1. Consultar a decisão vigente `DEC-028` e as regras relacionadas
   `DEC-014`, `DEC-016`, `DEC-017`, `DEC-019`, `DEC-020` e `DEC-021`.
2. Distinguir se a tela responde a uma pergunta por competência, por operação
   ou por caixa efetivamente liquidado.
3. Não usar `data_transacao`, `criado_em`, vencimento ou competência como
   substitutos de `data_liquidacao`.
4. Manter a regra financeira no Service; Components apenas aplicam
   apresentação e filtros.
5. Criar teste para datas cruzando mês/ano, crédito, fatura liquidada,
   histórico legado, `Mês = TODOS` e filtros combinados.
6. Atualizar Decisions Log primeiro; depois alinhar Sprint, Features,
   Database, Indicadores, Roadmap e Changelog.
7. Se não houver evidência para uma data ou regra, preservar a ausência e
   solicitar confirmação. Não inventar fatos financeiros.

## 7. Validação desta etapa

- Testes focados Timeline/Mobile após migração para Service: **30 passed**.
- Suíte completa após migração: **363 passed, 6 skipped**.
- Compilação: `python -m compileall -q components services tests` concluída.
- `git diff --check`: sem erros de whitespace.
- Verificação do Decisions Log: DEC-001 a DEC-028, sem duplicidades.
- Consulta de auditoria Supabase: somente SELECT; nenhum dado alterado.
- Nenhuma migration ou alteração de schema.
- Nenhum commit, push ou deploy.

## 8. Próximas etapas recomendadas

**Etapa 2 — Consolidação arquitetural e recuperação histórica:** consolidação
da Timeline em Service e relatório somente de leitura concluídos; próxima
atividade é reconciliar individualmente os pagamentos sem data de liquidação
com extratos/comprovantes e trilha de auditoria.

**Etapa 3 — Centralização das invariantes de Crédito:** concentrar no domínio
as regras de criação, pagamento de fatura, edição da data de compra e
compatibilidade de backup/importação.

**Etapa 4 — Auditoria geral dos demais módulos:** revisar indicadores,
parcelamentos, recorrências, importação, backup e componentes legados não
integrados, alinhando documentação técnica e contratos de serviço.

---

Este relatório não substitui o Decisions Log. A regra vigente permanece na
DEC-028; este arquivo registra a auditoria, suas evidências, correções e
pendências.
