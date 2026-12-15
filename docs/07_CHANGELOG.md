# Financeiro Pro

# Changelog

Todas as mudanças relevantes deste projeto serão documentadas neste arquivo.

O formato deste documento é inspirado no padrão **Keep a Changelog**.

---

# [Unreleased]

## Added
- Sprint 12.4: auditoria final de segurança e documentação; endurecimento do `.gitignore` para arquivos `.env`, revisão das barreiras de acesso, das migrations e dos limites da homologação externa.
- Sprint 12.3: testes funcionais ponta a ponta da interface Mobile ao Transaction Service e repositório de teste, com reconciliação dos indicadores financeiros, ciclo de compra no Crédito/fatura sem despesa duplicada e parcelamento na virada de ano com exclusão integral do grupo.
- Sprint 12.2: módulo `services/logging_config.py` com configuração idempotente de logging, namespace `financeiro_pro` e registro seguro de falhas com tipo e localização dos frames, sem mensagem da exceção.
- Testes para configuração de logging, idempotência, proteção contra exposição de mensagens sensíveis e registro de falhas inesperadas no backup.
- Sprint 11: GitHub Actions executa Ruff, compilação e suíte completa com PostgreSQL efêmero; workflow sem secrets e com `contents: read`.
- `requirements-dev.txt` fixa Ruff 0.17.6; SDK Supabase fixado em 2.31.0 após validação no ambiente do projeto.
- `scripts/run_local.sh` inicia o app somente com Supabase local, exigindo credenciais loopback e definindo `FINANCEIRO_PRO_ENV=local` no processo.
- Testes PostgreSQL reais para exclusão atômica de recorrências, preservação das transações, falha/rollback e privilégios de execução.
- DEC-038: contrato de qualidade automatizada antes da integração.
- Sprint 10 e DEC-037: saldo projetado passou a incorporar ocorrências recorrentes futuras ainda não materializadas, com deduplicação pela chave da ocorrência, competência de Crédito pela DEC-019 e sinalização de valores desconhecidos.
- Previsão recorrente integrada ao Financial Service sem materialização ou escrita no banco durante a leitura dos indicadores.
- Detalhamento expansível do Saldo projetado lista pendências individuais e recorrências ainda não materializadas, reutilizando os dados do Financial Service sem recalcular regras ou executar novas consultas.
- Filtros da interface Mobile reorganizados em um único expander recolhido por padrão, reunindo período, status, tipo, categoria, forma de pagamento e busca; a Timeline recebe os valores selecionados sem manter controles duplicados no fragmento.
- Testes de projeção recorrente, duplicidade, edição da regra, status, valores ausentes e virada de ano.

- Réplica local anonimizada: exportação read-only da produção para pacote compactado com SHA-256 e anonimização de textos livres; importação separada apenas no PostgreSQL local, com dry-run padrão e confirmação explícita para substituição transacional.
- ADR-010: isolamento explícito dos ambientes de execução e das réplicas locais.
- Cliente Supabase com seleção fail-closed entre `production`, `demo` e `local`; o modo local aceita somente loopback na porta 54321 e não lê credenciais remotas.
- Inicialização tardia do cliente Supabase e contagem de chamadas reais `execute()` por interação, integrada aos logs `[PERF]`.
- Isolamento Mobile ampliado com fragmentos para formulário/lista de Recorrências e áreas de Ações, Ferramentas e Dívidas Informais na barra lateral.
- Indicadores de posição financeira consolidados com saldo inicial configurável, data-base, caixa por liquidação efetiva, resultado por competência e saldo projetado; saldo de abertura é transportado por cálculo, sem lançamentos de fechamento.
- DEC-036: regras de negócio para projeção de recorrências somente com regras atualmente Ativas, vigência inclusiva e tratamento explícito de valores desconhecidos.

- Serviço de Analytics de Recorrências com geração de ocorrências, indicadores mensal/anual, distribuição de despesas por categoria/forma de pagamento e série mensal reconciliada; valores ausentes preservados, aliases reconhecidos de Crédito tratados pela competência da fatura e rótulos textuais mantidos.
- Painel Mobile de Recorrências simplificado com resumo mensal e um gráfico horizontal de despesas por categoria no padrão visual de Transações; filtros de tipo, categoria e forma de pagamento atualizam agregados e listagem, enquanto status e busca permanecem administrativos.
- Backup de transações CSV versão 1 com UUID, contagem declarada e checksum SHA-256 para detectar arquivos incompletos, misturados ou alterados.
- Migration `20261202160424_add_atomic_recurrence_deletion.sql`: timestamp local alinhado ao histórico remoto de produção; definição da RPC e privilégios confirmados por leitura.
- Leitura de backup sem inferência automática de tipos, validação integral de colunas e preservação de formas de pagamento legadas.
- Compatibilidade de restauração com CSVs legados sem metadados de versão, mantendo validação estrita de campos conhecidos.

- Ação de pagamento da fatura de Crédito integrada ao menu lateral Mobile
  **Ações > Dar baixa**, junto à baixa individual/em lote.
- DEC-030, DEC-031 e DEC-032: contratos de backup de transações, ciclo de vida
  do importador CSV legado e validação de liquidação no PostgreSQL.
- Migração 20261128143203_restrict_data_api_access.sql: remove privilégios diretos dos papéis públicos e da Data API nas tabelas financeiras.
- Migração 20261128143239_enforce_credit_invoice_settlement.sql: RPC de
  liquidação com modo explícito para pagamento de fatura de Crédito.
- Migração 20261128143504_restrict_rls_auto_enable_execution.sql: remove a
  execução direta da função auxiliar de RLS pelos papéis da Data API.
- Parser de extratos endurecido: identificação de colunas pelo nome, suporte a
  ordem variável e tratamento de valores numéricos e brasileiros.
- DEC-029 e docs/SPRINT_05_INVARIANTES_CREDITO.md: contrato único para
  criação, edição, competência e liquidação de compras no Crédito.
- Normalizador de novas transações no Transaction Service, compartilhado por
  inserção comum, recorrências e integrações externas, mantendo a restauração
  histórica deliberadamente separada.
- Timeline Mobile unificada: pagos com data conhecida são ordenados por
  `data_liquidacao`; pendentes, por `criado_em` dentro da competência; pagos
  legados sem liquidação permanecem em grupo separado pela competência.
- Gráfico de despesas por categoria mantido visível em todos os filtros de status,
  calculado sobre os lançamentos da competência, independentemente do recorte
  cronológico usado para posicionar os cartões da Timeline.
- Preparação isolada dos dados e regras de data movida para
  `services/timeline_service.py`, respeitando a separação entre Services e UI,
  sem nova tabela ou migração.
- DEC-028 consolidou a semântica de data da operação, competência da fatura,
  cadastro e liquidação; pagos legados sem data de liquidação agora permanecem
  visíveis pela competência em grupo separado, sem data fictícia.
- Auditoria documental do modelo financeiro registrada em
  `docs/AUDITORIA_MODELO_FINANCEIRO_TIMELINE.md`, incluindo riscos e etapas futuras.
- Consulta somente de leitura identificou 697 pagamentos legados sem
  `data_liquidacao` em 2026 (R$ 139.121,64); consulta detalhada documentada em
  `scripts/audit_legacy_liquidations.sql`, sem atualização de dados.

## Fixed

- Campos opcionais vazios no CSV são normalizados para valores nulos; vencimento e campos de parcelamento são validados e convertidos para inteiros antes da RPC.
- A restauração preserva formas de pagamento textuais históricas fora do catálogo atual, evitando a falha de todo o lote por evolução das opções do app.

## Changed

- Logs de desempenho `[PERF]` passaram a usar `logging` padronizado, incluindo etapas da Timeline; falhas inesperadas nas operações de saldo inicial e backup passaram a registrar tipo e frames sem expor mensagens brutas de exceções externas.
- Mobile simplificado para quatro indicadores principais: Pago, Pendente, Saldo disponível e Saldo projetado. Saldo calculado e Resultado acumulado saíram da apresentação principal, sem remoção dos cálculos de domínio.

- Nova Transação e a Timeline passaram a usar `st.fragment` para que interações locais não reconstruam métricas, recorrências e barra lateral; gravações bem-sucedidas continuam provocando atualização completa.
- A geração do backup foi movida para uma ação explícita. A barra lateral não consulta mais o histórico completo nem serializa o CSV em cada rerun.
- O download do backup usa `on_click="ignore"` e o snapshot preparado é descartado no próximo rerun, evitando manter um arquivo desatualizado após outras interações.
- Documentação alinhada ao estado atual da aplicação: somente a interface Mobile é ativa e suportada. O entrypoint app.py não integra a antiga interface Desktop; componentes remanescentes são identificados como código legado.
- A listagem Mobile passou a oferecer os filtros `Todos`, `Pendentes` e
  `Pagos` em uma única Timeline cronológica.
- Pagos com data_liquidacao são filtrados e posicionados pelo dia efetivo
  da liquidação. Pagos legados sem essa data permanecem visíveis pela competência,
  em grupo separado e sem data cronológica; data_transacao é apenas a data da
  operação e nunca substitui a data de pagamento. Pendentes são filtrados pela
  competência e ordenados por criado_em. Regra vigente: DEC-028.
- O filtro de ano/mês usa a data_liquidacao para pagos com data conhecida,
  e a competência para pendentes e pagos legados sem data de liquidação.
  `criado_em` ordena pendências dentro da competência. `Mês = TODOS` mostra
  o ano selecionado, respeitando essas mesmas regras.
- Registros sem a data de referência necessária permanecem agrupados ao final
  e são sinalizados para revisão, sem datas artificiais.
- Corrigida a renderização HTML dos detalhes dos cartões da Timeline: o conteúdo
  do bloco de detalhes não é mais interpretado pelo Markdown como código.
- Edição de transações passa a permitir preencher `data_transacao` ausente,
  mantendo-a independente de `data_liquidacao`.
- Forma de pagamento pode ser corrigida em transações já pagas, incluindo
  conversão para Crédito, sem alterar o status nem a data de liquidação.
  Forma de pagamento e liquidação são dimensões independentes.
- O PostgreSQL passou a validar o modo de liquidação: baixa comum rejeita
  Crédito; pagamento especializado exige somente Despesas no Crédito de uma
  única competência. A migração deve preceder o deploy do cliente atualizado.
- DEC-033 formaliza as validações do domínio de Dívidas Informais, mantendo
  esse módulo independente do fluxo principal de caixa.
- Debt Service rejeita valores não finitos ou não positivos, pessoa/descrição
  vazias, tipos inválidos e tentativas de alterar campos de sistema.
- A interface de dívidas informa falhas de validação e exige valores positivos.

- Novas transações e edições rejeitam valores negativos ou não finitos; compras
  no Crédito só podem ser Despesas.
- A RPC reconhece aliases históricos de tipo e forma de pagamento ao validar o pagamento de fatura, mantendo compatibilidade com Saída/Saida e Cartão de Crédito.
- A restauração de backup usa uma única RPC transacional, sem carregar o histórico inteiro em memória, e serializa submissões concorrentes.
- Restauração de backup passou a exigir tabela de transações vazia por RPC
  atômica com lock no PostgreSQL; ocorrências restauradas perdem o vínculo de
  recorrência e permanecem como histórico independente.
- A interface de backup informa que o CSV contém somente transações e não inclui
  dívidas informais, regras de recorrência ou saldo inicial.
- O importador CSV legado permanece fora da interface Mobile até receber prévia,
  diagnóstico de linhas e proteção contra reimportação duplicada.
- Edição da data real de uma compra no Crédito recalcula a competência pela
  regra de fechamento e exibe a competência resultante antes de salvar.
- A baixa genérica passou a rejeitar compras no Crédito; somente o fluxo de
  pagamento da fatura pode liquidá-las.
- A competência previamente calculada de cada parcela é preservada. Duplicações
  e clonagens de Crédito não copiam a data da compra original para uma nova
  obrigação futura.
- Integrações externas normalizam competência antes da deduplicação, evitando
  que a mesma compra seja procurada na competência errada.

- Novas transações: Crédito inicia como Pendente; PIX e Débito iniciam como Pago,
  com opção explícita de alterar para Pendente. Dinheiro e Outro preservam a
  escolha manual com Pendente como padrão.

- Filtro de tipo de transação no Mobile para visualizar Todos, Receitas ou
  Despesas, combinável com os filtros de status, categoria e forma de
  pagamento. Os indicadores financeiros permanecem independentes desse filtro.

- Central de Ferramentas no Mobile com backup e restauração de backup.
- Ações contextuais por transação no Mobile com edição, exclusão e duplicação.
- Registrador de transações externas em `services/external_transaction_service.py`, com validação, normalização e proteção determinística contra duplicidade.
- Campos `data_transacao` e `forma_pagamento` no domínio de transações.
- Porta `services/chatgpt_bridge.py` para receber payloads estruturados produzidos pelo ChatGPT e encaminhá-los ao fluxo oficial.
- Etapa de preparação de transações externas sem persistência até a confirmação explícita do usuário.
- Revalidação e nova checagem de duplicidade no momento da confirmação antes da persistência.
- Teste ponta a ponta do fluxo ChatGPT → preparação → confirmação → Transaction Service → Repository.
- Formalização da ação futura `Pagar Fatura` como baixa em lote dos lançamentos de Crédito pendentes da competência selecionada.
- Taxonomia oficial de categorias financeiras para separar finalidade econômica de forma de pagamento e preparar futuras análises e gráficos.
- Fundação persistente de Recorrências com regra mensal, valor opcional, lifecycle separado e identidade de ocorrência preparada para idempotência.

## Changed

- Saldo transportado implementado de forma automática: a abertura de cada competência mensal é derivada do fechamento real do mês anterior, com base nas datas efetivas de liquidação. Não são criados lançamentos artificiais ou saldos mensais persistidos.

- DEC-017 revisada: o ciclo financeiro passa a acompanhar a competência mensal (`mes` + `ano`), do primeiro ao último dia do mês. Parcelas de salário e receitas extras na mesma competência não criam ciclos adicionais. A data real de transação e liquidação permanece preservada.

- A interface Mobile voltou a apresentar os indicadores operacionais Pago,
  Pendente e Saldo calculado por competência, preservando-os junto aos
  indicadores consolidados Saldo disponível, Resultado acumulado e
  Saldo projetado.
- A configuração do saldo inicial passou a ter formulário próprio na
  interface Mobile, sem assumir saldo zero ou estimar valores históricos.

- Aplicação principal passou a iniciar exclusivamente a interface Mobile.
- A lista de transações do Mobile deixou de usar tabela para apresentar registros em cartões expansíveis, mantendo as ações individuais ocultas até a interação do usuário.
- `database.py` foi consolidado como Repository de persistência, sem acoplamento com Streamlit.
- A invalidação de cache passou a limpar apenas a função cacheada afetada, evitando a limpeza global desnecessária de todos os dados em cache.
- Regras de transações foram centralizadas em `transaction_service.py` e a infraestrutura de cache foi isolada.
- Components passaram a acessar transações e dívidas por meio dos Services correspondentes.
- A documentação funcional passou a separar categoria de forma de pagamento e registrar o tratamento específico das compras no Crédito.
- O contrato da automação externa passou a prever `forma_pagamento` como evolução necessária antes da integração automática.
- A visualização em tabela permanece como modo alternativo de conferência e análise, enquanto os cartões seguem como apresentação principal no Mobile.
- Flutter foi registrado como evolução futura da interface, sem transformar a etapa atual em uma reescrita visual do Streamlit.
- Novos lançamentos passam a registrar a data da operação separadamente da data de criação do registro.
- Compras com forma de pagamento `Crédito` são criadas como `Pendente`; a baixa para `Pago` ocorre somente após o pagamento da fatura.
- O histórico existente permanece preservado sem preenchimento automático de `forma_pagamento` ou `data_transacao`.
- A ponte ChatGPT passou a separar preparação e confirmação, evitando persistência automática durante a recepção do payload.
- Sprint 02 — Automação de Lançamentos — foi concluída após validação ponta a ponta do fluxo externo.
- Sprint 03 — Item 1 — formalizou a semântica de `data_transacao`, `mes` + `ano`, `vencimento` e `criado_em`, mantendo esses conceitos separados.
- Sprint 03 — Item 2 — originalmente formalizou ciclos entre recebimentos principais. Essa regra foi substituída pela DEC-017 revisada: um ciclo por competência mensal, do primeiro ao último dia do mês.
- Sprint 03 — Item 3 — formalizou saldo de abertura, saldo real, pendências, saldo projetado, saldo de encerramento e saldo transportado entre ciclos.
- O saldo transportado passou a ser definido como relação entre ciclos mensais, sem criação de transação artificial de `Fechamento`.
- O saldo inicial do primeiro ciclo passou a ser tratado conceitualmente como posição de abertura confirmada pelo usuário, separada das transações financeiras.
- Sprint 03 — Item 4 — formalizou a competência das compras no Crédito, o fechamento no dia 05, o parcelamento por competências e o fluxo de pagamento da fatura.
- Compras no Crédito feitas do dia 01 ao 04 pertencem à fatura do próprio mês; compras feitas do dia 05 em diante pertencem à fatura do mês seguinte.
- A primeira implementação de fatura será um agrupamento lógico por `tipo`, `forma_pagamento`, `mes` e `ano`, sem tabela física específica de `faturas`.
- Sprint 03 — Item 5 — formalizou que transferências entre contas do casal usadas apenas como rota de pagamento não serão registradas como novas receitas ou despesas.
- Movimentações entre a conta familiar e a corretora foram formalmente separadas do fluxo de receitas e despesas, evitando que aportes ou retiradas de patrimônio sejam contabilizados como despesa ou receita.
- O domínio completo de contas, investimentos e patrimônio permanece como evolução futura, sem criação de infraestrutura específica nesta Sprint.
- Sprint 03 — Item 6 — consolidou o contrato externo conceitual: payloads devem separar descrição, valor, tipo, status, categoria, forma de pagamento, data da transação, competência e vencimento.
- A nomenclatura financeira do domínio passa a usar `Receita` e `Despesa` em lugar de `Entrada` e `Saída`.
- `Receita` representa dinheiro que entra no patrimônio familiar vindo de fora; `Despesa` representa dinheiro efetivamente gasto.
- `categoria` representa a finalidade econômica da movimentação, enquanto `forma_pagamento` representa como a movimentação foi paga ou recebida.
- O contrato externo passa a tratar `vencimento` como opcional quando não existir obrigação futura, evitando datas artificiais em operações já liquidadas.
- A IA continua responsável por interpretar e propor dados estruturados, enquanto o Financeiro Pro permanece responsável por validar regras, normalizar dados, verificar duplicidade e persistir lançamentos após confirmação.
- A migração histórica de `Entrada`/`Saída` para `Receita`/`Despesa`, assim como a reorganização histórica das categorias, permanece separada da formalização do contrato para ser executada de forma controlada e testada.
- Sprint 03 — Item 7 — iniciou a auditoria da suíte de testes e registrou as lacunas de cobertura do novo modelo financeiro antes da implementação das regras em produção.
- A estratégia de testes passou a priorizar ciclos financeiros, saldos de abertura e projetado, Crédito e fatura, transferências/patrimônio, contrato externo e compatibilidade histórica.
- Recorrências permanecem separadas de Parcelamentos; esta etapa não implementa UI, sincronização automática, scheduler, materialização ou integração externa.

## Fixed

- A criação mobile de transações pagas agora captura e envia a data efetiva de
  liquidação, inclusive em parcelamentos.
- Restaurações de backup passaram a usar fluxo histórico controlado, preservando
  pagamentos legados sem data sem enfraquecer a criação nova.
- A importação de extratos utiliza a data presente no arquivo como data da
  transação e liquidação, sem criar datas artificiais.
- Desktop e mobile passaram a exibir os três indicadores financeiros pela
  mesma camada consolidada e pelo histórico completo.
- A liquidação de fatura passou a rejeitar competências diferentes e itens que
  não sejam despesas de Crédito pendentes.
- Falhas esperadas de liquidação recebem feedback na interface sem anúncio de
  sucesso prematuro.

---


# [0.9.0]

## Added

### Estrutura inicial

- Cadastro de transações.
- Edição de transações.
- Exclusão de transações.
- Dashboard financeiro.
- Parcelamentos automáticos.
- Importação de extratos.
- Backup.
- Dívidas informais.

### Arquitetura

- Modularização do projeto.
- Separação em components, services e utils.
- Integração com Supabase.

### Interface

- Interface Mobile.
- Interface Desktop.
- Integração da data efetiva de liquidação nas ações mobile e dashboard; pagamento de fatura de Crédito separado da baixa genérica, com total e quantidade de compras e sem criar despesa duplicada.
