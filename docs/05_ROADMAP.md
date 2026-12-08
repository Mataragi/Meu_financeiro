# Financeiro Pro

# Product Roadmap

**Versão do Documento:** 1.0

**Compatível com:** Financeiro Pro v0.9.x

**Status:** Documento Vivo

**Última atualização:** 08 de dezembro de 2026

---

# 1. Objetivo

Este documento define a estratégia de evolução do Financeiro Pro.

O Roadmap representa a ordem planejada para o crescimento do produto.

A ordem das funcionalidades não foi definida pela complexidade da implementação.

Foi definida pelo impacto arquitetural de cada etapa.

Cada nova funcionalidade deve fortalecer a base do sistema antes da próxima evolução.

---

# 2. Filosofia

O Financeiro Pro evolui seguindo um princípio simples:

> Primeiro construir uma base sólida.

> Depois adicionar novas funcionalidades.

Não serão implementados recursos apenas por serem interessantes.

Cada evolução deve resolver um problema real.

---

# 3. Estado Atual

Situação Geral

🟢 MVP Funcional

O sistema atualmente possui:

✔ Cadastro

✔ Edição

✔ Exclusão

✔ Parcelamentos

✔ Timeline unificada

✔ Posição financeira consolidada e saldo inicial configurável

✔ Recorrências com painel analítico Mobile

✔ Indicadores principais consolidados com recorrências futuras (Sprint 10)

✔ Backup de transações versionado e verificável (restauração restrita a base vazia)

◐ Parser CSV legado (interface indisponível)

✔ Dívidas Informais

✔ Interface Mobile única e suportada

✔ Documentação

✔ CI GitHub Actions implementada; execução hospedada aprovada no PR #4 (Sprint 12.2)

A partir deste ponto o projeto entra na fase de consolidação.

---

# 4. Fase 1 — Consolidação da Arquitetura

Status

🟡 Em consolidação. O cache compartilhado, o normalizador central de status e as principais fronteiras de leitura já existem. Permanecem a redução dos módulos extensos, o isolamento de Streamlit na infraestrutura e a validação operacional dos ambientes.

Objetivo

Reduzir dívida técnica.

Preparar o sistema para crescimento.

---

## Etapas

### Documentação

Status

🟢

---

### Revisão da Arquitetura

Status

🟠

---

### Organização dos Services

Status

🟠 Parcial. Os domínios possuem Services próprios, mas Transaction Service, Analytics de Recorrências e a fachada `database.py` ainda concentram responsabilidades que podem ser separadas incrementalmente.

Objetivo

Separar responsabilidades sem refatorações amplas e sem alterar contratos financeiros já validados.

---

### Invariantes do modelo de Crédito

Status

🟢 Implementado e coberto por testes

Objetivo

Centralizar no Transaction Service o status inicial, a competência, a edição
e a liquidação de compras no Crédito. Preservar as competências previamente
calculadas de parcelamentos e destinos escolhidos em duplicações/clonagens,
sem reescrever datas históricas.

Contrato vigente: DEC-029 em docs/06_DECISIONS.md.
Implementação e validação: docs/SPRINT_05_INVARIANTES_CREDITO.md.

---

### Interface Mobile

Status

🟢

Objetivo

Manter uma interface única, mobile-first, com fluxos consistentes e sem dependência de uma experiência Desktop paralela.

---

### Padronização

Status

🟡 Base centralizada implementada para status e tipos financeiros; revisão de aliases históricos, categorias e nomenclatura permanece incremental.

Objetivo

Padronizar:

- nomenclatura

- status

- categorias

- organização dos módulos

### Segurança operacional e ambientes

Status

🟡 Homologação parcial. O acesso privado do Streamlit Cloud foi confirmado manualmente pelo usuário; permanecem pendentes a confirmação independente das variáveis do deploy e a reconciliação do histórico de migrations.

- A última verificação read-only documentada para a produção Supabase (07/12/2026) registrou `ACTIVE_HEALTHY`, RLS habilitado nas cinco tabelas públicas verificadas e privilégios de tabela concedidos somente a `service_role`.
- A RPC `excluir_recorrencia(bigint)` foi observada em produção com execução restrita a `service_role`.
- O usuário confirmou que a aplicação hospedada está restrita e que o acesso em janela anônima exige login. Essa configuração é externa ao repositório e não pode ser validada pelo CI; revalidar após mudanças nas regras de compartilhamento.
- A aplicação usa `service_role` no backend e ainda não possui Supabase Auth ou isolamento por usuário/tenant. A allow-list da hospedagem é uma barreira crítica: qualquer pessoa autorizada na aplicação opera com o acesso do backend.
- `FINANCEIRO_PRO_ENV` mantém o padrão `production` no código. O script `scripts/run_local.sh` força `local` e exige endpoint loopback. A variável configurada no Streamlit Cloud não foi inspecionada nesta auditoria; confirmar explicitamente `FINANCEIRO_PRO_ENV=production` no deploy.
- O projeto Supabase demo está `INACTIVE`; não reativar sem decisão explícita sobre custo/uso.
- O baseline `20260801000000` não consta no histórico remoto de produção na última consulta documentada. Não executar `db push` nesse projeto antes de reconciliar o histórico com `migration repair` e revisar o plano.
---

# 5. Fase 2 — Experiência do Usuário

Status

🟡 Planejada

Objetivo

Melhorar a utilização diária.

---

## Timeline

Status

🟢 Implementação unificada concluída. Validação visual manual da Timeline e dos cenários históricos permanece pendente.

Prioridade

★★★★★

Objetivo

Manter uma Timeline única com três filtros de status. Pagos são posicionados
pela data efetiva de liquidação; pagos legados sem essa data permanecem em
grupo próprio pela competência, sem data fictícia; pendentes são posicionados
por `criado_em` e filtrados pela competência.

O gráfico de despesas é uma análise por competência (`mes` + `ano`) e não
precisa somar exatamente os cartões visíveis no recorte cronológico da Timeline.

Contrato vigente: `DEC-028` em `docs/06_DECISIONS.md`.
Implementação e testes: `docs/SPRINT_04_TIMELINE.md`.

---

## Importador CSV inteligente

Status

⏸️ Adiado, sem prioridade definida. Não faz parte do escopo ativo.

O parser CSV legado permanece isolado no projeto, e sua interface antiga não é
carregada pelo Mobile. Uma eventual retomada deverá incluir prévia, validação por
linha, seleção e deduplicação persistente antes de voltar a ficar disponível.

## Próximos Vencimentos

Prioridade

★★★★★

Objetivo

Antecipar compromissos financeiros.

---

## Melhorias Mobile

Prioridade

★★★★☆

Objetivo

Reduzir cliques.

Melhorar leitura.

Aumentar velocidade.

---

# 6. Fase 3 — Automações

Status

🟡 Parcialmente executada. O MVP de Recorrências está implementado; categorização
inteligente e importação inteligente permanecem planejadas.

---

## Recorrências

Status

🟢 MVP implementado; base analítica, painel Mobile, filtros e auditoria final da Sprint 09 concluídos. Suíte completa aprovada.

Prioridade

★★★★★

Objetivo

Eliminar cadastros repetitivos por meio de regras mensais, lifecycle próprio e
materialização idempotente de ocorrências. A evolução priorizada é o painel
analítico mensal e anual especificado na Sprint 09, com indicadores, projeção
por vigência e análises por categoria e forma de pagamento. Expansão de
periodicidade, flexibilidade de valores e gerenciamento avançado de ocorrências
permanecem fora desta Sprint.

---

## Categorização Inteligente

Prioridade

★★★★☆

Objetivo

Reconhecer lançamentos automaticamente.

---

## Importação CSV inteligente

Status

⏸️ Adiada, sem prioridade definida. Fora do escopo atual do produto.

O parser legado é mantido sem exposição na interface Mobile. Se a necessidade
voltar a existir, reavaliar o escopo e implementar prévia, diagnóstico por linha,
seleção e deduplicação persistente antes de reativar a importação.

---

# 7. Fase 4 — Patrimônio

Status

🟡 Planejada

Objetivo

Separar patrimônio do fluxo financeiro.

---

## Contas

- Conta Corrente

- Poupança

- Carteira

---

## Corretoras

Controle de saldo investido.

---

## Investimentos

Controle patrimonial.

---

## Patrimônio Líquido

Evolução do patrimônio.

---

# 8. Fase 5 — Inteligência Financeira

Status

🟡 Planejada

---

## Relatórios

---

## Indicadores

---

## Evolução Mensal

---

## Comparativos

---

## Metas

---

# 9. Fase 6 — Plataforma

Status

🟡 Planejada

---

## Login

---

## Multiusuário

---

## Compartilhamento

---

## API

---

## Flutter

---

## SaaS

---

# 10. Funcionalidades Futuras

Estas funcionalidades poderão ser avaliadas futuramente.

Não possuem prioridade definida.

- IA para sugestões financeiras.

- Open Finance.

- Sincronização bancária.

- Notificações.

- Planejamento financeiro.

- Metas automáticas.

- Assistente financeiro.

Sua implementação dependerá da maturidade da arquitetura.

---

# 11. Critérios para Aprovação de Novas Funcionalidades

Antes de qualquer desenvolvimento deverão ser respondidas as seguintes perguntas.

A funcionalidade:

Resolve um problema real?

Mantém a simplicidade do sistema?

Pode ser reutilizada?

Não aumenta dívida técnica?

Possui valor claro para o usuário?

Caso uma funcionalidade não atenda esses critérios, ela deverá ser reavaliada.

---

# 12. Funcionalidades Deliberadamente Não Planejadas

O Financeiro Pro não pretende competir com ERPs corporativos.

Por esse motivo não fazem parte do planejamento atual funcionalidades como:

- Controle de estoque.

- Emissão de notas fiscais.

- Gestão empresarial.

- Múltiplos módulos administrativos.

O foco permanece no controle financeiro pessoal.

---

# 13. Visão de Longo Prazo

O objetivo final do Financeiro Pro é tornar-se um software de finanças pessoais robusto, simples e confiável.

Sua evolução deverá preservar três pilares fundamentais:

- Simplicidade.

- Organização.

- Escalabilidade.

Toda nova funcionalidade deverá fortalecer esses pilares.

Nunca enfraquecê-los.

---

# 14. Considerações Finais

O Roadmap não representa uma promessa de datas.

Ele representa uma direção.

As prioridades poderão mudar conforme novas necessidades surgirem.

Entretanto, a filosofia do produto permanecerá constante:

Evoluir de forma incremental.

Priorizar qualidade antes de quantidade.

Construir um software preparado para crescer por muitos anos.