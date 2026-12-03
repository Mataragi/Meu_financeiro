# Financeiro Pro

# Software Architecture

**Versão:** 1.0
**Status:** Documento Vivo
**Última atualização:** 02 de dezembro de 2026

---

# 1. Visão Geral da Arquitetura

O Financeiro Pro é uma aplicação desenvolvida utilizando arquitetura em camadas.

Seu principal objetivo é separar interface, regras de negócio, acesso aos dados e utilidades, facilitando manutenção, evolução e futuras migrações tecnológicas.

A aplicação atualmente utiliza Streamlit como camada de apresentação e Supabase como banco de dados.

Embora seja um sistema monolítico, sua estrutura foi organizada para reduzir acoplamento entre os módulos.

---

# 2. Arquitetura Geral

```
                 Usuário
                     │
                     ▼
            Interface Streamlit
                     │
                     ▼
              Components (UI)
                     │
                     ▼
          Services de aplicação/domínio
                     │
                     ▼
       services/database.py + supabase_client.py
                     │
                     ▼
             Supabase / PostgreSQL
```

O projeto ainda não possui um diretório `repositories/` separado. A fachada
de persistência atual está em `services/database.py`, com inicialização e
configuração do cliente em `services/supabase_client.py`. Um Repository
independente continua sendo uma possibilidade de evolução arquitetural, não
uma camada física já extraída.

Cada camada possui responsabilidades específicas.

Nenhuma camada deve assumir responsabilidades pertencentes à outra.

---

# 3. Estrutura do Projeto

```
Financeiro Pro
├── app.py
├── components/        # interface Mobile ativa e componentes legados
├── services/          # domínio, casos de uso, persistência e instrumentação
├── utils/             # normalização, formatação e processamento
├── scripts/           # setup, demo, auditoria e réplica local
├── supabase/          # config.toml, migrations e seed.sql
├── tests/             # testes unitários, AppTest e integração PostgreSQL
├── docs/              # documentação, decisões, ADRs e Sprints
├── .streamlit/        # secrets locais; secrets.toml é ignorado pelo Git
├── requirements.txt
└── pytest.ini
```

Arquivos gerados localmente em `.local/` e logs de execução não são parte do
contrato versionado do produto.

---

# 4. Responsabilidade de Cada Pasta

## app.py

Responsável apenas por iniciar a aplicação.

Suas responsabilidades são:

- configurar Streamlit;
- carregar interface;
- controlar modo de execução;
- iniciar componentes principais.

Ele nunca deve conter regras de negócio.

---

## components/

Contém exclusivamente elementos da interface.

Exemplos:

- telas
- formulários
- tabelas
- botões
- métricas
- filtros

Componentes podem solicitar dados aos Services.

Nunca devem acessar diretamente o banco de dados.

---

## services/

Representa a camada de negócio.

É responsável por:

- casos de uso e regras de domínio de transações, parcelamentos, Crédito,
  recorrências, dívidas informais e posição financeira;
- preparação da Timeline e dos indicadores analíticos;
- integrações externas e ponte de payloads do ChatGPT;
- backup, validação e restauração;
- coordenação do acesso à persistência por `database.py` e
  `supabase_client.py`;
- cache e instrumentação de consultas/interações.

services/transaction_service.py é a fronteira comum para normalizar novas
transações, validar status e liquidação e proteger as regras de Crédito.
Exceções históricas, como restauração de backup, devem permanecer em fluxos
explícitos e separados.

Toda regra importante deve nascer aqui.

---

## Transações, liquidação e regras de Crédito

services/transaction_service.py normaliza novas transações e controla os
fluxos de criação, edição, parcelamento e liquidação. A RPC PostgreSQL também
valida o modo de baixa: Crédito só pode ser liquidado pela ação especializada
de pagamento da fatura. A migração correspondente deve ser aplicada antes do
deploy do cliente que envia o novo parâmetro.

A restauração de backup é um fluxo histórico separado e não usa o normalizador
de novas transações. A verificação de tabela vazia e a inserção são coordenadas
por uma RPC transacional no Repository, com lock para impedir restaurações
concorrentes sobre a mesma base.

---

## Timeline — fronteira entre Services e Components

A preparação de dados da Timeline pertence a `services/timeline_service.py`.
Esse módulo é responsável por interpretar as datas, aplicar competência e
período, separar pagamentos legados sem liquidação e ordenar os registros.

`components/mobile_transactions.py` é responsável somente por filtros de
interface, renderização de cartões, grupos, avisos e gráfico. Components não
devem implementar regras temporais ou financeiras nem importar lógica de
Timeline de outros Components.

Os testes de contrato da Timeline ficam em
`tests/test_transaction_timeline.py` e devem importar diretamente o Service.

---

## utils/

Contém funções auxiliares.

Exemplos:

- formatação
- processamento
- conversões
- leitura de arquivos

Nunca devem depender da interface.

---

## docs/

Contém toda documentação oficial do projeto.

É considerada parte integrante da aplicação.

Mudanças arquiteturais importantes obrigatoriamente exigem atualização desta pasta.

---

# 5. Fluxo Principal da Aplicação

Quando um usuário realiza uma ação, o fluxo esperado é:

```
Usuário

↓

Interface

↓

Components

↓

Services

↓

Supabase

↓

Banco

↓

Services

↓

Components

↓

Interface
```

A interface nunca deve conhecer detalhes do banco.

Toda comunicação ocorre através dos serviços.

---

# 6. Fluxo de Cadastro

```
Usuário

↓

Formulário

↓

Validação

↓

Service

↓

Supabase

↓

Tabela transacoes

↓

Limpeza do cache

↓

Atualização da Interface
```

---

# 7. Fluxo de Consulta

```
Usuário

↓

Filtro

↓

Services

↓

Supabase

↓

DataFrame

↓

Processamento

↓

Tabela

↓

Usuário
```

---

# 8. Camadas da Aplicação

## Interface

Responsável apenas pela experiência do usuário.

Não deve conter:

- SQL
- consultas
- regras financeiras
- lógica de parcelamentos

---

## Serviços

Responsáveis por toda regra de negócio.

Exemplos:

- parcelamento
- atualização
- filtros
- clonagem
- backup

---

## Persistência

A persistência está atualmente concentrada em `services/database.py`, que
oferece operações de leitura e escrita para os Services. O cliente e a seleção
do ambiente Supabase ficam em `services/supabase_client.py`.

Essa implementação não corresponde ainda a um diretório Repository separado.
A extração de repositórios dedicados é uma evolução possível, desde que reduza
acoplamento sem criar camadas artificiais.

---

# 9. Banco de Dados

O banco possui quatro tabelas de domínio/configuração utilizadas pela aplicação:
`transacoes`, `recorrencias`, `dividas_informais` e
`configuracao_disponibilidade`. A tabela legada `usuarios` permanece no schema
inicial, mas não participa do fluxo atual nem representa autenticação ativa.

```
transacoes

↓

Fluxo financeiro
```

```
dividas_informais

↓

Controle de dívidas pessoais
```

```
recorrencias

↓

Regras mensais e analíticas
```

```
configuracao_disponibilidade

↓

Saldo inicial consolidado e data-base
```

Recorrências possuem regras próprias em `recurrence_service.py`, mas os
lançamentos concretos continuam pertencendo a `transacoes`.

A análise das regras recorrentes é uma responsabilidade distinta da análise
das transações materializadas. A Sprint 09 especifica um serviço analítico
(`recurrence_analytics_service.py`) sem acesso direto ao banco ou dependência
de Streamlit. Ele recebe regras consultadas pelo `recurrence_service.py` e
prepara indicadores e agregações para a interface Mobile. Essa separação evita
misturar compromissos configurados com despesas efetivamente registradas e
evita dupla contagem de ocorrências.

---

# 10. Fonte Oficial dos Dados

Uma decisão arquitetural importante:

A tabela **transacoes** é a principal fonte de verdade do sistema.

Ela alimenta:

- Dashboard
- Timeline
- Relatórios
- Filtros
- Métricas
- Parcelamentos

Novas funcionalidades devem reutilizar essa tabela sempre que possível.

---

# 11. Cache

O sistema utiliza dois níveis de cache.

## cache_resource

Responsável por manter o cliente Supabase.

## cache_data

Responsável pelas consultas.

Quando uma escrita altera dados consultados por uma função cacheada, deve-se invalidar o cache dessa função por meio de `invalidar_cache(funcao_cacheada)`. Evite limpar globalmente todos os dados em cache quando apenas uma consulta foi afetada. A invalidação deve ocorrer depois da operação de persistência bem-sucedida.

---

# 12. Princípios Arquiteturais

O projeto segue os seguintes princípios.

## Responsabilidade Única

Cada módulo deve possuir apenas uma responsabilidade principal.

---

## Baixo Acoplamento

Módulos devem conhecer o mínimo possível uns dos outros.

---

## Alta Coesão

Cada arquivo deve tratar apenas de assuntos relacionados ao seu domínio.

---

## Reutilização

Antes de criar uma função nova deve ser avaliado se já existe uma implementação semelhante.

Duplicação é considerada dívida técnica.

---

## Escalabilidade

Toda implementação deve considerar futuras expansões.

Entre elas:

- Login
- Multiusuário
- Flutter
- APIs
- Relatórios

---

# 13. Arquitetura Atual

Atualmente a arquitetura encontra-se em transição.

Pontos positivos:

✔ Separação entre Components, Services e Utils.

✔ Uso de cache.

✔ Organização do projeto.

✔ Modularização da interface mobile.

Pontos em evolução:

- `services/database.py` ainda concentra operações de persistência de vários
  domínios; a extração de repositórios dedicados permanece uma oportunidade.
- `components/dashboard.py` e `components/sidebar.py` são componentes legados
  fora do entrypoint ativo; não devem ser confundidos com uma segunda interface
  suportada nem receber novas funcionalidades.
- A arquitetura lógica de Repository ainda não foi extraída para um pacote
  próprio; hoje a fronteira de persistência está dentro de `services/`.

Esses pontos serão tratados gradualmente.

---

# 14. Arquitetura Alvo

A arquitetura desejada é:

```
Interface

↓

Components

↓

Application Services

↓

Domain Services

↓

Repository

↓

Supabase
```

Essa separação permitirá:

- maior reutilização;
- testes automatizados;
- migração para Flutter;
- criação de API;
- crescimento do sistema.

---

# 15. Regras Arquiteturais

Toda nova implementação deverá obedecer às seguintes regras.

✅ Componentes não acessam banco.

✅ Toda regra financeira pertence aos Services.

✅ Utilitários permanecem independentes.

✅ Código duplicado deve ser evitado.

✅ Documentação deve acompanhar mudanças importantes.

---

# 16. Evolução da Arquitetura

A arquitetura evoluirá na seguinte ordem.

Fase 1

- Consolidação dos Services

Fase 2

- Timeline

Fase 3

- Recorrências

Fase 4

- Organização Patrimonial

Fase 5

- Login

Fase 6

- Multiusuário

Fase 7

- Flutter

Cada etapa deverá preservar os princípios definidos neste documento.

---

# 17. Considerações Finais

A arquitetura do Financeiro Pro foi projetada para crescer de forma incremental.

O objetivo não é construir um sistema complexo.

O objetivo é construir um sistema simples, organizado e preparado para evoluir.

Toda decisão técnica deverá priorizar:

1. Clareza.

2. Organização.

3. Simplicidade.

4. Reutilização.

5. Escalabilidade.

A arquitetura deve servir ao produto.

Nunca o contrário.
