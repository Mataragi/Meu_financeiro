# Sprint 09 — Analytics de Recorrências

**Status:** itens 09.1 a 09.6 concluídos e validados. Suíte completa aprovada, documentação atualizada e sem alterações de schema ou dados financeiros.
**Data da especificação:** 02 de dezembro de 2026
**Escopo:** painel analítico do módulo Mobile de Recorrências
**Banco de dados:** nenhuma alteração prevista; nenhuma migration autorizada nesta Sprint
**Dependências:** contrato atual de Recorrências (DEC-025), exclusão segura (DEC-035) e regras de vigência/materialização existentes

---

## 1. Objetivo

Evoluir a tela Mobile de Recorrências de uma listagem administrativa para uma visão de gestão que permita compreender o comprometimento mensal atual e a projeção anual das regras recorrentes, com detalhamento por categoria e forma de pagamento.

A análise utiliza as regras da tabela `recorrencias`. Não deve somar novamente as transações materializadas em `transacoes`, pois elas são ocorrências concretas e independentes.

## 1.1 Achados da auditoria prévia

- A documentação do módulo já descrevia o MVP, lifecycle e materialização, mas não possuía contrato de indicadores ou projeção analítica.
- O cabeçalho/docstring de `services/recurrence_service.py` afirmava incorretamente que o serviço não materializava ocorrências. Foi corrigido no item 09.1, sem alteração de comportamento.
- A tabela `recorrencias` já contém os campos necessários para a primeira versão (`valor`, `tipo`, `categoria`, `forma_pagamento`, `dia_programado`, `data_inicio`, `data_fim` e `status_recorrencia`). Não foi identificada necessidade de mudança de schema para este escopo.
- `docs/10_FINANCIAL_INDICATORS.md` descreve indicadores de caixa e transações; esses contratos permanecem separados e não devem ser reutilizados como se regras futuras fossem movimentações realizadas.

## 2. Decisões de produto aprovadas

1. **Indicador mensal:** representa o comprometimento das regras ativas e vigentes no mês-calendário atual.
2. **Status:** somente regras com status atual `Ativa` participam dos indicadores e gráficos financeiros. Regras pausadas e canceladas permanecem acessíveis na administração, mas ficam fora dos valores projetados.
3. **Anos disponíveis:** ano-calendário atual e anos futuros. Anos anteriores não serão oferecidos como projeção histórica.
4. **Visão:** indicadores mensal e anual apresentados lado a lado, com adaptação responsiva à interface Mobile.
5. **Documentação:** esta especificação precede qualquer implementação. Cada item técnico da Sprint deverá ser executado e validado separadamente.

## 3. Regras de cálculo

### 3.1 Universo considerado

Uma regra participa da análise financeira quando:
- `status_recorrencia = Ativa`;
- a data da ocorrência programada está dentro da vigência;
- sua periodicidade é Mensal, única periodicidade suportada atualmente.

A ocorrência programada é calculada a partir de `dia_programado`; dias 29, 30 e 31 são ajustados para o último dia válido do mês. A elegibilidade é verificada pela data programada, e não apenas pela sobreposição entre o mês e o intervalo de vigência. `data_inicio` e `data_fim` são inclusivas.

### 3.2 Indicador mensal atual

O mês de referência é o mês-calendário local atual da aplicação. O comprometimento mensal considera as ocorrências programadas para esse mês, desde que a regra esteja Ativa e a data programada esteja dentro da vigência.

O valor conhecido é a soma dos valores informados dessas ocorrências. Regras sem valor não podem ser convertidas em zero silenciosamente: o painel deve mostrar a quantidade de valores não informados e sinalizar que a soma conhecida está incompleta. Este indicador mensal permanece agrupado pelo mês da ocorrência programada; a regra específica de competência financeira do Crédito definida abaixo aplica-se à projeção anual.

### 3.3 Projeção anual

A projeção anual soma as ocorrências previstas das regras atualmente ativas, respeitando a vigência e agrupando os valores pelo mês/ano da competência financeira:
- Para o ano atual, considerar competências financeiras do mês atual até dezembro; meses anteriores ficam fora da projeção.
- Para anos futuros, considerar competências financeiras de janeiro a dezembro.
- A elegibilidade da ocorrência continua sendo determinada pela data programada, calculada a partir de `dia_programado`, e pela vigência inclusiva (`data_inicio` e `data_fim`).
- Para formas de pagamento diferentes de `Crédito`, a competência projetada corresponde ao mês/ano da própria data programada.
- Para `Crédito`, calcular a competência financeira usando a regra vigente da DEC-019: ocorrências programadas entre os dias 1 e 4 pertencem à fatura do próprio mês; ocorrências a partir do dia 5 pertencem à fatura do mês seguinte. Aliases reconhecidos pelo normalizador oficial também seguem essa regra, sem substituir o rótulo textual preservado para a distribuição.
- Portanto, a projeção de uma competência pode incluir uma ocorrência programada no mês-calendário anterior. Exemplo: uma recorrência programada em 09/12/2026, se elegível, compõe a competência de janeiro/2027.
- O horizonte anual é aplicado depois do cálculo da competência financeira. A ocorrência entra no ano selecionado somente se sua competência financeira pertencer ao horizonte projetado.
- Para calcular janeiro, a seleção de ocorrências candidatas precisa avaliar também o mês-calendário anterior, pois ocorrências de Crédito a partir do dia 5 podem migrar para a competência de janeiro. A mesma lógica deve ser aplicada ao mês inicial do horizonte.
- Cada ocorrência mensal conta uma vez, sem duplicar o mesmo evento entre competências.
- Não incluir ocorrências já materializadas em `transacoes` como valores adicionais; a projeção é calculada a partir das regras e não deve somar os lançamentos gerados.

A projeção anual é uma estimativa baseada no estado atual das regras. Como não existe histórico de transições de status, ela não reconstrói pausas, cancelamentos ou reativações passadas. O cálculo da competência de Crédito deve reutilizar `transaction_service.calcular_competencia_credito`, evitando duplicar a regra de fechamento da DEC-019.

### 3.4 Valores desconhecidos

O valor nulo é informação válida no domínio. Para qualquer período:
- somar somente valores conhecidos;
- contar separadamente as ocorrências sem valor;
- sinalizar que o total conhecido é parcial quando houver valores desconhecidos;
- nunca apresentar valor desconhecido como zero nem inventar estimativa.

O cálculo monetário deverá usar `Decimal`, seguindo o padrão de `financial_service.py`.

### 3.5 Receitas e despesas

Apresentar receitas e despesas separadamente. O saldo recorrente é receitas conhecidas menos despesas conhecidas e também deve ser identificado como parcial quando houver valores desconhecidos em qualquer um dos lados.

## 4. Requisitos funcionais

### RF-01 — Resumo mensal
- Exibir despesas recorrentes conhecidas do mês atual.
- Exibir receitas recorrentes conhecidas do mês atual.
- Exibir saldo recorrente conhecido do mês atual.
- Exibir quantidade de regras ativas vigentes.
- Exibir quantidade de regras/ocorrências com valor não informado.
- Sinalizar totais parciais.

### RF-02 — Projeção anual
- Permitir selecionar o ano atual ou um ano futuro.
- Exibir despesas, receitas e saldo conhecidos projetados para o horizonte selecionado.
- Exibir quantidade de ocorrências projetadas sem valor informado.
- Para o ano atual, iniciar a projeção no mês atual; para anos futuros, iniciar em janeiro.
- Exibir a evolução mensal da projeção ao longo do ano selecionado.

### RF-03 — Distribuição por categoria
- Exibir a distribuição das despesas recorrentes por categoria.
- Mostrar valor conhecido e participação percentual.
- Não atribuir valor às regras cujo valor não foi informado; apresentar sua quantidade separadamente.
- A distribuição respeita o recorte mensal atual dos indicadores.

### RF-04 — Distribuição por forma de pagamento
- Exibir despesas recorrentes por forma de pagamento.
- Mostrar valor conhecido e participação percentual.
- Preservar formas históricas textuais retornadas pelo banco, sem descartar registros por não estarem no catálogo atual.
- A distribuição respeita o recorte mensal atual dos indicadores.

### RF-05 — Filtros e administração
- Preservar os filtros administrativos atuais de status e busca.
- Disponibilizar filtros de tipo, categoria e forma de pagamento para a análise e para a listagem.
- Os filtros analíticos devem atualizar os indicadores e gráficos em conjunto.
- O filtro administrativo de status controla a listagem, mas não inclui regras pausadas/canceladas nos indicadores financeiros.
- A busca textual controla a listagem; não altera o universo financeiro agregado nesta primeira entrega.

### RF-06 — Cartões de regras
- Preservar criação, edição, pausa, reativação, cancelamento e exclusão com confirmação.
- Apresentar descrição, tipo, valor (ou “não informado”), categoria, forma de pagamento, dia programado, vigência e status.
- Não alterar o contrato de exclusão: lançamentos já materializados continuam preservados como transações independentes.

## 5. Requisitos não funcionais e arquitetura

### RNF-01 — Separação de responsabilidades
Criar `services/recurrence_analytics_service.py` para cálculos e agregações analíticas. A camada de interface em `components/mobile_recurrences.py` permanece responsável pela apresentação e interação. O `recurrence_service.py` continua responsável pelo lifecycle e pela consulta das regras.

### RNF-02 — Cálculos testáveis
As funções de cálculo devem ser puras sempre que possível, receber registros e períodos explicitamente e não depender de Streamlit, Supabase ou estado global.

### RNF-03 — Persistência
Reutilizar a consulta existente de regras. Não criar tabela, view, RPC ou migration sem demonstrar necessidade e obter aprovação separada.

### RNF-04 — Performance
Carregar as regras uma vez por renderização/consulta necessária e reutilizar o resultado nas agregações. Não executar uma consulta por gráfico, categoria ou forma de pagamento. Respeitar a estratégia de cache existente e invalidá-la após alterações persistidas de regras.

### RNF-05 — Compatibilidade
Não alterar a materialização idempotente, lifecycle, regras de Crédito, transações históricas ou contrato de recorrências.

### RNF-06 — Interface
Mobile-first, consistente com a tela de Transações, sem remover a lista administrativa atual. O resumo mensal e a projeção anual devem aparecer lado a lado quando houver espaço e empilhar em telas estreitas.

## 6. Arquitetura proposta

```text
components/mobile_recurrences.py
  ├─ apresentação dos indicadores e gráficos
  ├─ filtros e seleção do ano
  └─ administração das regras
          |
          v
services/recurrence_analytics_service.py
  ├─ seleção de regras elegíveis por período
  ├─ cálculo mensal e anual com Decimal
  ├─ agregação por categoria e pagamento
  └─ preparação da série mensal
          |
          v
services/recurrence_service.py
  └─ consulta cacheada das regras e lifecycle
          |
          v
services/database.py
  └─ persistência atual, sem mudança de schema prevista
```

O novo serviço analítico não deverá importar Streamlit nem acessar o banco diretamente. Receberá registros preparados pelo serviço de recorrências e devolverá estruturas de dados prontas para apresentação.

## 7. Plano de execução incremental

| Item | Entrega | Validação independente |
|---|---|---|
| 09.1 | Contrato e funções de cálculo do serviço analítico | **Concluído:** testes unitários do novo serviço, incluindo elegibilidade, datas, Decimal, valores nulos e competência do Crédito |
| 09.2 | Indicadores mensal e anual | **Concluído:** testes de horizonte, vigência, receitas, despesas, saldo conhecido, valores ausentes e virada de competência |
| 09.3 | Agregações e séries para gráficos | **Concluído:** distribuição de despesas por categoria/pagamento e série mensal reconciliada com a projeção anual |
| 09.4 | Integração visual dos indicadores e gráficos | **Concluído:** resumo mensal compacto e 1 gráfico de categorias no padrão de Transações; layout conferido e aprovado em viewport Mobile |
| 09.5 | Integração dos filtros e cartões | **Concluído:** filtros analíticos de tipo, categoria e forma de pagamento; status e busca restritos à administração; regressão validada |
| 09.6 | Auditoria final e documentação | **Concluído:** lifecycle, coerência entre serviços, fronteiras de leitura, documentação, compilação e suíte completa validados |

Não implementar mais de um item da Sprint por execução. Cada item deve possuir diff revisável, testes e possibilidade de rollback.

## 8. Critérios de aceite

- [x] Mês de referência é recebido explicitamente pelo serviço; a interface fornece a data local da aplicação, sem data fixa no código.
- [x] Somente regras atualmente Ativas e vigentes participam dos valores financeiros.
- [x] Pausadas e Canceladas permanecem fora dos totais.
- [x] O ano atual projeta competências financeiras do mês atual até dezembro.
- [x] Anos futuros projetam competências financeiras de janeiro a dezembro.
- [x] A elegibilidade respeita a data programada da ocorrência e as datas de início/fim inclusivas.
- [x] Dias 29, 30 e 31 seguem o último dia válido do mês.
- [x] Formas diferentes de Crédito são agrupadas pela competência do mês da ocorrência programada no indicador mensal.
- [x] Crédito é agrupado pela competência financeira calculada conforme DEC-019, reutilizando `transaction_service.calcular_competencia_credito`.
- [x] Uma ocorrência de Crédito programada a partir do dia 5 pode compor a competência do mês seguinte, inclusive atravessando dezembro/janeiro.
- [x] A busca de ocorrências candidatas avalia o mês-calendário anterior ao início do horizonte para não perder ocorrências de Crédito transferidas para a primeira competência projetada.
- [x] A seleção do ano considera o ano da competência financeira, não necessariamente o ano da data programada.
- [x] Ocorrências não são duplicadas ao atravessar a fronteira entre meses/anos.
- [x] Valores nulos são contados e sinalizados; nunca tratados como zero.
- [x] Totais parciais são identificados separadamente para receitas, despesas e saldo.
- [x] Receitas, despesas e saldo conhecido são calculados separadamente.
- [x] Distribuições por categoria e forma de pagamento reconciliam com o total conhecido de despesas do mês.
- [x] A série anual reconcilia com a soma dos meses projetados para receitas, despesas, saldo e ocorrências sem valor.
- [x] Ocorrências já materializadas não são somadas novamente; os indicadores usam exclusivamente as regras de recorrência.
- [x] A interface fornece a data civil local de São Paulo como referência dos indicadores, sem data fixa no código.
- [x] O painel Mobile exibe resumo mensal compacto com despesas recorrentes, receitas e saldo previsto.
- [x] A tela principal apresenta um único gráfico horizontal de despesas por categoria, seguindo o padrão visual de Transações.
- [x] A tela principal não apresenta tabelas analíticas, gráfico por forma de pagamento ou série anual.
- [x] Valores ausentes são sinalizados sem serem convertidos em zero.
- [x] Projeção anual, distribuição por pagamento e série mensal permanecem disponíveis no serviço analítico para usos futuros.
- [x] A listagem carrega as regras uma única vez e reutiliza os registros em todos os agregados; não há consulta Supabase individual por gráfico.
- [x] Filtros analíticos de tipo, categoria e forma de pagamento atualizam os agregados em conjunto.
- [x] Filtros analíticos também restringem a listagem administrativa.
- [x] Status e busca continuam controlando somente a listagem; não alteram os agregados.
- [x] Opções de categoria e forma de pagamento preservam valores históricos encontrados nos registros.
- [x] Ações administrativas existentes permanecem funcionais após a integração dos filtros; regressões de Service para criação/edição/pausa/reativação/cancelamento e AppTest para exclusão com confirmação/cancelamento.
- [x] Nenhuma migration ou escrita em produção foi executada nesta etapa.

## 9. Riscos e limites conhecidos

1. O status persistido representa o estado atual; não há histórico temporal de pausas/cancelamentos. A projeção não pode afirmar como a regra se comportou no passado.
2. Valores desconhecidos impedem afirmar que a soma conhecida representa o compromisso total completo. A UI deve deixar essa limitação explícita.
3. O valor anual representa ocorrências previstas no horizonte definido, não um gasto realizado nem uma previsão baseada em transações históricas.
4. Alterar a regra não reescreve ocorrências já materializadas, conforme contrato atual.
5. A periodicidade permanece exclusivamente mensal. Outras frequências estão fora desta Sprint.

## 10. Fora de escopo

- Histórico de alterações de status.
- Reconstrução de projeções históricas.
- Novas periodicidades.
- Valores variáveis por ocorrência.
- Edição em lote.
- Alterações em transações materializadas.
- Nova tabela, RPC, view ou migration sem decisão separada.
- Alterações no Dashboard, Timeline ou indicadores financeiros globais.

## 11. Estado de execução

Os itens 09.1 a 09.6 estão concluídos. O layout simplificado e os filtros analíticos foram conferidos e aprovados em viewport Mobile. Os filtros de tipo, categoria e forma de pagamento atualizam agregados e listagem; status e busca permanecem restritos à administração e não alteram o universo financeiro. `services/recurrence_analytics_service.py` mantém a geração de ocorrências, indicadores mensal/anual, distribuições e série mensal, sem acesso direto ao banco ou à interface. `components/mobile_recurrences.py` apresenta um resumo mensal compacto e um único gráfico horizontal de despesas por categoria, no padrão visual de Transações, seguido da listagem administrativa.

O serviço expõe `calcular_indicador_mensal(recorrencias, referencia)`, `calcular_projecao_anual(recorrencias, ano, referencia)`, `distribuir_despesas_por_categoria(recorrencias, referencia)`, `distribuir_despesas_por_forma_pagamento(recorrencias, referencia)` e `calcular_serie_mensal_projecao_anual(recorrencias, ano, referencia)`. As distribuições consideram somente despesas do mês programado. Os percentuais usam como denominador apenas os valores conhecidos; grupos sem valor continuam presentes com contagem própria. Percentual fica `None` quando não há total conhecido para calcular a participação. Rótulos históricos de forma de pagamento são preservados; aliases reconhecidos são normalizados apenas para determinar a regra de competência financeira, sem alterar o rótulo exibido.

A série mensal gera todos os meses do horizonte, inclusive meses sem ocorrências, e agrupa uma única lista anual de ocorrências pela competência financeira. Dessa forma, a série reconcilia com o resumo anual sem duplicar ocorrências deslocadas pelo Crédito. Receitas, despesas, saldo, quantidades e valores desconhecidos permanecem separados em cada ponto mensal.

O indicador mensal agrupa pela competência programada; a projeção anual e a série agrupam pela competência financeira, iniciando no mês de referência para o ano corrente ou em janeiro para anos futuros. Para Crédito, a ocorrência do mês anterior pode integrar a primeira competência do horizonte, conforme DEC-019. A elegibilidade continua centralizada em `recurrence_service.elegivel_para_competencia`; a data programada é obtida por `recurrence_service.data_programada_no_periodo`.

**Validação dos itens 09.5 e 09.6:** testes direcionados e suíte completa aprovados (`534 passed, 13 skipped`). Os testes cobrem filtros analíticos, preservação de valores históricos, independência dos filtros administrativos e lifecycle: criação, edição, pausa, reativação, cancelamento e exclusão. A exclusão e seu cancelamento foram validados por AppTest; as demais transições foram cobertas no Service. `compileall` e `git diff --check` também aprovados.

A camada visual usa data local de `America/Sao_Paulo`, apresenta valores conhecidos sem transformar valores nulos em zero e mantém explícita a distinção entre mês programado e competência financeira do Crédito. A listagem administrativa foi preservada abaixo do painel. O AppTest confirma um indicador principal, um gráfico de categorias, ausência de tabelas e seletor anual na tela principal, além do alerta de valores ausentes. O usuário conferiu e aprovou o layout em viewport Mobile. Os filtros analíticos são apresentados em um expander para não competir com o resumo visual. Não houve alteração no schema, migrations, materialização ou dados financeiros. Nenhuma escrita em produção foi executada.
