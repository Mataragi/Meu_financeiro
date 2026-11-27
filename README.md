# 💰 Financeiro Pro

> **Controle financeiro pessoal com foco em simplicidade, confiabilidade e evolução sustentável.**

O **Financeiro Pro** é uma aplicação de controle financeiro pessoal criada para substituir uma planilha por uma ferramenta própria, simples de usar no dia a dia e construída com princípios reais de engenharia de software.

O projeto começou como uma solução para uma necessidade pessoal e evoluiu para um laboratório prático de **programação, arquitetura, modelagem de dados, refatoração, documentação, controle de versão e evolução incremental de produto**.

---

## 🎯 Visão do produto

O Financeiro Pro não tem como objetivo se tornar um sistema financeiro excessivamente complexo.

A proposta é deliberadamente simples:

> **Resolver poucos problemas importantes extremamente bem.**

O produto prioriza:

- simplicidade de uso;
- confiabilidade dos dados;
- poucos cliques;
- regras financeiras consistentes;
- baixo acoplamento;
- manutenibilidade;
- evolução incremental;
- documentação técnica;
- qualidade antes de quantidade.

A intenção é construir um sistema útil hoje e suficientemente sólido para evoluir amanhã.

---

## ✨ Funcionalidades

### 💳 Transações

- Cadastro de entradas e saídas;
- edição de lançamentos;
- exclusão individual e em lote;
- filtros por período e status;
- busca por descrição;
- controle de status;
- categorias;
- vencimentos;
- métricas financeiras.

### 📦 Parcelamentos

- criação automática de parcelas;
- cálculo de competência por mês e ano;
- identificação por grupo de parcelamento;
- status individual por parcela;
- baixa individual ou em lote;
- exclusão de grupos de parcelamento.

### 🤝 Dívidas informais

Controle separado para valores emprestados entre pessoas, mantendo esse domínio independente do fluxo principal de transações.

### 📥 Importação de extratos

O parser CSV legado foi revisado para reconhecer colunas por nome e processar
valores bancários com notação brasileira. **A interface de importação não está
disponível na aplicação Mobile atual.** A reativação depende de prévia,
relatório de linhas rejeitadas, seleção e proteção contra duplicidades.

### 💾 Backup de transações

- Exportação CSV da tabela transacoes;
- restauração somente quando a tabela de transações está vazia;
- ocorrências recorrentes são restauradas como registros independentes.

O arquivo atual não inclui dívidas informais, regras de recorrência ou saldo
inicial. Consulte DEC-030 antes de utilizar a restauração.

### 📱 Interface

A aplicação possui atualmente uma experiência **mobile-first**, com componentes organizados para os principais fluxos de interação.

A interface continua em processo de evolução para uma experiência cada vez mais simples, responsiva e consistente.

---

# 🏗️ Arquitetura

O Financeiro Pro utiliza uma aplicação monolítica organizada em camadas, com responsabilidades progressivamente separadas.

```text
┌──────────────────────────────┐
│            Usuário           │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│       Interface / UI         │
│          Streamlit           │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│          Components          │
│   apresentação e interação   │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│           Services           │
│     regras e casos de uso    │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│          Repository          │
│      acesso à persistência   │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│     Supabase / PostgreSQL    │
└──────────────────────────────┘
```

---

## 🧪 Ambientes e demonstração

O projeto mantém ambientes isolados para produção, homologação e testes.
Consulte [docs/DEMO_E_TESTES.md](docs/DEMO_E_TESTES.md) para configurar o
Supabase demo, executar migrations, carregar dados fictícios e iniciar a
aplicação no ambiente correto.

## 📚 Documentação e regras do produto

- [Decisões vigentes de negócio e arquitetura](docs/06_DECISIONS.md): fonte
  normativa para regras financeiras.
- [Auditoria do modelo financeiro e Timeline](docs/AUDITORIA_MODELO_FINANCEIRO_TIMELINE.md):
  achados, correções e riscos pendentes da revisão de novembro de 2026.
- [Documentação do banco](docs/02_DATABASE.md): estrutura e significado dos campos.
- [Guia de desenvolvimento](docs/08_DEVELOPMENT_GUIDE.md): precedência documental
  e procedimento para resolver conflitos antes de implementar.
