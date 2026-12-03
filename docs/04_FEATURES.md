# Financeiro Pro

# Features Documentation

**Versão do Documento:** 1.2

**Compatível com:** Financeiro Pro v0.9.x

**Status:** Documento Vivo

**Última atualização:** 02 de dezembro de 2026

---

# 1. Objetivo

Este documento descreve todas as funcionalidades disponíveis no Financeiro Pro.

Seu objetivo é servir como referência funcional do sistema.

Cada funcionalidade é documentada com:

- objetivo;
- funcionamento;
- regras de negócio;
- dependências;
- limitações;
- possibilidades de evolução.

Este documento não descreve implementação técnica.

Essa responsabilidade pertence ao documento **Architecture**.

---

# 2. Organização

O Financeiro Pro está dividido nos seguintes módulos.

```

Financeiro Pro

├── Transações
├── Parcelamentos
├── Dashboard
├── Importação
├── Backup
├── Dívidas Informais
└── Sistema

```

Cada módulo representa um conjunto de funcionalidades relacionadas.

---

# 3. Módulo: Transações

## Status

🟢 Estável

## Objetivo

Permitir registrar toda movimentação financeira do usuário.

As transações representam o fluxo financeiro da aplicação.

São a principal fonte de dados utilizada pelos demais módulos.

---

## Funcionalidades

### Cadastro Manual

Permite registrar:

- Receitas
- Despesas

Os rótulos históricos Entrada/Saída podem aparecer em dados antigos, mas a
nomenclatura oficial do domínio é Receita/Despesa (DEC-024).

Campos funcionais atuais:

- descrição
- valor
- tipo
- categoria
- forma de pagamento
- status
- data da operação (`data_transacao`)
- data efetiva de liquidação (`data_liquidacao`), quando paga
- vencimento
- competência (`mes` + `ano`)
- instante de cadastro (`criado_em`)

A categoria representa o que foi gasto ou recebido. A forma de pagamento
representa como a movimentação foi paga ou recebida. Data da operação,
competência, vencimento, cadastro e liquidação são conceitos independentes;
consulte DEC-028 em `docs/06_DECISIONS.md`.

Formas de pagamento previstas:

- PIX
- Débito
- Crédito
- Dinheiro
- Outro

Padrões atuais do cadastro Mobile:
- Crédito inicia como Pendente e o status fica bloqueado nesse fluxo de criação.
- PIX e Débito iniciam selecionados como Pago, mas podem ser alterados para Pendente.
- Dinheiro e Outro iniciam selecionados como Pendente, mas podem ser alterados para Pago.
- Ao registrar qualquer nova transação como Pago, a interface solicita a data
  efetiva de liquidação.

Esses padrões de interface não substituem a validação do domínio. A invariável
de Crédito deve ser centralizada no Transaction Service para cobrir todas as
portas de criação, conforme o risco RISCO-03 da auditoria.

O histórico existente não sofrerá migração destrutiva.

---

### Consulta

Permite visualizar transações utilizando filtros por:

- ano
- mês
- status
- descrição
- forma de pagamento

A interface Mobile apresenta os lançamentos em registros expansíveis, priorizando a visualização e mantendo as ações individuais ocultas até a interação do usuário.

A Timeline unificada possui os filtros `Todos`, `Pendentes` e `Pagos`. Pagos com
`data_liquidacao` aparecem no mês da liquidação; pendentes pertencem à competência
e são ordenados por `criado_em`. Pagos legados sem data de liquidação permanecem
visíveis pela competência em grupo próprio, sem receber data cronológica fictícia.
O contrato completo está na DEC-028.

O gráfico de despesas por categoria é uma análise por competência (`mes` + `ano`)
e pode apresentar um conjunto diferente dos cartões cronológicos da Timeline.

A visualização principal utiliza registros compactos. Uma visualização em tabela permanece disponível como alternativa para conferência e análise de vários lançamentos.

---

### Edição

É possível alterar:

- descrição
- valor
- categoria
- forma de pagamento
- vencimento
- data da operação (`data_transacao`), inclusive quando estava ausente

A edição mantém o mesmo registro e não cria uma nova transação. Corrigir
somente a forma de pagamento de um registro já pago não muda status, competência
ou data de liquidação. Porém, quando a data da compra de uma transação no Crédito
é alterada, a competência da fatura é recalculada pela DEC-019; a interface
apresenta a nova competência antes de salvar. A data efetiva de liquidação é um
fato separado e não deve ser substituída pela data da compra.

No Mobile, a edição é acessada dentro do menu contextual do próprio registro.

---

### Exclusão

Permite excluir:

- uma transação
- múltiplas transações
- um grupo inteiro de parcelamentos

A exclusão individual exige confirmação do usuário.

---

### Duplicação

Permite criar uma nova transação a partir de um registro existente.

A cópia pode ser direcionada para outro mês e ano.

A nova transação é criada como **Pendente**.

A duplicação não reaproveita o identificador do registro original nem o grupo de parcelamento.

---

### Baixa e liquidação

Permite liquidar uma transação pendente após confirmar a data efetiva em que
o dinheiro entrou ou saiu. O fluxo oficial grava `status = Pago` e
`data_liquidacao`.

A baixa em lote permanece disponível separadamente das ações individuais.
Compras de Crédito são liquidadas pela ação de pagamento da fatura, agrupada
com a baixa individual ou em lote dentro do menu lateral **Ações > Dar baixa**.
Quando existem compras pendentes na competência selecionada, a ação apresenta
quantidade, total e data efetiva, atualiza os lançamentos existentes e não cria
uma segunda despesa.

---

### Fontes Externas

O sistema possui um registrador para receber transações em formato estruturado de fontes externas.

O registrador valida os dados recebidos, normaliza o status, protege contra duplicidades segundo a regra atual e reutiliza o fluxo oficial de transações.

`services/external_transaction_service.py` prepara propostas, verifica duplicidade e confirma a persistência pelo Transaction Service. `services/chatgpt_bridge.py` é uma porta interna para payloads produzidos pelo ChatGPT: prepara a proposta sem gravar e exige uma etapa explícita de confirmação. Não realiza chamadas de rede nem substitui as validações do registrador.

Ele não interpreta comprovantes e não define sozinho regras de competência financeira.

---

### Compras no Crédito

Compras feitas no Crédito possuem comportamento financeiro diferente de
pagamentos imediatos. A compra é registrada com sua data real em
`data_transacao`, mas pertence à competência da fatura em `mes` + `ano`.

A regra de fechamento vigente determina:
- compra do dia 1 ao 4: fatura do próprio mês;
- compra do dia 5 em diante: fatura do mês seguinte.

Exemplo:

```text
Compra: 15/10/2026
Fatura: NOVEMBRO/2026
Forma: Crédito
Status inicial: Pendente
data_transacao: 15/10/2026
mes + ano: NOVEMBRO/2026

Pagamento efetivo da fatura: 10/11/2026
Status: Pago
data_liquidacao: 10/11/2026
```

A compra pertence à competência de novembro, mas a saída de caixa somente
acontece quando a fatura é paga. A baixa da fatura atualiza os lançamentos
existentes; não cria uma despesa consolidada adicional.

A invariável é aplicada pelo Transaction Service, não apenas pela interface:
novas compras no Crédito permanecem pendentes e não recebem data de liquidação
no cadastro. A baixa genérica também rejeita compras no Crédito; somente a ação
de pagamento da fatura pode liquidá-las.

Quando a data real da compra é corrigida, a competência é recalculada pela
DEC-019. A interface mostra a competência resultante antes de salvar. Corrigir
somente a forma de pagamento de um registro já pago não reabre a obrigação e
não altera sua competência nem sua data de liquidação, conforme a DEC-028.

Duplicações e clonagens criam uma nova obrigação na competência de destino;
por isso, a data da compra original não é copiada para uma nova obrigação no
Crédito. A data real será informada quando a nova compra acontecer.

---

## Dependências

- Banco de Dados
- Dashboard
- Timeline (implementada)
- Parcelamentos
- Importação

---

## Limitações Atuais

As transações representam apenas fluxo financeiro e não representam patrimônio.

Pagamentos legados com status Pago e sem `data_liquidacao` não permitem
reconstruir o dia efetivo do pagamento apenas com `data_transacao`,
`criado_em` ou competência. Eles permanecem visíveis em grupo próprio da
Timeline e exigem recuperação por evidência confiável. Não há preenchimento
automático de datas históricas.

O modelo atual também não suporta pagamentos parciais: cada transação possui
um único valor, status e data de liquidação. A evolução exigirá entidade de
liquidações parciais antes de oferecer esse comportamento.

---

# 4. Módulo: Parcelamentos

## Status

🟢 Estável

## Objetivo

Permitir registrar compras parceladas mantendo controle individual de cada parcela.

---

## Funcionamento

Ao criar um parcelamento:

o sistema cria múltiplas transações independentes.

Todas compartilham o mesmo:

```

grupo_parcelamento

```

Cada parcela possui:

- vencimento próprio
- mês próprio
- ano próprio
- status próprio

---

## Benefícios

Essa abordagem permite:

- baixa individual
- exclusão completa
- filtros mensais
- relatórios corretos

---

## Dependências

- Transações

---

## Evolução Planejada

No futuro o parcelamento poderá compartilhar parte da infraestrutura com o módulo de recorrências.

---

# 5. Indicadores Financeiros na Interface Mobile

## Status

🟢 Implementados

## Objetivo

Apresentar o resumo operacional da competência selecionada e a posição
financeira consolidada, com base no histórico de transações e no saldo inicial
configurado.

## Informações exibidas

**Resumo do mês:** Pago, Pendente e Saldo calculado da competência selecionada.

**Posição financeira:** Saldo disponível, Resultado acumulado e Saldo projetado.

A posição financeira depende da configuração única em
`configuracao_disponibilidade`. Sem saldo inicial, os indicadores consolidados
são apresentados como indisponíveis; o sistema não assume saldo zero.
O saldo de abertura de competências posteriores é derivado do fechamento real
anterior, sem persistir saldos mensais artificiais.

## Implementação

- Interface: `components/mobile.py`.
- Cálculos: `services/financial_service.py`.
- Configuração e persistência: `services/disponibilidade_service.py`.
- Contrato detalhado: `docs/10_FINANCIAL_INDICATORS.md`.

`components/dashboard.py` permanece no repositório como componente legado e
não é chamado pelo entrypoint atual `app.py`.

# 6. Módulo: Importação de Extratos

## Status

⚠️ Parser legado endurecido; interface de importação indisponível na aplicação Mobile atual.

---

## Objetivo

Reduzir o trabalho manual de cadastro de movimentações.

---

## Funcionamento

O parser legado recebe um DataFrame/CSV e converte linhas bancárias válidas
em propostas de transação. A interface antiga está em components/sidebar.py,
mas não é chamada pelo entrypoint atual (app.py inicializa somente
render_mobile).

O parser foi endurecido para localizar colunas pelo nome e aceitar colunas em
ordem diferente. O fluxo ainda não apresenta prévia nem relatório das linhas
descartadas e não possui deduplicação persistente; portanto, não deve ser
reativado na interface antes dessas proteções.

---

## Benefícios

- velocidade

- redução de erros

- economia de tempo

---

## Limitações

O parser aceita apenas layouts com colunas de data, descrição/histórico,
entrada/crédito e saída/débito reconhecíveis. Linhas inválidas ou ambíguas são
ignoradas sem relatório visível. O fluxo é voltado a extratos de movimentação
bancária; não existe importador de faturas ou compras de cartão de crédito.
A interface de importação não está montada na aplicação Mobile atual.

---

## Evolução Planejada

Criar um sistema inteligente capaz de reconhecer diferentes layouts bancários.

---

# 7. Módulo: Backup

## Status

🟢 Backup de transações versionado e verificável; restauração validada e atômica, restrita a base vazia. Escopo limitado a transações.

---

## Objetivo

Garantir que os dados possam ser recuperados.

---

## Funcionalidades

Exportação

↓

CSV UTF-8 versão 1, com identificador, contagem declarada e checksum SHA-256

↓

Download

---

Restauração

↓

Leitura sem inferência automática de tipos + validação integral do arquivo

↓

Verificação de versão, quantidade, identificador e checksum

↓

Upload para RPC PostgreSQL atômica, somente com tabela vazia

---

## Escopo e limites

O CSV contém somente registros da tabela transacoes. Não inclui dívidas
informais, regras de recorrência nem configuração do saldo inicial.

A restauração exige a tabela transacoes vazia; não mescla nem sobrescreve
registros. O formato versão 1 valida versão, identificador do arquivo, quantidade
de linhas e SHA-256 antes de chamar a RPC. Arquivos legados sem metadados de
versão continuam aceitos quando respeitam o esquema conhecido.

IDs e datas de criação são recriados pelo destino. Ocorrências recorrentes são
restauradas como transações históricas independentes, sem vínculo com a regra
original. Formas de pagamento históricas textuais desconhecidas são preservadas
sem conversão. Consulte DEC-030.

O checksum detecta alterações acidentais e arquivos incompletos, mas não é uma
assinatura digital e não comprova a origem/autenticidade do arquivo.

## Objetivo Estratégico

Evitar perda de dados sem criar duplicidades ou vínculos inválidos.

---

# 8. Módulo: Dívidas Informais

## Status

🟢 Estável

## Objetivo

Registrar valores emprestados entre pessoas.

## Funcionalidades

Cadastro

Consulta

Edição

Exclusão

## Regras

Essas movimentações não fazem parte do fluxo financeiro principal.

São armazenadas em domínio separado e não alteram receitas, despesas, saldo
disponível ou projeção.

Pessoa e descrição são obrigatórias; o valor deve ser finito e maior que zero.
O tipo aceita Eu devo ou Me devem, o status é normalizado para Pago/Pendente
e a observação é opcional. `services/debt_service.py` bloqueia a alteração de
campos de sistema e valida os dados antes de persistir. Consulte DEC-033.

---

# 9. Interface Mobile

## Status

🟢 Única interface ativa e suportada

## Situação atual

O entrypoint `app.py` inicializa exclusivamente `render_mobile()`. A aplicação
em uso e evolução funcional é a Mobile.

## Objetivo

Oferecer uma experiência rápida para utilização diária.

## Características

- poucos cliques
- filtros rápidos
- cadastro simplificado
- leitura otimizada
- ações contextuais por registro
- ferramentas globais centralizadas
- visualização em cards como padrão
- visualização em tabela como alternativa de análise

## Estrutura de ações

### Ações individuais

Associadas diretamente ao registro:

- Editar
- Excluir
- Duplicar

Essas ações ficam ocultas até a expansão do registro.

### Ações em lote

Mantidas em seção própria:

- Dar baixa
- Excluir registros

### Ferramentas globais

Mantidas em seção própria:

- Backup
- Restaurar backup

## Objetivo de UX

O usuário deve conseguir registrar uma movimentação em poucos segundos e visualizar os lançamentos sem excesso de controles permanentes na tela.

---

# 10. Interface Desktop

## Status

🔴 Descontinuada e não integrada à aplicação atual

## Situação atual

Não existe uma interface Desktop ativa ou suportada. O entrypoint `app.py`
carrega exclusivamente a interface Mobile. Componentes e formulários antigos
do Desktop ainda podem permanecer no repositório como código legado, mas não
fazem parte do fluxo atual da aplicação e não devem receber novas funcionalidades.

Qualquer remoção desse código legado deve ser feita separadamente, após
verificação de dependências, sem alterar os fluxos Mobile em funcionamento.

---

# 11. Módulos implementados e funcionalidades planejadas

Esta seção registra módulos já implementados que continuam em evolução e
funcionalidades futuras. O status individual de cada item define o que está
ativo hoje e o que permanece somente no roadmap.

---

## Timeline

Status

🟢 Implementada

Objetivo

Apresentar pagos e pendentes em uma única sequência cronológica, com filtros
de status e período. A posição dos pagamentos usa a data efetiva de liquidação;
a posição dos pendentes usa a data de cadastro dentro da competência. Pagos
legados sem data de liquidação permanecem visíveis em grupo separado pela
competência, sem data inventada.

O gráfico de despesas permanece uma análise por competência, não um extrato
de caixa. Consulte DEC-028 e SPRINT_04_TIMELINE.md.

---

## Recorrências

Status

🟢 MVP implementado

Objetivo

Cadastrar e administrar regras mensais de recorrência, com estados Ativa,
Pausada e Cancelada, e materializar ocorrências de forma idempotente na
competência correspondente. As ocorrências concretas continuam sendo
transações independentes na tabela `transacoes`.

A exclusão definitiva remove a regra, mas preserva os lançamentos já gerados
como transações independentes. A operação desvincula `recorrencia_id` e
`competencia_ocorrencia` de forma atômica antes de remover a regra; nenhum valor,
data, status ou outro dado financeiro do lançamento é apagado. A interface
exige confirmação explícita e informa essa consequência antes da exclusão.

Limites atuais: periodicidade mensal; não representa parcelamento; alterações
na regra não devem reescrever automaticamente ocorrências já materializadas.
Consulte as DEC-025 e DEC-035 e a migration de exclusão atômica.

### Analytics de Recorrências — Sprint 09 concluída

Os itens 09.1 a 09.6 da Sprint 09 foram concluídos e validados em
`services/recurrence_analytics_service.py` e `components/mobile_recurrences.py`.
O serviço calcula o comprometimento mensal pelo mês programado e a projeção
anual pela competência financeira, reutilizando a regra de Crédito da DEC-019.
A interface apresenta receitas, despesas, saldo conhecido, contagem de
ocorrências sem valor e sinalização de parcialidade.

Somente regras atualmente Ativas e vigentes participam dos valores. Valores
não informados permanecem desconhecidos e não são convertidos para zero. A
análise usa as regras de recorrência e não soma novamente transações
materializadas. O serviço recebe a data de referência explicitamente e não
acessa Streamlit ou banco de dados.

A interface Mobile prioriza um resumo do compromisso mensal e um único gráfico
horizontal de despesas por categoria, seguindo o padrão visual de Transações.
A listagem administrativa permanece logo abaixo. Os cálculos de projeção anual,
distribuição por pagamento e série mensal continuam disponíveis no serviço,
mas não ocupam a tela principal. Os filtros de tipo, categoria e forma de pagamento
ficam em uma seção recolhível e atualizam os agregados e a listagem. Status e busca
continuam restritos à administração. Consulte `docs/SPRINT_09_ANALYTICS_RECORRENCIAS.md`.

---

## Patrimônio

Status

🟡 Planejada

Objetivo

Separar patrimônio do fluxo financeiro.

Esse módulo permitirá controlar:

- contas

- corretoras

- investimentos

- patrimônio líquido

---

## Login

Status

🟡 Planejada

---

## Multiusuário

Status

🟡 Planejada

---

## Flutter

Status

🟡 Planejada

A migração para Flutter será realizada futuramente como evolução da interface e da experiência mobile. O Streamlit permanece como plataforma atual de validação e uso do produto.

---

# 12. Funcionalidades Descontinuadas

Atualmente nenhuma funcionalidade de negócio foi oficialmente removida.

A interface Desktop está descontinuada e não é carregada pelo entrypoint atual. O código legado remanescente não representa uma segunda interface suportada.

Caso uma funcionalidade seja oficialmente removida, este documento deverá registrar:

- motivo

- versão

- alternativa adotada

---

# 13. Princípios Funcionais

Todas as funcionalidades do Financeiro Pro devem respeitar os seguintes princípios.

✅ Resolver problemas reais.

✅ Interface simples.

✅ Poucos cliques.

✅ Reutilizar regras existentes.

✅ Não duplicar funcionalidades.

✅ Manter consistência dos dados.

---

# 14. Fluxo Funcional do Sistema

```

Usuário / Fonte Externa

↓

Interpretação ou Cadastro

↓

Validação

↓

Transaction Service

↓

Persistência

↓

Atualização

↓

Visualização

↓

Análise

```

Todo novo módulo deverá integrar-se a esse fluxo sem criar comportamentos paralelos.

---

# 15. Considerações Finais

As funcionalidades do Financeiro Pro evoluem continuamente.

Entretanto, a filosofia do produto permanece constante:

Adicionar funcionalidades apenas quando elas aumentarem o valor entregue ao usuário.

O objetivo do sistema não é possuir o maior número de recursos.

O objetivo é oferecer uma experiência simples, confiável e eficiente para controle financeiro pessoal.

Toda nova funcionalidade deverá preservar esse compromisso.
