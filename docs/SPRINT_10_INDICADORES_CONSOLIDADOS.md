# Sprint 10 — Indicadores Financeiros Consolidados

**Status:** concluída e validada. Suíte completa: 553 aprovados, 13 ignorados.
**Data:** 07 de dezembro de 2026
**Escopo:** integração de projeções recorrentes ao saldo projetado e simplificação dos indicadores Mobile.
**Banco de dados:** nenhuma alteração de schema ou migration prevista.
**Dependências:** DEC-019, DEC-028, DEC-029 e DEC-036; Sprints 03 e 09.

---

## 1. Objetivo

Consolidar a leitura financeira principal em quatro indicadores de ação:

- **Pago:** despesas efetivamente pagas na competência selecionada.
- **Pendente:** despesas pendentes materializadas na competência selecionada.
- **Saldo disponível:** caixa real, calculado exclusivamente com o saldo inicial e liquidações efetivas.
- **Saldo projetado:** saldo disponível, acrescido das receitas pendentes e reduzido pelas despesas pendentes, incluindo ocorrências de regras recorrentes ainda não materializadas dentro do horizonte financeiro.

Os indicadores removidos da apresentação principal são **Saldo calculado** e **Resultado acumulado**. A remoção é somente visual nesta Sprint; cálculos e campos existentes não devem ser eliminados sem auditoria de dependências.

## 2. Contrato do Saldo Projetado

Para uma data de referência:

    saldo_projetado =
        saldo_disponivel
        + receitas_pendentes_materializadas
        - despesas_pendentes_materializadas
        + receitas_recorrentes_nao_materializadas
        - despesas_recorrentes_nao_materializadas

A parte materializada continua obedecendo à competência (mes + ano) e à data efetiva de liquidação. As regras recorrentes complementam a previsão somente quando a ocorrência ainda não existe em transacoes.

## 3. Universo de ocorrências recorrentes

Uma ocorrência recorrente ainda não materializada pode complementar o projetado quando:

- pertence a uma regra atualmente Ativa;
- a data programada está dentro da vigência inclusiva (data_inicio e data_fim);
- sua competência financeira está entre o mês-calendário local atual e a referência selecionada;
- sua competência financeira é igual ou anterior à referência selecionada;
- não existe transação com a mesma chave (recorrencia_id, competencia_ocorrencia).

A geração percorre o mês-calendário atual até a competência de referência. A busca considera também o mês programado anterior quando necessário para aplicar o deslocamento de competência do Crédito. Assim, uma ocorrência do mês atual cujo dia programado já passou continua prevista se ainda não foi materializada; uma ocorrência programada no mês anterior também pode entrar quando pertence à fatura atual. Competências financeiras anteriores ao mês atual não são reconstruídas.

## 4. Regras de negócio e integridade

1. **Transação materializada é a fonte de verdade.** Se a chave da ocorrência já existe em transacoes, a recorrência não é somada novamente. Valor e status da transação prevalecem, inclusive após edição da regra.
2. **Edição de regra:** o novo valor vale somente para ocorrências futuras ainda não materializadas. Histórico já materializado permanece intacto.
3. **Status:** somente regras atualmente Ativas participam. Pausadas e Canceladas não geram novas previsões; transações já materializadas continuam compondo o histórico.
4. **Vigência:** os limites de início e fim são inclusivos e avaliados pela data programada.
5. **Crédito:** a competência financeira usa a regra central de transaction_service.calcular_competencia_credito (DEC-019). Dias 1 a 4 pertencem à fatura do próprio mês; a partir do dia 5, à fatura seguinte. Uma ocorrência de dezembro pode, portanto, compor janeiro.
6. **Valores desconhecidos:** valor nulo não equivale a zero. O valor conhecido entra na soma, mas a projeção deve ser identificada como parcial e informar a quantidade de ocorrências sem valor.
7. **Caixa real:** recorrências não materializadas nunca alteram saldo_disponivel, abertura, movimentação liquidada ou fechamento real.
8. **Sem duplicação de camada:** a regra pertence aos Services. components/mobile.py apenas apresenta os resultados.
9. **Persistência:** nenhuma ocorrência é materializada por causa do cálculo. A projeção é somente leitura e não executa INSERT, UPDATE, RPC ou migration.

## 5. Experiência Mobile

A apresentação principal passa a ter dois grupos com dois cartões cada:

- **Resumo do mês:** Pago e Pendente.
- **Posição financeira:** Saldo disponível e Saldo projetado.

Saldo calculado e Resultado acumulado deixam de ocupar espaço na tela principal. A configuração do saldo inicial e a informação de abertura/movimentação liquidada permanecem disponíveis. Quando existirem recorrências sem valor, a interface sinaliza que o saldo projetado é parcial.

Os filtros da Timeline continuam independentes dos indicadores.

## 6. Arquitetura

- services/recurrence_analytics_service.py: gera ocorrências futuras elegíveis, aplica a competência financeira e remove as já materializadas pela chave de identidade.
- services/financial_service.py: incorpora as somas recorrentes ao saldo projetado, preservando o cálculo de caixa real e expondo metadados de parcialidade.
- services/recurrence_service.py: fornece as regras atuais por sua consulta cacheada existente.
- components/mobile.py: exibe os quatro indicadores e a sinalização de previsão parcial.

Nenhuma regra financeira nova deve ser implementada diretamente na interface.

## 7. Critérios de aceite

- Uma ocorrência recorrente ainda não materializada altera somente o saldo projetado.
- Uma ocorrência já materializada não é somada duas vezes, independentemente de estar Pendente ou Pago.
- Alterar o valor da regra não altera o valor da transação materializada.
- Regras Pausadas ou Canceladas não geram previsões.
- Datas fora da vigência não geram previsões.
- A competência de Crédito respeita DEC-019, inclusive virada de ano.
- Ocorrências sem valor são sinalizadas como previsão parcial.
- Saldo disponível permanece idêntico com ou sem regras recorrentes.
- Referências anteriores à data local atual não recebem previsões retrospectivas.
- A interface apresenta somente Pago, Pendente, Saldo disponível e Saldo projetado como indicadores principais.
- Suíte de testes aprovada, sem acesso ou alteração do Supabase de produção.

## 8. Fora de escopo

- Alterar schema, criar tabelas ou migrations.
- Materializar ocorrências futuras durante a leitura dos indicadores.
- Reconstruir histórico de status de regras recorrentes.
- Excluir campos ou cálculos de domínio sem auditoria de dependências.
- Alterar o painel analítico da tela de Recorrências.
