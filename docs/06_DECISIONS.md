# Financeiro Pro

# Decisions Log

**Versão do Documento:** 1.0

**Compatível com:** Financeiro Pro v0.9.x

**Status:** Documento Vivo

**Última atualização:** 07 de dezembro de 2026

---

# 1. Objetivo

Este documento registra as principais decisões tomadas durante o desenvolvimento do Financeiro Pro.

Seu propósito é preservar o contexto por trás de cada escolha importante.

Ao invés de apenas registrar **o que foi feito**, este documento explica **por que foi feito**.

Essa prática reduz retrabalho, evita decisões contraditórias e facilita a evolução do projeto.

---

# 2. Como utilizar este documento

Toda decisão relevante deve responder às seguintes perguntas:

- Qual problema existia?
- Quais alternativas foram avaliadas?
- Qual decisão foi tomada?
- Qual foi a justificativa?
- Quais impactos essa decisão possui?

## 2.1. Hierarquia e vigência das regras

Este documento é a fonte de verdade para regras de negócio e decisões de
arquitetura. Quando decisões se contradisserem, prevalece a decisão vigente
mais recente que declare explicitamente substituir a anterior.

A documentação deve distinguir:
- **Decisions Log:** contrato vigente de negócio e arquitetura.
- **Sprints:** registro do escopo, implementação e validação de uma etapa; não
  revogam uma decisão vigente sem registrar nova decisão.
- **Roadmap:** planejamento e prioridade; não define semântica financeira.
- **Changelog:** histórico do que mudou; não é fonte normativa.
- **Código e testes:** implementação executável do contrato. Se divergirem da
  decisão vigente, são defeito ou dívida técnica a resolver, não uma nova regra.

Antes de implementar uma mudança, verificar as decisões relacionadas e seus
estados (vigente, substituída ou histórica). Em caso de conflito ainda não
resolvido, interromper a implementação e formalizar a decisão antes de alterar
o comportamento.

---

# 3. Decisões de Produto

---

## DEC-001
### O Financeiro Pro será um aplicativo de finanças pessoais.

O projeto permanecerá focado exclusivamente em finanças pessoais. Manter o escopo reduzido aumenta a qualidade do produto e evita funcionalidades desnecessárias.

---

## DEC-002
### Simplicidade acima da quantidade de funcionalidades.

Toda nova funcionalidade deverá justificar claramente seu valor. O objetivo é resolver problemas rapidamente, sem transformar o produto em um sistema excessivamente complexo.

---

## DEC-003
### Interface Mobile será a principal interface do projeto.

A evolução do sistema será baseada exclusivamente na experiência Mobile. O entrypoint app.py inicializa render_mobile(); a antiga interface Desktop não é integrada nem suportada. Componentes Desktop remanescentes são código legado e não devem receber novas funcionalidades.

---

## DEC-004
### Ações individuais devem ficar associadas ao registro.

Editar, excluir e duplicar ficam associadas ao registro expandido, reduzindo poluição visual e mantendo a listagem focada na leitura.

---

# 4. Decisões de Arquitetura

---

## DEC-005
### A tabela `transacoes` será a única fonte de dados financeiros.

O fluxo financeiro será centralizado em `transacoes` para evitar duplicação e inconsistência.

---

## DEC-006
### Fluxo financeiro e patrimônio serão separados.

Investimentos e transferências não deverão distorcer relatórios financeiros tratados como despesas. Um domínio específico de patrimônio será criado futuramente.

---

## DEC-007
### Parcelamentos serão compostos por transações independentes.

Cada parcela será uma transação própria, permitindo baixa, edição, filtros e exclusão individual.

---

## DEC-008
### Fontes externas devem reutilizar o fluxo oficial de transações.

O registrador externo delega a persistência ao `transaction_service`, sem acesso direto ao banco, para manter uma única regra oficial de persistência.

---

# 5. Decisões Técnicas

---

## DEC-009
### Utilização do Supabase como banco de dados.

O Supabase foi adotado como persistência centralizada do projeto.

---

## DEC-010
### Organização modular do projeto.

As responsabilidades são separadas principalmente em `components`, `services` e `utils`, favorecendo manutenção e evolução.

---

## DEC-011
### Documentação como parte do desenvolvimento.

Decisões relevantes devem ser documentadas para preservar contexto, reduzir retrabalho e facilitar futuras evoluções.

---

## DEC-012
### A IA será interpretadora, não autoridade financeira.

A IA pode interpretar fontes externas e montar dados estruturados, mas o Financeiro Pro valida regras, detecta inconsistências, verifica duplicidade e executa o lançamento oficial.

Fluxo:

```text
IA interpreta
    ↓
Financeiro Pro valida
    ↓
Usuário confirma
    ↓
Financeiro Pro registra
```

---

## DEC-013
### Categoria e forma de pagamento representam conceitos diferentes.

A categoria responde **o que foi gasto ou recebido**. `forma_pagamento` responde **como a movimentação foi paga ou recebida**.

Formas previstas:

- PIX
- Débito
- Crédito
- Dinheiro
- Outro

A implementação inicial segue o Plano A, sem migração destrutiva. A migração histórica seguirá o Plano C quando houver informação suficiente para preservar a categoria corretamente.

---

## DEC-014
### Compras no crédito começam como pendentes e tornam-se pagas quando a fatura é paga.

Toda compra com `Crédito` inicia como `Pendente` e somente passa a `Pago` após o pagamento da fatura pelo fluxo oficial.

Enquanto estiver pendente, a compra não reduz o saldo real, mas compõe a projeção de saída do ciclo da fatura.

Exemplo:

```text
Compra realizada: 09/09/2026
Fatura: outubro/2026
Vencimento: dia 5

→ data_transacao: 09/09/2026
→ competência: OUTUBRO/2026
→ forma_pagamento: Crédito
→ status inicial: Pendente
→ após pagamento da fatura: Pago
```

---

## DEC-015
### A ponte ChatGPT → Financeiro Pro será uma porta fina sobre o registrador oficial.

`services/chatgpt_bridge.py` recebe payloads estruturados, prepara a proposta e somente persiste após confirmação explícita. Não acessa Supabase diretamente, não duplica regras financeiras e não permite confirmação implícita.

---

## DEC-016
### Data da movimentação, competência e vencimento são conceitos independentes.

```text
quando aconteceu?       → data_transacao
qual ciclo/competência? → mes + ano
quando vence?           → vencimento
quando foi criado?      → criado_em
```

`data_transacao` não deve ser substituída por `criado_em`. `mes` + `ano` não precisam coincidir com o mês civil de `data_transacao`.

Exemplo:

```text
31/08/2026 → data_transacao
SETEMBRO/2026 → mes + ano
```

---

## DEC-017
### O ciclo financeiro acompanha a competência mensal do orçamento.

O Financeiro Pro utiliza um ciclo por mês-calendário. O ciclo começa no primeiro dia do mês e termina no último dia do mesmo mês.

```text
NOVEMBRO/2026: 01/11/2026 → 30/11/2026
DEZEMBRO/2026: 01/12/2026 → 31/12/2026
JANEIRO/2027:  01/01/2027 → 31/01/2027
```

A competência é definida por `mes` + `ano`, não pela data em que o salário caiu na conta. Assim, um salário recebido no fim de outubro pode ser atribuído à competência NOVEMBRO para financiar as contas de novembro.

As datas reais não serão alteradas para simular essa competência:

- `data_transacao` continua registrando quando a operação aconteceu;
- `data_liquidacao` continua registrando quando o dinheiro entrou ou saiu efetivamente;
- `mes` + `ano` identificam o mês financeiro ao qual a movimentação foi atribuída.

Todas as parcelas do salário recebidas no mesmo mês de planejamento pertencem à mesma competência. Receitas extras, como dividendos semestrais, também são lançadas na competência escolhida e não criam ciclos adicionais.

O recebimento principal deixa de determinar a abertura ou o encerramento do ciclo. Não existe ciclo intramensal nem criação de um novo ciclo por recebimento adicional.

A regra mantém um ciclo simples por competência mensal, independentemente de o mês possuir 28, 29, 30 ou 31 dias.

---

## DEC-018
### Saldo de abertura, saldo real, saldo projetado e saldo transportado são conceitos distintos de transações.

### Problema

O cálculo atual não possui saldo de abertura, encerramento ou transporte formal e trata Entradas Pendentes como entradas já realizadas, enquanto Saídas Pendentes não reduzem o saldo atual. Isso mistura dinheiro efetivamente movimentado com valores previstos.

### Decisão

O modelo oficial passa a ser:

```text
Saldo real =
    saldo de abertura
    + Entradas Pagas
    - Saídas Pagas
```

```text
Saldo projetado =
    saldo real
    - Saídas Pendentes
    + Entradas Pendentes
```

O saldo de encerramento real é o saldo real do ciclo.

O saldo transportado do ciclo N é o saldo de encerramento real do ciclo N e será utilizado como saldo de abertura do ciclo N+1.

```text
Ciclo N
saldo de encerramento
        ↓
Ciclo N+1
saldo de abertura
```

O transporte é uma relação entre competências mensais e **não uma nova movimentação financeira**.

### Transporte automático mensal

A abertura de cada competência posterior à primeira é derivada do fechamento
real da competência imediatamente anterior. O primeiro período controlado
usa o saldo confirmado na data_base; se ela estiver no meio do mês, o
período controlado começa nessa data.

O fechamento considera somente receitas e despesas efetivamente liquidadas,
classificadas pela data real de data_liquidacao. Pendências não alteram o
fechamento real e entram somente no saldo projetado. mes + ano continuam
representando a competência orçamentária, podendo ser diferentes da data de
liquidação.

A abertura e o fechamento dos meses são calculados dinamicamente a partir do
histórico completo. Não são persistidos em tabela própria nem representados
por lançamentos de fechamento. Alterações retroativas recalculam os meses
posteriores automaticamente. Nenhuma migração de dados é necessária para
ativar o cálculo.

### Saldo inicial

No primeiro ciclo controlado pelo Financeiro Pro, o saldo de abertura será informado e confirmado pelo usuário. Ele não será falsificado como uma entrada em `transacoes`.

A representação persistente deverá ser própria para posição de abertura, separada dos fatos financeiros. A forma física dessa representação será definida durante a implementação.

### Fechamento

`Fechamento` não será tratado como tipo financeiro nem como mecanismo de transporte. O encerramento será resultado calculado do ciclo.

Registros históricos eventualmente chamados `Fechamento` não serão apagados ou convertidos automaticamente. Eles deverão ser auditados antes de qualquer migração.

### Alterações retroativas

Como o saldo transportado é derivado do encerramento anterior, uma alteração retroativa que afete um ciclo deverá permitir recalcular os ciclos posteriores. O sistema não deverá depender de saldos de abertura digitados de forma independente para cada ciclo.

### Saldo projetado

A primeira implementação da projeção ficará restrita ao ciclo/horizonte explicitamente consultado. Uma projeção multi-ciclo será tratada como evolução futura.

### Justificativa

Separar fatos financeiros de posições de abertura e resultados de ciclo evita transações artificiais, duplicidade de saldo e distorções de relatórios. Também prepara o domínio para futura evolução da interface para Flutter.

### Impacto

A implementação mantém o saldo inicial na configuração consolidada e deriva a abertura e o fechamento de cada competência mensal a partir do histórico completo. Não exige tabela de ciclos nem persistência de saldos derivados. O recálculo de competências posteriores ocorre automaticamente quando o histórico é alterado.

---

## DEC-019
### O fechamento do Crédito ocorre antes do dia 05, e o dia 05 já pertence à próxima fatura.

### Decisão

A competência da primeira parcela de uma compra no Crédito será determinada pela data real da compra:

```text
Dia 01 a 04
→ primeira parcela na competência do próprio mês

Dia 05 em diante
→ primeira parcela na competência do mês seguinte
```

Exemplos:

```text
04/09/2026 → primeira parcela em SETEMBRO
05/09/2026 → primeira parcela em OUTUBRO
09/09/2026 → primeira parcela em OUTUBRO
```

Em compras parceladas, as parcelas seguintes avançam uma competência por vez.

Exemplo:

```text
Compra em 09/09/2026 em 3x

1ª → OUTUBRO
2ª → NOVEMBRO
3ª → DEZEMBRO
```

### Justificativa

A regra representa o comportamento real da fatura utilizada pelo usuário e permite determinar a competência sem alterar a data real da compra.

---

## DEC-020
### A fatura será inicialmente um agrupamento lógico de lançamentos de Crédito.

Na primeira implementação, não será criada uma tabela física específica de `faturas`.

Uma fatura será representada logicamente pelos lançamentos que atendem:

```text
tipo = Saída
forma_pagamento = Crédito
mes + ano = competência da fatura
```

Para a ação de pagamento, somente registros `Pendente` serão liquidados.

A criação futura de uma entidade física de fatura dependerá de uma necessidade real que não possa ser resolvida pelo modelo atual.

---

## DEC-021
### `Pagar Fatura` será uma ação em lote que liquida os lançamentos de Crédito pendentes da competência selecionada.

A ação deverá localizar:

```text
tipo = Saída
forma_pagamento = Crédito
status = Pendente
mes + ano = competência da fatura
```

Antes da execução, o usuário deverá confirmar a quantidade de lançamentos e o valor total.

Após a confirmação:

```text
Pendente → Pago
```

Nenhum lançamento será apagado, consolidado ou transformado em outro tipo de transação.

As ações individuais dos cards continuam disponíveis para editar, excluir, duplicar e dar baixa quando necessário.

### Impacto no saldo

Antes do pagamento:

```text
Saldo real → não é reduzido
Saldo projetado → considera a saída pendente
```

Após o pagamento:

```text
Saída passa a ser Paga
        ↓
compor o saldo real
```

### Justificativa

A baixa em lote reproduz a operação real de pagamento da fatura e elimina a necessidade de selecionar manualmente cada parcela ou compra de Crédito.

---

## DEC-022
### Transferências entre contas do casal usadas apenas como rota de pagamento não serão registradas como movimentações financeiras.

Quando uma transferência entre contas próprias ocorrer apenas para viabilizar o pagamento de uma compra, o Financeiro Pro deverá registrar somente a compra real.

Exemplo:

```text
Sua conta
   ↓ transferência
Conta da esposa
   ↓ PIX
Compra X
```

O registro financeiro será somente:

```text
Descrição: Compra X
Valor: R$ X
Tipo: Saída
Forma de pagamento: PIX
```

A transferência intermediária não será tratada como Entrada, Saída ou nova despesa.

### Justificativa

A transferência altera apenas a rota utilizada para executar uma despesa que já ocorreu. Registrá-la criaria duplicidade e distorceria o saldo e os relatórios.

### Limite

Não será criado nesta Sprint um domínio completo de contas bancárias, contas do casal ou transferências internas apenas para representar esse comportamento.

---

## DEC-023
### Movimentações entre a conta familiar e a corretora não são receita nem despesa.

Valores enviados da conta familiar para a corretora representam movimentação patrimonial/investimento, e não uma despesa.

Valores retornados da corretora para a conta familiar representam retorno de patrimônio, e não uma nova receita, quando forem apenas a devolução de dinheiro já pertencente à família.

Exemplo:

```text
Conta familiar → Corretora
R$ 3.000

→ não é despesa
```

```text
Corretora → Conta familiar
R$ 3.000

→ não é receita
```

O mesmo valor não poderá ser contabilizado simultaneamente como saída e entrada do fluxo financeiro apenas por ter mudado de localização patrimonial.

### Justificativa

Receitas e despesas devem representar geração ou consumo de recursos no fluxo financeiro. Transferências para a corretora alteram a posição patrimonial, mas não representam consumo de recursos da família.

### Limite

O controle detalhado de patrimônio, posições, investimentos e contas/corretoras permanece como evolução futura. Esta decisão apenas impede que essas movimentações distorçam o fluxo financeiro atual.

---

## DEC-024
### A nomenclatura financeira oficial passa a usar `Receita` e `Despesa`.

Os conceitos anteriormente apresentados na interface e em parte do código como `Entrada` e `Saída` passam a ser denominados oficialmente:

```text
Entrada → Receita
Saída   → Despesa
```

A semântica permanece:

```text
Receita = dinheiro que entra no patrimônio familiar vindo de fora
Despesa = dinheiro efetivamente gasto
```

### Categoria e forma de pagamento

A categoria representa a **finalidade econômica** da movimentação. A forma de pagamento representa **como a movimentação foi paga ou recebida**.

Categorias oficiais:

- Moradia
- Utilidades
- Mercado
- Alimentação
- Transporte
- Saúde
- Educação
- Família
- Lazer & Presentes
- Cuidados pessoais
- Dívidas
- Outros
- Sem categoria

Formas de pagamento:

- PIX
- Débito
- Crédito
- Dinheiro
- Outro

`Cartão Crédito Luiz` não deverá permanecer como categoria. Informação de cartão pertence ao conceito de forma de pagamento.

### Contrato de lançamentos externos

O contrato externo definitivo deverá separar os seguintes campos:

```text
descricao
valor
tipo
status
categoria
forma_pagamento
data_transacao
mes
ano
vencimento
```

Para o contrato oficial:

- `tipo` utiliza `Receita` ou `Despesa`;
- `status` utiliza `Pago` ou `Pendente`;
- `mes` + `ano` representam a competência/ciclo financeiro;
- `data_transacao` representa a data real da operação;
- `vencimento` é opcional quando não existe obrigação futura;
- `categoria` não deve carregar a informação de forma de pagamento;
- dados ausentes ou ambíguos não devem ser inventados pela fonte externa.

Quando a transação for uma compra no `Crédito`, o lançamento deverá respeitar as regras da DEC-014 e DEC-019.

### Justificativa

A nova nomenclatura melhora a linguagem da futura interface e torna o domínio mais claro. A separação entre categoria e forma de pagamento evita categorias híbridas e prepara relatórios, filtros, gráficos e automações confiáveis.

### Impacto

A alteração de nomenclatura não autoriza migração histórica automática. Registros existentes com `Entrada`, `Saída`, `Cartão Crédito Luiz`, `Contas` ou outras classificações antigas deverão ser auditados antes de qualquer migração.

A mudança de código e banco será realizada de forma incremental, preservando compatibilidade durante a transição.

---

## DEC-025
### A fundação de Recorrências é um domínio separado de Parcelamentos.

**Status:** modelo e MVP implementados; esta decisão registra a fundação original
e não representa mais a ausência de interface/materialização.

Recorrência representa uma regra mensal. Parcelamento continua representando
uma compra dividida em parcelas independentes.

Nesta etapa foi criada a tabela `recorrencias`, com periodicidade inicial
`Mensal`, data de início obrigatória, data final opcional e inclusiva, valor
fixo ou nulo quando desconhecido e lifecycle próprio:

```text
Ativa → Pausada → Ativa
Ativa/Pausada → Cancelada
```

Uma recorrência não utiliza `grupo_parcelamento`, `parcela_atual` ou
`total_parcelas`.

As transações futuras continuarão em `transacoes`. A identidade preparada para
cada ocorrência é `(recorrencia_id, competencia_ocorrencia)`, protegida por
restrição única no banco. Os dois campos permanecem nulos para transações
manuais.

`dia_programado` foi mantido separado de `vencimento`, pois `vencimento`
continua significando o dia da obrigação financeira.

**Nota histórica:** esta frase registra somente o escopo da fundação original.
Em evolução posterior, a UI Mobile e a materialização idempotente foram
implementadas em `components/mobile_recurrences.py` e
`services/recurrence_service.py`. Não há scheduler externo ou integração
automática com ChatGPT nesta etapa. O estado funcional atual está descrito em
`docs/04_FEATURES.md`.

---

## DEC-026
### A lista principal terá Timeline de liquidações e visualização separada de pendências.

**Status:** decisão de UX histórica, substituída pela DEC-027 e consolidada pela DEC-028.

A fonte de dados continua sendo a tabela `transacoes`. Não será criada uma
segunda tabela de extrato nesta etapa.

A visualização Timeline apresenta exclusivamente transações com status
`Pago`, ordenadas pela `data_liquidacao` efetiva. A competência selecionada
filtra o mês civil da liquidação, mesmo quando a competência orçamentária
(`mes` + `ano`) do lançamento for diferente.

A visualização Pendentes apresenta exclusivamente transações com status
`Pendente`, organizadas pelo vencimento derivado da competência e do dia
informado no campo `vencimento`. Registros sem vencimento permanecem visíveis,
sem receber datas inventadas.

Pagamentos históricos sem `data_liquidacao` não são posicionados artificialmente
na Timeline; a interface sinaliza sua quantidade para revisão.

As duas visualizações reutilizam os filtros e ações existentes. Os indicadores
financeiros e o transporte automático entre competências permanecem
independentes da apresentação.

### Justificativa

Separar fatos liquidados de compromissos pendentes oferece leitura semelhante
a um extrato sem duplicar registros nem alterar as regras do domínio financeiro.

### Impacto

A implementação utiliza o histórico paginado existente para a Timeline e a
consulta da competência para pendências. Não exige migração de banco nem
criação de uma entidade de movimentação nesta etapa.

---

## DEC-027
### A Timeline unificada posiciona pagamentos pela liquidação e pendências pelo cadastro.

**Status:** estrutura unificada mantida; regras de período e compatibilidade
legada consolidadas e corrigidas pela DEC-028.

Esta decisão evolui e substitui a separação entre Timeline e Pendentes descrita
na DEC-026. A lista principal passa a ser uma única sequência cronológica com
três filtros: `Todos`, `Pendentes` e `Pagos`.

- Pagos são posicionados por `data_liquidacao`.
- Pendentes são posicionados por `criado_em`, que representa quando o sistema
  criou o registro.
- `data_transacao` continua representando quando a operação ocorreu e não
  substitui `criado_em`.
- O campo `vencimento` permanece como informação complementar para pendentes;
  não determina a posição na Timeline.
- Para pagamentos, ano e mês filtram a data de liquidação. A interpretação
  histórica que usava data_transacao como fallback visual foi substituída pela
  DEC-028, pois a data da compra não comprova o dia do pagamento.
- Para pendências, ano e mês filtram a competência (`mes` + `ano`), enquanto
  `criado_em` determina a posição cronológica dentro do mês selecionado.
  Isso impede que parcelas de competências futuras ou passadas apareçam juntas
  apenas porque foram cadastradas em lote.
- `Mês = TODOS` mostra todo o ano selecionado.
- Registros sem a data de referência exigida permanecem visíveis em grupo
  separado ao final, limitados pela competência para revisão. Nenhuma data é
  inventada.
- O gráfico de despesas por categoria acompanha os filtros de status e os
  filtros próprios de análise, mas usa a base da competência selecionada. Ele
  não deve depender do recorte cronológico aplicado aos cartões da Timeline.

### Justificativa

A regra distingue o momento em que o sistema recebeu o cadastro, a data em que
a operação aconteceu e o momento em que houve liquidação. Isso mantém a
rastreabilidade sem transformar competência ou vencimento em data de evento.

### Impacto

A implementação utiliza `criado_em` e `data_liquidacao` já existentes na
tabela `transacoes`. Não exige migração de banco. Os indicadores financeiros,
o transporte automático de saldo, as ações dos cartões e a regra de liquidação
permanecem independentes da camada de apresentação.

---

## DEC-028
### A Timeline distingue data da compra, competência da fatura, cadastro e liquidação efetiva.

**Status:** decisão vigente. Esta decisão consolida o contrato financeiro da Timeline e substitui interpretações anteriores conflitantes da DEC-026 e DEC-027.

#### 1. Semântica oficial dos campos

| Campo | Significado | Uso na Timeline |
|---|---|---|
| `data_transacao` | Data real em que a operação/compra aconteceu | Informação complementar. Nunca comprova a data do pagamento. |
| `mes` + `ano` | Competência financeira. Para Crédito, representa a competência da fatura | Define a competência de despesas e pendências; também preserva visibilidade de pagamentos legados sem data de liquidação. |
| `vencimento` | Dia de vencimento da obrigação dentro da competência | Informação complementar; não define a data de compra ou pagamento. |
| `criado_em` | Instante em que o registro foi criado no sistema | Ordena visualmente pendências, convertido para a data civil de São Paulo. |
| `data_liquidacao` | Data efetiva em que o dinheiro entrou ou saiu | Define o mês e a posição cronológica de lançamentos pagos. |

Esses campos não são intercambiáveis. Nenhum deles deve ser preenchido com o valor de outro apenas para produzir uma data na interface.

#### 2. Regra de Crédito e fatura

- A compra mantém sua data real em `data_transacao`.
- A competência da parcela representa a fatura à qual ela pertence.
- A regra de fechamento vigente permanece a da DEC-019: compras do dia 1 ao 4 entram na fatura do próprio mês; compras a partir do dia 5 entram na fatura seguinte.
- A compra inicia como `Pendente` e não reduz o saldo real.
- A ação oficial de pagar a fatura liquida os lançamentos de Crédito pendentes daquela competência, sem criar uma segunda despesa.
- A liquidação grava a data real do pagamento em `data_liquidacao` e muda o status para `Pago`.
- Uma correção da forma de pagamento em um registro já pago não altera automaticamente status, competência ou data de liquidação. Forma de pagamento e estado de liquidação são dimensões independentes.

#### 3. Regra de período e ordenação da Timeline

O filtro de ano/mês selecionado determina quais registros pertencem à consulta:

**Pagos com `data_liquidacao`:**
- entram no mês/ano da data efetiva de liquidação;
- são ordenados pela data efetiva de liquidação;
- podem ter competência diferente do mês em que aparecem no extrato.

**Pagos legados sem `data_liquidacao`:**
- nunca usam `data_transacao` ou `criado_em` como substituto da data de pagamento;
- permanecem visíveis no mês/ano da competência, como exceção de compatibilidade histórica;
- aparecem em grupo próprio, sem data cronológica, identificados como “Pagos sem data de liquidação”;
- a data da operação pode ser exibida como informação complementar, claramente identificada;
- a competência preserva a visibilidade, mas não comprova o dia nem, isoladamente, o mês real em que o pagamento ocorreu. A data efetiva só pode ser recuperada por evidência confiável.

**Pendentes:**
- entram pelo mês/ano da competência;
- são ordenados por `criado_em`, em data civil de São Paulo;
- `data_transacao` pode ser exibida como informação complementar;
- `vencimento` permanece complementar e não controla a posição cronológica;
- pendentes sem `criado_em` permanecem visíveis em grupo separado, sem data inventada.

**Filtros de status:**
- `Todos` combina pagos e pendentes conforme as regras acima;
- `Pagos` aplica somente a regra de pagos;
- `Pendentes` aplica somente a regra de pendentes;
- `Mês = TODOS` consulta o ano selecionado. Pagos com liquidação usam o ano da liquidação; registros legados sem liquidação e pendentes usam o ano da competência.

#### 4. Regra do gráfico por categoria

O gráfico representa despesas por competência (`mes` + `ano`), não o extrato de caixa por data de evento.

Ele usa a base da competência selecionada e aplica os filtros de status, tipo, categoria, forma de pagamento e busca. Portanto, seu conjunto de registros pode ser diferente do conjunto cronológico que aparece na Timeline, especialmente quando a competência da fatura difere do mês de liquidação.

A interface deve identificar o gráfico como análise por competência e não sugerir que seu total seja necessariamente a soma dos cartões visíveis no recorte cronológico da Timeline.

#### 5. Compatibilidade de pagamentos legados nos indicadores

O `financial_service` possui uma aproximação histórica específica: quando um registro está Pago e não possui `data_liquidacao`, o cálculo de saldo usa o primeiro dia da competência como data técnica de compatibilidade.

Essa aproximação:
- não altera o registro no banco;
- não representa a data real do pagamento;
- não pode ser reutilizada na Timeline, em extratos ou em exportações como fato histórico;
- deve continuar sendo contabilizada como pagamento legado sem data;
- só poderá ser removida ou substituída mediante auditoria e recuperação confiável das datas históricas.

#### Justificativa

A compra, a competência da fatura, o cadastro e a liquidação são fatos diferentes. Separá-los evita que despesas sejam deslocadas entre meses, que o gráfico por competência perca valores ou que a Timeline invente datas de caixa.

#### Impacto e limites

Esta decisão não exige migração de banco. A Timeline utiliza o histórico existente e preserva pagamentos legados sem data em um grupo próprio. A recuperação de `data_liquidacao` ausente exige fonte confiável e ferramenta de auditoria específica; não deve ser inferida a partir de `data_transacao`, competência ou vencimento.

---


## DEC-029
### As invariantes de novas compras no Crédito pertencem ao Transaction Service.

**Status:** decisão vigente e implementada. Complementa DEC-019 e DEC-028.

#### 1. Criação de uma compra no Crédito

- Toda nova transação com forma_pagamento = Crédito deve iniciar como Pendente, independentemente da tela, integração ou caminho de criação.
- A criação não pode receber data_liquidacao. A liquidação só acontece pelo fluxo oficial de pagamento da fatura.
- Quando data_transacao estiver disponível e o fluxo representar uma compra simples, recorrência ou transação externa, mes + ano são derivados pela regra da DEC-019 antes da deduplicação ou persistência.
- Quando a data da compra não estiver disponível, o sistema preserva a competência informada. Não inventa uma data para calculá-la.

#### 2. Fluxos com competência previamente calculada

- inserir_parcelado calcula a competência da primeira parcela pela data da compra e avança as parcelas seguintes mês a mês. A normalização central não pode recalcular cada parcela a partir da mesma data, pois isso colapsaria todas as parcelas na mesma competência.
- Duplicação e clonagem preservam a competência de destino escolhida pelo usuário. Para uma nova obrigação de Crédito, a data real da compra original não é copiada: a nova compra ainda não aconteceu e sua data permanece ausente até ser informada.

#### 3. Edição de uma compra no Crédito

- Quando data_transacao de uma compra no Crédito é alterada, a competência é recalculada pela DEC-019. A interface apresenta a competência que será aplicada antes de salvar.
- Corrigir somente a forma de pagamento de um registro já pago não altera sua competência, status ou data_liquidacao, conforme a DEC-028.
- Não é permitido converter uma compra pendente no Crédito diretamente para Pago pela edição ou pela baixa genérica. A fatura deve ser liquidada pela ação específica.
- A edição genérica não pode alterar data_liquidacao de uma compra no Crédito já paga; correções da liquidação permanecem no fluxo especializado da fatura.

#### 4. Pagamento da fatura

- O pagamento da fatura atualiza os registros de compra existentes, todos de Crédito, de uma única competência e do tipo Despesa.
- A operação não insere uma despesa consolidada adicional.
- O serviço rejeita tentativas de liquidar compras no Crédito por operações genéricas, deixando a ação especializada de fatura como único caminho autorizado.

#### 5. Importação e restauração

- O importador CSV atual representa extratos de movimentação bancária; a data informada no extrato é usada como data da operação e da liquidação daquele movimento bancário.
- Importação de fatura/cartão não está implementada nesta etapa. Uma futura importação de compras de cartão deverá usar a data da compra e a competência da fatura, nunca a data de pagamento da fatura como data_transacao.
- Restauração de backup permanece em fluxo histórico separado e preserva status, competência e datas já registrados, inclusive compras de Crédito pagas. A regra de criação nova não pode reescrever o passado.

#### Justificativa

As regras do Crédito não podem depender da interface escolhida. O Transaction Service é a fronteira comum para manter status, competência e liquidação coerentes, sem comprometer a progressão dos parcelamentos ou reinterpretar registros históricos.

#### Impacto e limites

Não exige alteração de schema ou migração. A competência só é recalculada quando o fluxo tem uma data real e a regra de negócio exige derivação; fluxos com competência explicitamente calculada preservam esse valor.

---

## DEC-030
### O backup atual é de transações e só pode ser restaurado em uma tabela vazia.

**Status:** decisão vigente e implementada.

#### Escopo do arquivo

- O CSV exportado contém somente registros da tabela transacoes.
- O arquivo não contém dívidas informais, regras de recorrência ou configuração do saldo inicial.
- Não deve ser apresentado como backup integral do Financeiro Pro.

#### Restauração

- A restauração é permitida somente quando a tabela transacoes está vazia.
- A operação não mescla, não sobrescreve e não tenta deduplicar registros existentes.
- A tentativa de restaurar sobre uma tabela ocupada é recusada antes de qualquer INSERT.
- A verificação de tabela vazia e a inserção do lote ocorrem na mesma função/transação PostgreSQL, com lock que serializa restaurações concorrentes.
- Ocorrências recorrentes exportadas são restauradas como transações históricas independentes, sem recorrencia_id ou competencia_ocorrencia, pois o CSV não contém as regras de origem.
- Grupos de parcelamento e dados financeiros continuam preservados quando presentes no arquivo.
- O formato novo é CSV UTF-8 versão 1, com UUID por arquivo, contagem declarada e checksum SHA-256 calculado sobre o cabeçalho e o conteúdo canônicos.
- A leitura não faz inferência automática de tipos. Campos opcionais vazios tornam-se valores nulos; campos inteiros são validados e convertidos antes da RPC.
- Versão, UUID do arquivo, quantidade declarada, checksum e IDs de origem únicos são verificados antes de qualquer escrita.
- CSVs legados sem metadados de versão continuam aceitos se usarem somente colunas conhecidas e contiverem os campos obrigatórios.
- Formas de pagamento legadas fora do catálogo atual são preservadas como texto original durante a restauração; aliases conhecidos continuam sendo normalizados.
- O checksum detecta corrupção/alteração acidental, mas não é uma assinatura digital nem prova a autenticidade do arquivo.

#### Justificativa

O backup não possui uma chave externa estável suficiente para mesclar transações com segurança. Descrições, valores e datas iguais podem representar compras legítimas distintas. Recusar a restauração em base ocupada evita duplicação acidental sem inventar uma regra de deduplicação.

#### Evolução necessária

Um backup integral deverá exportar e restaurar transações, regras de recorrência, dívidas informais e configuração de saldo inicial em um fluxo coordenado e validado.

---

## DEC-031
### O importador CSV de extratos permanece indisponível na interface Mobile até existir revisão segura.

**Status:** decisão vigente. Parser legado endurecido; interface de importação não ativada.

- app.py inicializa render_mobile; components/sidebar.py, que contém a interface antiga de upload e importação, não é chamada pelo entrypoint atual.
- O parser utils/processamento.py aceita colunas reconhecidas por nome, independentemente da ordem, e mantém compatibilidade posicional apenas para DataFrames sem cabeçalho.
- A data de um movimento de extrato bancário é usada como data_transacao e data_liquidacao do movimento bancário importado.
- O parser ainda descarta linhas inválidas ou ambíguas sem produzir um relatório visível ao usuário.
- A importação atual não possui deduplicação persistente. Uma reimportação do mesmo arquivo pode criar registros repetidos.
- A interface não deve ser reativada antes de oferecer prévia, relatório de linhas válidas/inválidas, seleção de registros e proteção contra reimportação.
- Importação de fatura de cartão permanece separada do extrato bancário e não está implementada.

#### Justificativa

A importação escreve em lote e altera indicadores financeiros. Expor novamente um fluxo sem prévia, diagnóstico das linhas descartadas e controle de duplicidade apresenta risco de alterar o histórico sem revisão.

---

## DEC-032
### A RPC de liquidação também valida o contexto de pagamento de fatura no PostgreSQL.

**Status:** decisão vigente e implementada no código; a aplicação da migration nos projetos Supabase deve ser confirmada no histórico do ambiente de destino antes do deploy.

- A RPC liquidar_transacoes recebe o parâmetro p_permitir_credito, com falso como padrão.
- A baixa genérica rejeita compras já registradas como Crédito e rejeita a alteração para Crédito dentro do próprio payload de baixa.
- O pagamento especializado de fatura chama a RPC com p_permitir_credito = verdadeiro.
- Nesse modo, o PostgreSQL exige que todos os registros sejam Despesas no Crédito e pertençam a uma única competência.
- A validação SQL reconhece também os aliases históricos Saída/Saida e Cartão/Cartão de Crédito aceitos pelo normalizador da aplicação; não exige reclassificação histórica prévia.
- O modo especializado não pode alterar forma_pagamento durante a liquidação.
- A função permanece com EXECUTE concedido somente a service_role.
- A migração 20261128143239_enforce_credit_invoice_settlement.sql substitui a assinatura anterior de três parâmetros pela assinatura com o parâmetro booleano adicional.
- A migration também instala a função restaurar_backup_transacoes, que recebe o lote JSON, bloqueia a tabela durante a verificação e insere atomicamente o backup.
- A migração deve ser aplicada antes de publicar uma versão da aplicação que envie p_permitir_credito ou utilize a restauração atualizada.

#### Justificativa

A regra não deve existir apenas na camada Python. A RPC é uma porta de escrita financeira e precisa rejeitar chamadas inconsistentes no próprio banco, mesmo quando a chamada não percorre o fluxo visual esperado.

---

## DEC-033
### Dívidas informais possuem validação própria e permanecem fora do caixa principal.

**Status:** decisão vigente e implementada.

- Dívidas informais são armazenadas exclusivamente em dividas_informais e não alteram receitas, despesas, saldo disponível ou projeção da tabela transacoes.
- pessoa e descricao são obrigatórias e não podem ser strings vazias.
- valor deve ser numérico, finito e maior que zero; o Service arredonda para centavos.
- tipo aceita exclusivamente Eu devo ou Me devem.
- status é normalizado para Pago ou Pendente.
- observacao é opcional e textual.
- A edição aceita somente campos de domínio. id, criado_em e campos desconhecidos não podem ser atualizados pelo payload.
- Um lote de inserção é validado integralmente antes da escrita.
- A validação existe no Debt Service e a interface apresenta erros de domínio ao usuário.

#### Justificativa

O módulo é separado do fluxo financeiro principal. A separação de tabelas não elimina a necessidade de validar valores e campos; ela impede apenas que empréstimos entre pessoas sejam confundidos com receitas ou despesas efetivas.

---

---

## DEC-034
### Interações locais da interface Mobile devem usar limites de execução independentes.

**Status:** decisão vigente e implementada no código; validação de desempenho no Streamlit Cloud após deploy pendente.

- O formulário de Nova Transação e a Timeline com seus filtros, expansão de cartões e ações individuais são limites independentes por meio de `st.fragment`.
- O formulário e a listagem de Recorrências também são fragmentos independentes.
- As áreas da barra lateral para Ações de transações, Ferramentas (backup/restauração) e Dívidas Informais são encapsuladas em fragmentos separados.
- Interações locais devem reexecutar somente o fragmento correspondente, sem reconstruir desnecessariamente competência, indicadores, sincronização de recorrências ou outras áreas da barra lateral.
- Operações que persistem mudanças continuam solicitando rerun completo após sucesso, para atualizar histórico, indicadores e caches.
- A geração do backup é explícita; não ocorre durante a renderização passiva da barra lateral.
- `services/performance.py` registra duração, resultado, quantidade de consultas reais ao Supabase e cálculos relevantes por interação. Os logs não incluem argumentos nem conteúdo financeiro.
- `services/supabase_client.py` inicializa o cliente sob demanda e envolve `table`/`rpc` para contar chamadas efetivas a `execute()`.
- Services, regras financeiras, persistência e contrato de dados permanecem independentes de Streamlit.

#### Justificativa

A medição de produção mostrou que o rerun completo levava aproximadamente 1,8 a 4,1 segundos, enquanto o formulário de Nova Transação levava menos de 16 ms. O atraso estava principalmente no trabalho executado novamente ao redor da interação. Limites de execução locais reduzem esse trabalho sem alterar o domínio financeiro.

---

# 6. Decisões Futuras

Algumas decisões ainda dependem da evolução do projeto:

- Flutter como próxima plataforma de interface;
- Multiusuário;
- API pública;
- Open Finance;
- Inteligência Artificial como integração operacional;
- identificação física dos ciclos no banco;
- persistência definitiva do saldo de abertura;
- política de auditoria para registros históricos de `Fechamento`;
- comportamento de alterações retroativas entre ciclos;
- contas e transferências entre contas próprias;
- migração histórica da forma de pagamento;
- múltiplos cartões, caso essa necessidade seja incorporada ao domínio futuramente.

Essas decisões serão registradas quando forem oficialmente aprovadas.

---

# 7. Processo para novas decisões

Sempre que uma decisão impactar arquitetura, banco de dados, experiência do usuário, regras de negócio ou organização do projeto, ela deverá ser registrada neste documento.

---

# 8. Princípios

As decisões do Financeiro Pro devem seguir:

- Simplicidade.
- Clareza.
- Escalabilidade.
- Manutenibilidade.
- Baixo acoplamento.
- Alto reaproveitamento.

---

---

## DEC-035
### Excluir uma regra de recorrência preserva os lançamentos já materializados.

**Status:** aplicada e verificada no projeto de produção em 07 de dezembro de 2026. O histórico remoto registra a versão `20261202160424`, e a definição da RPC e suas permissões foram comparadas com o SQL local. O projeto demo está pausado e não foi verificado.

- A exclusão remove definitivamente a regra da tabela `recorrencias`.
- As transações já geradas permanecem em `transacoes`, sem alteração de valor, tipo, categoria, forma de pagamento, status, datas ou competência financeira.
- Antes da exclusão, a operação desvincula `recorrencia_id` e `competencia_ocorrencia` das ocorrências históricas, que passam a ser transações independentes.
- Desvinculação e exclusão são executadas em uma única função/transação PostgreSQL (`excluir_recorrencia`), evitando estado parcial.
- A interface exige confirmação explícita e informa que o vínculo com a regra será removido.
- Cancelar continua sendo uma alternativa diferente: interrompe novas ocorrências, mas mantém a regra cancelada disponível na listagem.

**Justificativa:** permitir remover regras de teste ou regras que deixaram de ser necessárias sem apagar o histórico financeiro nem manter registros de configuração ocupando a listagem.

---

## DEC-036
### O painel analítico de Recorrências projeta somente regras atualmente ativas.

**Status:** aprovada e implementada na Sprint 09.

- O indicador mensal representa o comprometimento das regras atualmente Ativas e vigentes no mês-calendário local atual.
- A projeção anual considera competências financeiras do mês atual até dezembro no ano corrente e janeiro a dezembro nos anos futuros.
- Somente regras cujo status atual seja `Ativa` participam dos indicadores e gráficos financeiros. Regras Pausadas e Canceladas permanecem na administração, fora dos totais.
- A elegibilidade de cada ocorrência é determinada pela data programada, calculada a partir de `dia_programado`, dentro da vigência inclusiva (`data_inicio` e `data_fim`).
- Na projeção anual, formas diferentes de `Crédito` são agrupadas pelo mês/ano da data programada. Recorrências com forma `Crédito` são agrupadas pela competência financeira da fatura, calculada pela regra vigente da DEC-019: dias 1 a 4 pertencem à fatura do próprio mês; a partir do dia 5, à fatura seguinte.
- O ano selecionado na projeção é o ano da competência financeira. Assim, uma ocorrência programada em dezembro a partir do dia 5 pode compor janeiro do ano seguinte. O cálculo deve reutilizar `transaction_service.calcular_competencia_credito`, sem duplicar a regra de fechamento.
- O indicador mensal atual continua agrupado pelo mês da ocorrência programada; a regra de competência financeira do Crédito descrita acima é específica da projeção anual.
- Valores nulos permanecem desconhecidos: somas incluem somente valores conhecidos, e a quantidade de ocorrências sem valor deve ser exibida. Totais incompletos devem ser sinalizados.
- A análise usa as regras de `recorrencias`; não soma novamente as ocorrências materializadas em `transacoes`.
- A projeção não reconstrói o passado. O modelo não mantém histórico temporal de pausas, reativações ou cancelamentos.
- A análise deve manter receitas e despesas separadas e apresentar o saldo conhecido como parcial quando houver valores desconhecidos.

**Justificativa:** distinguir compromissos recorrentes configurados de transações efetivamente materializadas, evitar dupla contagem e impedir que ausência de valor ou histórico de status seja interpretada como zero ou como fato conhecido.

**Referência de implementação:** `docs/SPRINT_09_ANALYTICS_RECORRENCIAS.md`.

---

# 9. Considerações Finais

O objetivo deste documento não é impedir mudanças. É garantir que toda mudança importante seja consciente, registrada e compreendida.

---


## DEC-037
### O saldo projetado incorpora ocorrências recorrentes futuras ainda não materializadas.

**Status:** aprovada e implementada na Sprint 10.

- O saldo projetado soma ao saldo disponível as receitas pendentes e subtrai as despesas pendentes materializadas, acrescentando também receitas e despesas de ocorrências recorrentes futuras ainda não materializadas.
- A projeção considera regras atualmente Ativa e vigência inclusiva, da competência financeira do mês local atual até a referência selecionada. Ocorrências deste mês cujo dia programado já passou continuam previstas se ainda não foram materializadas; o mês programado anterior é considerado quando a regra do Crédito desloca a ocorrência para a fatura atual. Competências financeiras anteriores ao mês atual não são reconstruídas.
- A identidade da ocorrência é recorrencia_id + competencia_ocorrencia. Se a chave existir em transacoes, o registro materializado prevalece e não há nova soma pela regra recorrente.
- Alterar o valor da regra afeta somente ocorrências futuras ainda não materializadas; valores e status materializados permanecem independentes.
- A competência de Crédito reutiliza a DEC-019 e o Transaction Service. A busca inclui o mês programado anterior quando necessário para uma fatura da competência selecionada.
- Valores ausentes permanecem desconhecidos. A soma dos valores conhecidos é identificada como parcial e acompanhada da quantidade de ocorrências sem valor.
- Recorrências previstas não alteram saldo_disponivel, que continua baseado exclusivamente em liquidações efetivas. A leitura é somente leitura e não materializa ocorrências.
- A apresentação principal Mobile mantém Pago, Pendente, Saldo disponível e Saldo projetado. Saldo calculado e Resultado acumulado deixam de ser apresentados, mas os contratos de cálculo existentes são preservados nesta etapa.

**Justificativa:** aproximar o saldo projetado dos compromissos financeiros futuros sem confundir regras recorrentes com caixa realizado, preservar transações materializadas como fonte de verdade e impedir dupla contagem.

**Referência de implementação:** docs/SPRINT_10_INDICADORES_CONSOLIDADOS.md.


---

## DEC-038
### A integração de código deve passar por uma esteira automatizada de qualidade.

**Status:** implementada localmente na Sprint 11; publicação e primeira execução no GitHub Actions pendentes.

- Pull requests e pushes para `main` executam Ruff, compilação dos módulos Python e a suíte completa de testes.
- A suíte PostgreSQL é executada com `FINANCEIRO_PRO_TEST_POSTGRES=1`, usando container efêmero e sem rede.
- O workflow possui somente permissão `contents: read` e não recebe secrets do Supabase.
- `requirements-dev.txt` concentra ferramentas de desenvolvimento sem adicionar Ruff às dependências de runtime.
- A configuração inicial de Ruff habilita erros de sintaxe, importação, nomes indefinidos e regras fundamentais; regras estilísticas adicionais serão adotadas incrementalmente após revisão do legado.

**Justificativa:** bloquear regressões conhecidas antes da integração, reproduzir localmente a validação e evitar que a qualidade dependa apenas de execução manual.
