# Financeiro Pro

# Development Guide

**Versão do Documento:** 1.0

**Compatível com:** Financeiro Pro v0.9.x

**Status:** Documento Vivo

**Última atualização:** 08 de dezembro de 2026

---

# 1. Objetivo

Este documento estabelece os padrões de desenvolvimento do Financeiro Pro.

Seu objetivo é garantir que todas as novas funcionalidades sejam implementadas de forma consistente, organizada e alinhada com a arquitetura do projeto.

As diretrizes aqui definidas devem ser seguidas durante todo o ciclo de desenvolvimento.

---

# 2. Filosofia de Desenvolvimento

O Financeiro Pro segue cinco princípios fundamentais.

## Simplicidade

A solução mais simples deve ser priorizada sempre que atender aos requisitos do problema.

Evitar complexidade desnecessária.

---

## Clareza

O código deve ser fácil de entender.

Código legível é mais importante do que código "inteligente".

---

## Organização

Cada módulo possui uma responsabilidade específica.

Evitar arquivos com múltiplas responsabilidades.

---

## Escalabilidade

Toda implementação deve considerar o crescimento futuro do sistema.

Evitar soluções que dificultem futuras evoluções.

---

## Manutenibilidade

O código deve facilitar manutenção, correções e futuras implementações.

---

# 3. Fluxo de Desenvolvimento

Toda nova funcionalidade deverá seguir o seguinte fluxo.

```
Ideia

↓

Auditoria da documentação e do código atual

↓

Requisitos e critérios de aceite

↓

Decisões de produto e regras de negócio

↓

Arquitetura, contratos, riscos e plano incremental

↓

Documentação prévia aprovada

↓

Implementação por etapas pequenas

↓

Testes e validação manual

↓

Atualização da documentação e Changelog

↓

Revisão e publicação autorizada
```

Nenhuma funcionalidade relevante deverá ser implementada sem documentação prévia.
A auditoria deve comparar documentação e implementação real, identificar
informações desatualizadas e resolver divergências antes de planejar alterações.
O plano deve declarar explicitamente o que está fora de escopo, quais dados ou
serviços serão reutilizados, se há necessidade real de alteração no banco e
quais riscos exigem aprovação. A documentação prévia não deve registrar como
implementado algo que ainda é apenas proposto.

---

# 4. Organização do Projeto

A estrutura oficial do projeto é:

```
Meu_financeiro/
├── app.py
├── components/        # interface Mobile e componentes legados
├── services/          # domínio, casos de uso, persistência e instrumentação
├── utils/             # funções auxiliares puras
├── scripts/           # setup, demo, auditoria e réplica local
├── supabase/          # migrations, configuração e seed
├── tests/             # unitários, AppTest e integração PostgreSQL
├── docs/              # arquitetura, produto, decisões e Sprints
├── .streamlit/        # secrets locais; secrets.toml é ignorado pelo Git
├── .env*              # variáveis locais; arquivos de ambiente são ignorados
├── requirements.txt
└── pytest.ini
```

Cada diretório possui uma responsabilidade específica.

---

## components

Responsável pela interface.

Não deve conter regras de negócio.

---

## services

Contém regras de domínio e casos de uso, como transações, Crédito,
parcelamentos, recorrências, posição financeira, dívidas informais, integração
externa, backup e Timeline. A persistência atual é oferecida por
`services/database.py`, com cliente e seleção segura de ambiente em
`services/supabase_client.py`; ainda não existe diretório `repositories/`.

---

## utils

Funções reutilizáveis.

Conversões.

Formatações.

Processamentos auxiliares.

---

## docs

Toda documentação oficial do projeto.

---

## Aplicação de migrations

Quando uma alteração no Service exigir uma nova assinatura de RPC ou uma
restrição no PostgreSQL, a migration deverá ser aplicada e validada no ambiente
alvo antes de publicar a versão da aplicação que depende dela. Não publicar
o cliente primeiro: o código e a assinatura da RPC precisam evoluir juntos.

A validação deve incluir testes de integração PostgreSQL isolados e confirmação
dos privilégios da função. Nunca aplicar migrations diretamente em produção
sem revisão do diff, confirmação do projeto Supabase e autorização explícita.

---

# 5. Regras para Desenvolvimento

Antes de criar qualquer funcionalidade, responder:

- Qual problema ela resolve?
- Existe uma solução mais simples?
- Essa funcionalidade já existe em outro módulo?
- Ela aumenta a complexidade do sistema?
- Ela respeita a arquitetura atual?

Caso alguma resposta gere dúvida, a implementação deve ser reavaliada.

---

# 6. Padrões de Código

## Nomes

Utilizar nomes claros e descritivos.

Exemplo:

```
carregar_transacoes()

inserir_transacao()

dar_baixa()

calcular_metricas()
```

Evitar abreviações desnecessárias.

---

## Funções

Cada função deve possuir apenas uma responsabilidade.

Funções muito grandes devem ser divididas.

---

## Comentários

Comentar apenas quando necessário.

O código deve ser autoexplicativo sempre que possível.

---

## Reutilização

Evitar duplicação de código.

Caso uma lógica seja utilizada em mais de um lugar, ela deverá ser centralizada.

---

# 7. Organização dos Módulos

Antes de criar um novo arquivo, verificar se a funcionalidade pertence a um módulo existente.

Criar novos módulos apenas quando houver uma nova responsabilidade claramente definida.

---

# 8. Banco de Dados

Toda alteração estrutural deve respeitar os princípios definidos em:

- `docs/02_DATABASE.md`
- `docs/01_ARCHITECTURE.md`
- `docs/09_ARCHITECTURE_DECISIONS.md`
- `docs/06_DECISIONS.md` para regras de negócio e financeiras

Mudanças estruturais devem ser documentadas antes da implementação.

## Ordem de autoridade documental

Para regras de negócio e comportamento financeiro, consultar primeiro
`docs/06_DECISIONS.md`. Decisões marcadas como vigentes são normativas;
decisões substituídas preservam histórico, mas não orientam código novo.

Os documentos de Sprint registram implementação, escopo e validação. O
Roadmap registra planejamento. O Changelog registra alterações realizadas.
Nenhum desses documentos deve contradizer ou sobrescrever silenciosamente uma
decisão vigente.

Quando houver divergência:
1. identificar os documentos e trechos conflitantes;
2. não escolher uma regra por inferência;
3. formalizar a decisão vigente no Decisions Log;
4. alinhar Sprint, Features, Database, indicadores, Roadmap e Changelog
   afetados;
5. só então alterar o código e os testes.

As referências de documentação técnica devem apontar para os arquivos reais do
repositório: `docs/01_ARCHITECTURE.md`, `docs/02_DATABASE.md`,
`docs/09_ARCHITECTURE_DECISIONS.md` e `docs/06_DECISIONS.md`.

---

# 9. Atualização da Documentação

Sempre que houver mudanças relevantes deverão ser atualizados:

Product Vision (quando houver mudança de visão)

Architecture (quando houver mudança estrutural)

Database (quando houver alteração de dados)

Features (quando houver nova funcionalidade)

Roadmap (quando houver alteração de planejamento)

Decisions (quando houver nova decisão)

Changelog (quando houver nova versão)

Architecture Decisions (quando houver nova ADR)

---

# 10. Processo de Refatoração

Refatorações devem seguir os seguintes princípios.

- Não alterar comportamento esperado.
- Melhorar legibilidade.
- Reduzir acoplamento.
- Eliminar duplicações.
- Preservar compatibilidade.

---

# 11. Controle de Qualidade

Antes de finalizar uma implementação verificar:

☐ Código organizado.

☐ Funções pequenas.

☐ Sem duplicação.

☐ Interface consistente.

☐ Banco atualizado.

☐ Documentação atualizada.

☐ Changelog atualizado.

☐ Código testado.

### Esteira automatizada

Instale as ferramentas de desenvolvimento com `python -m pip install -r requirements-dev.txt`. O conjunto de verificações usado localmente e no GitHub Actions é:

```bash
ruff check app.py components services utils scripts tests
python -m compileall -q app.py components services utils tests
FINANCEIRO_PRO_TEST_POSTGRES=1 python -m pytest -q
```

A suíte PostgreSQL inicia um container efêmero com `--network=none` e o remove ao final. O workflow não recebe nem utiliza credenciais do Supabase.

Os testes funcionais entre camadas devem priorizar fluxos observáveis pelo usuário:
interface Mobile (`AppTest`) → Service real → repositório de teste isolado →
resultado financeiro calculado pelo Financial Service. O repositório em memória
verifica contratos entre camadas, mas não substitui os testes PostgreSQL de
atomicidade, concorrência, RPCs e privilégios. Testes funcionais nunca devem
usar credenciais ou executar escritas no Supabase remoto.

### Logs da aplicação e proteção de dados

- A inicialização de `app.py` chama `services.logging_config.configurar_logging()`; a configuração é idempotente para suportar os reruns do Streamlit sem duplicar handlers.
- Os módulos obtêm loggers pelo namespace `financeiro_pro`, com nível `INFO` e formato padronizado de data/hora, severidade, módulo e mensagem.
- Eventos de desempenho usam `LOGGER.info()` e preservam o prefixo `[PERF]`, incluindo duração, quantidade de consultas e cálculos, sem registrar argumentos ou conteúdo financeiro.
- Falhas inesperadas tratadas na interface devem usar `registrar_falha_segura()`. O registro inclui o tipo da exceção e os frames (arquivo, função e linha), mas omite a mensagem da exceção e o texto-fonte da linha para reduzir o risco de expor respostas remotas ou dados financeiros.
- Mensagens de validação esperadas continuam sendo apresentadas ao usuário por meio do feedback da interface; não devem gerar stack trace como se fossem falhas inesperadas.
- Não registrar tokens, secrets, payloads, descrições de transações, valores, respostas brutas de APIs ou dados pessoais. Não usar `logger.exception()` para falhas de clientes externos sem sanitização explícita.

---

# 12. Princípios Arquiteturais

O Financeiro Pro deverá manter:

- Baixo acoplamento.
- Alta coesão.
- Responsabilidades bem definidas.
- Reutilização de código.
- Evolução incremental.

Sempre que uma decisão contrariar esses princípios, ela deverá ser reavaliada.

---

# 13. Convenções do Projeto

O projeto adota as seguintes convenções.

Estrutura modular.

Separação entre interface e lógica.

Código orientado à manutenção.

Documentação como parte do desenvolvimento.

Arquitetura evolutiva.

---

# 14. Objetivo de Longo Prazo

O objetivo deste guia é garantir que o Financeiro Pro continue evoluindo sem perder qualidade.

Cada nova funcionalidade deve tornar o sistema melhor do que era anteriormente.

Qualidade deve sempre ter prioridade sobre velocidade de implementação.

---

# 15. Considerações Finais

O Development Guide representa o padrão oficial de desenvolvimento do Financeiro Pro.

Mais do que um conjunto de regras, este documento define a cultura técnica do projeto.

Todo desenvolvimento futuro deverá respeitar os princípios aqui estabelecidos, garantindo que o software permaneça simples, consistente, escalável e preparado para evoluir ao longo dos próximos anos.
