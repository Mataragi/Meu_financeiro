# CODEX GUIDELINES

Este documento define as regras oficiais para qualquer implementação realizada pelo Codex no projeto Financeiro Pro.

Todas as tarefas deverão respeitar integralmente estas diretrizes.

---

# Princípios Gerais

Sempre:

- Respeitar a arquitetura oficial do projeto.
- Respeitar a documentação vigente.
- Não alterar mais de um item da Sprint por execução.
- Nunca modificar documentação não relacionada.
- Nunca implementar funcionalidades fora do escopo solicitado.
- Gerar commits seguindo o padrão Conventional Commits.
- Entregar checklist e relatório final da Sprint.
- Sempre analisar possíveis efeitos colaterais antes de alterar o código.
- Nunca alterar mais arquivos do que o necessário para concluir a tarefa.
- Preservar comportamento existente, salvo quando a Sprint definir o contrário.

---

# Alterações Estruturais

Nenhuma tarefa que envolva mais de um domínio da arquitetura poderá ser implementada em uma única execução.

Exemplos de domínios:

- Persistência
- Cache
- Interface
- Regras de negócio
- Banco de dados
- Arquitetura

Toda alteração estrutural deverá ser dividida em subtarefas menores.

Cada subtarefa deverá possuir:

- escopo próprio;
- validação independente;
- commit próprio;
- possibilidade de rollback.

Evite grandes refatorações em uma única execução.

---

# Antes de Implementar

Antes de escrever qualquer código o Codex deverá:

1. Auditar os documentos relacionados e comparar suas afirmações com o código e os testes atuais.
2. Identificar documentação desatualizada, contratos contraditórios e decisões vigentes.
3. Consolidar requisitos funcionais, não funcionais e critérios de aceite.
4. Analisar a arquitetura atual, responsabilidades, contratos e dependências.
5. Identificar riscos de regressão, efeitos colaterais e itens fora de escopo.
6. Definir plano incremental, testes e estratégia de rollback.
7. Atualizar e submeter a documentação prévia para aprovação antes da implementação.
8. Confirmar que a tarefa pertence ao item atual da Sprint e que recebeu autorização para iniciar.

Caso exista conflito arquitetural ou documental, interromper a implementação.
Identificar os trechos em conflito, consultar primeiro as decisões vigentes em
`docs/06_DECISIONS.md` e registrar/confirmar uma decisão antes de prosseguir.
Sprints, Roadmap e Changelog são registros auxiliares e não podem redefinir
regras financeiras por conta própria.

---

# Durante a Implementação

Toda alteração deverá:

- preservar compatibilidade;
- evitar duplicação de código;
- manter baixo acoplamento;
- manter alta coesão;
- preservar APIs públicas;
- minimizar impacto sobre outros módulos.

---

# Após Implementar

Ao concluir uma tarefa o Codex deverá obrigatoriamente:

- Atualizar a Sprint correspondente.
- Atualizar documentação quando solicitado.
- Gerar sugestão de commit.
- Apresentar Sprint Report.
- Informar arquivos alterados.
- Informar possíveis riscos.
- Informar como validar manualmente.

---

# Limites

O Codex NÃO deverá:

- implementar funcionalidades fora da Sprint;
- alterar regras de negócio sem aprovação;
- criar novas arquiteturas sem justificativa;
- modificar documentos não relacionados;
- executar grandes refatorações sem subdivisão;
- remover código sem explicar o motivo.

---

# Objetivo

O papel do Codex é executar tarefas previamente planejadas.

O planejamento, arquitetura, validação técnica e decisões de produto permanecem sob responsabilidade do processo de desenvolvimento do Financeiro Pro.