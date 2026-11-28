# Sprint 04 — Timeline Unificada e Contrato de Datas

**Início:** 27/11/2026  
**Status:** Contrato, Timeline e separação arquitetural implementados localmente; validação visual manual pendente.
**Decisão normativa:** `DEC-028` em `docs/06_DECISIONS.md`.
**Relatório de auditoria:** `docs/AUDITORIA_MODELO_FINANCEIRO_TIMELINE.md`.

## Objetivo

Exibir pagamentos realizados e obrigações pendentes em uma Timeline única,
sem confundir data da compra, competência da fatura, cadastro e liquidação.

## Contrato funcional vigente

- `data_transacao`: quando a operação/compra aconteceu.
- `mes` + `ano`: competência financeira; para Crédito, competência da fatura.
- `vencimento`: dia da obrigação dentro da competência.
- `criado_em`: instante de cadastro; ordena pendências pela data civil de São Paulo.
- `data_liquidacao`: dia efetivo em que o dinheiro entrou ou saiu.

### Inclusão e ordenação

- `Todos` combina pagos e pendentes conforme suas regras próprias.
- Pagos com `data_liquidacao`: entram e são ordenados pelo mês/dia da liquidação,
  mesmo quando a competência original é diferente.
- Pagos legados sem `data_liquidacao`: são preservados pela competência em grupo
  separado, sem data cronológica. `data_transacao` aparece apenas como data da
  operação e nunca substitui a data de pagamento.
- Pendentes: entram pela competência (`mes` + `ano`) e são ordenados por
  `criado_em`. `data_transacao` e vencimento são informações complementares.
- Pendentes sem `criado_em` permanecem em grupo separado, sem data inventada.
- `Mês = TODOS` consulta o ano selecionado, usando a data de liquidação para
  pagamentos com data conhecida e competência para pendentes e pagos legados.

### Gráfico

- O gráfico de despesas por categoria é uma análise por competência (`mes` + `ano`).
- Utiliza a base mensal `df_base`, aplicando status, tipo, categoria, forma de
  pagamento e busca.
- Não é obrigado a somar os mesmos cartões visíveis no recorte cronológico da
  Timeline, pois competência e data de caixa são dimensões diferentes.
- A interface informa que o gráfico é por competência.

## Correção técnica aplicada

- `preparar_timeline_unificada()` não usa mais `data_transacao` como fallback
  de `data_liquidacao` para pagamentos.
- Pagamentos legados sem liquidação são mantidos pela competência, com
  `_timeline_date` ausente e grupo `Pagos sem data de liquidação`.
- Pendentes são filtrados pela competência e posicionados por `criado_em`.
- Pendentes sem cadastro e pagos sem liquidação ficam em grupos distintos.
- A contagem do aviso de registros sem data respeita os filtros de tipo,
  categoria, forma de pagamento e busca aplicados à Timeline.
- O gráfico usa a base de competência, separada do conjunto cronológico.
- Nenhuma tabela, coluna, migration ou dado de produção foi alterado.

## Casos de regressão cobertos

- Compra em outubro, competência/fatura em novembro, paga sem data de
  liquidação: permanece visível em novembro, sem data fictícia.
- A mesma compra não aparece em outubro apenas por ter sido realizada naquele mês.
- Pagamento com `data_liquidacao` em novembro e competência em outubro aparece
  na Timeline de novembro.
- Pendências cadastradas em lote não vazam para outras competências.
- Pendentes seguem ordenados pela data de cadastro em São Paulo.
- Registros sem data efetiva/cadastro permanecem visíveis e identificados.
- `Mês = TODOS` respeita o ano selecionado.

## Limitações históricas conhecidas

- Os registros `Pago` antigos sem `data_liquidacao` não possuem informação
  suficiente para determinar o dia efetivo do pagamento.
- A competência mantém esses registros visíveis, mas não prova o dia ou o mês
  real de pagamento. Recuperação exige extrato/comprovante ou outra evidência.
- `financial_service` utiliza o primeiro dia da competência como aproximação
  técnica apenas nos cálculos de caixa para pagamentos legados sem data. Essa
  aproximação não pode ser exibida ou exportada como data real.
- O formulário de edição atual ainda não oferece uma ferramenta dedicada de
  recuperação da `data_liquidacao` para pagamentos legados. Isso fica para a
  próxima etapa de recuperação histórica controlada.

## Auditoria de pagamentos legados

A consulta somente de leitura em produção identificou 697 registros Pago sem
`data_liquidacao` em 2026, totalizando R$ 139.121,64. O relatório inclui
segmentação por competência, forma de pagamento e campos ausentes.

O script `scripts/audit_legacy_liquidations.sql` contém consultas SELECT para
reproduzir o resumo e obter a listagem detalhada para reconciliação manual.
Nenhuma linha foi atualizada.

## Pontos identificados para etapas futuras

1. Reconciliar os pagamentos legados com extratos/comprovantes e registrar
   evidência para cada data efetiva confirmada.
2. Criar fluxo de correção controlada de `data_liquidacao` para registros pagos
   legados, preservando auditoria e exigindo data confirmada pelo usuário.
3. Revisar a aplicação das regras de Crédito em todas as portas de criação
   (manual, importação, recorrência, backup e integração externa), centralizando
   as invariantes no domínio sem quebrar a restauração histórica.
4. Definir política explícita para importação de extrato bancário versus
   importação de fatura/cartão, evitando que compra no Crédito receba uma
   `data_liquidacao` antes do pagamento da fatura.

## Validação automatizada

- Testes focados de Timeline/Mobile: **30 passed** após migração para Service.
- Suíte completa: **363 passed, 6 skipped** após migração.
- `python -m compileall -q components services tests`: validado após migração.
- `git diff --check`: validado após migração.
- Nenhuma alteração em produção; nenhum commit, push ou deploy.

## Validação visual manual pendente

A validação visual deve ser realizada na interface Mobile, única interface
ativa e suportada pelo app.py. A antiga interface Desktop não integra mais
a aplicação atual.

- Novembro/2026: confirmar os 111 pagamentos legados no grupo sem data de liquidação; 77 deles são Crédito.
- Compra de outubro liquidada em novembro: confirmar que aparece em novembro
  quando `data_liquidacao` estiver preenchida.
- Confirmar que outubro continua mostrando a data real da compra em detalhes,
  sem confundi-la com data de pagamento.
- Conferir `Todos`, `Pagos`, `Pendentes` e `Mês = TODOS` na interface Mobile.
- Confirmar gráfico por competência com status, categoria, forma e busca.
- Conferir recorrências, parcelamentos e ações de edição/baixa nos cartões.

## Arquivos principais

- `services/timeline_service.py`
- `components/mobile_transactions.py`
- `components/mobile.py`
- `tests/test_transaction_timeline.py`
- `tests/test_mobile.py`
