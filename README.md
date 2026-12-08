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
- métricas financeiras;
- posição financeira consolidada, com saldo inicial configurável e transporte automático entre competências.

### 📦 Parcelamentos

- criação automática de parcelas;
- cálculo de competência por mês e ano;
- identificação por grupo de parcelamento;
- status individual por parcela;
- baixa individual ou em lote;
- exclusão de grupos de parcelamento.

### 🔄 Recorrências

- regras mensais com criação, edição, pausa, reativação, cancelamento e exclusão segura;
- materialização idempotente das ocorrências como transações independentes;
- painel Mobile com resumo mensal e distribuição de despesas por categoria;
- filtros analíticos por tipo, categoria e forma de pagamento;
- projeção anual, distribuição por pagamento e séries mensais disponíveis no serviço analítico.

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

A aplicação possui atualmente uma única interface ativa e suportada: a experiência **Mobile**, executada pelo entrypoint `app.py` com Streamlit. Componentes Desktop antigos ainda existentes no repositório são código legado e não integram o fluxo ativo.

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
│ regras de domínio e casos de │
│             uso              │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│ Adaptadores de persistência  │
│ services/database.py e      │
│ services/supabase_client.py  │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│     Supabase / PostgreSQL    │
└──────────────────────────────┘
```

---

## 🧪 Ambientes e demonstração

O projeto mantém ambientes separados para produção (`production`), demonstração (`demo`) e desenvolvimento local (`local`).
Consulte [docs/DEMO_E_TESTES.md](docs/DEMO_E_TESTES.md) para configurar os
ambientes local e demo, executar migrations, carregar dados fictícios e
trabalhar com réplicas locais anonimizadas sem misturar credenciais ou dados.

## 📚 Documentação e regras do produto

- [Decisões vigentes de negócio e arquitetura](docs/06_DECISIONS.md): fonte
  normativa para regras financeiras.
- [Auditoria do modelo financeiro e Timeline](docs/AUDITORIA_MODELO_FINANCEIRO_TIMELINE.md):
  achados, correções e riscos pendentes da revisão de novembro de 2026.
- [Documentação do banco](docs/02_DATABASE.md): estrutura e significado dos campos.
- [Guia de desenvolvimento](docs/08_DEVELOPMENT_GUIDE.md): precedência documental
  e procedimento para resolver conflitos antes de implementar.
- [Sprint 11](docs/SPRINT_11_ESTABILIZACAO_SEGURANCA.md): CI, validação das RPCs e
  pendências de segurança operacional.
- [Auditoria final da Sprint 12.4](docs/SPRINT_12_4_AUDITORIA_FINAL_SEGURANCA_DOCUMENTACAO.md):
  controles verificados, riscos remanescentes e limites da homologação externa.


## ✅ Qualidade e testes

Instale as dependências de desenvolvimento com `python -m pip install -r requirements-dev.txt`. As verificações locais equivalentes à CI são:

```bash
ruff check app.py components services utils scripts tests
python -m compileall -q app.py components services utils tests
FINANCEIRO_PRO_TEST_POSTGRES=1 python -m pytest -q
```

O GitHub Actions executa essas verificações em pushes para `main` e pull requests. Os testes PostgreSQL usam container efêmero isolado da rede; não utilizam secrets nem banco Supabase remoto.
