# Sprint 12.4 — Auditoria Final de Segurança e Documentação

**Data:** 08 de dezembro de 2026
**Status:** auditoria concluída; ajustes documentais e de proteção local preparados para revisão no PR.
**Base auditada:** `main` no commit 74615e0303957b46a353ce7b08f2daa91debeba2.

## 1. Objetivo e escopo

Revisar a higiene de secrets, os limites entre ambientes, o cliente Supabase, as permissões SQL versionadas, o workflow de CI, o tratamento de logs e a consistência da documentação.

A revisão do repositório e dos arquivos versionados foi feita sem conectar à produção e sem executar comandos de escrita no Supabase. O estado remoto descrito abaixo usa o último snapshot read-only já registrado em `docs/DEMO_E_TESTES.md` e `docs/SPRINT_11_ESTABILIZACAO_SEGURANCA.md`, consultado em 07/12/2026. Não representa uma nova consulta ao banco nesta etapa.

## 2. Controles confirmados no repositório

### 2.1 Secrets e versionamento

- O repositório GitHub é público.
- `.streamlit/secrets.toml` está explicitamente ignorado pelo Git e não aparece entre os arquivos rastreados.
- A consulta ao histórico Git para `.streamlit/secrets.toml` e `.env` não encontrou commits desses caminhos.
- Não há arquivos `.env*` no diretório do projeto no momento da auditoria.
- A varredura estática por padrões comuns de chaves, tokens JWT e chaves privadas não identificou credenciais literais nos arquivos versionados. As correspondências encontradas em `supabase/config.toml` são declarações de configuração local com referências a variáveis de ambiente, não valores de credenciais.
- O `.gitignore` foi ampliado para ignorar `.env` e `.env.*`, preservando explicitamente arquivos de exemplo (`.env.example` e `.env.*.example`).

A varredura utilizada é uma verificação estática por padrões conhecidos, não uma garantia criptográfica nem substituto de um scanner dedicado de secrets. Os executáveis `gitleaks` e `trufflehog` não estavam disponíveis no PATH do ambiente auditado.

### 2.2 Seleção de ambiente e credenciais Supabase

O `services/supabase_client.py` mantém três ambientes explícitos:

- `production`: usa secrets do servidor Streamlit e exige `SUPABASE_SERVICE_ROLE_KEY`; não aceita fallback para chave `anon`.
- `demo`: exige credenciais próprias e rejeita o mesmo host configurado para produção.
- `local`: não consulta `st.secrets`; exige variáveis próprias e restringe a URL a HTTP em loopback na porta `54321`.

O script `scripts/run_local.sh` valida as variáveis locais e força `FINANCEIRO_PRO_ENV=local` no processo iniciado. Para desenvolvimento, esse script é o caminho suportado.

**Risco operacional mantido:** o cliente usa `production` como valor padrão quando `FINANCEIRO_PRO_ENV` não está definida. Executar `streamlit run app.py` diretamente no ambiente local pode, portanto, conectar ao projeto configurado nos secrets locais. Não alterar esse padrão nesta auditoria porque a variável do deploy não foi inspecionada e a mudança poderia interromper a hospedagem. Confirmar explicitamente `FINANCEIRO_PRO_ENV=production` no Streamlit Cloud.

### 2.3 Modelo de acesso e permissões do banco

- O backend usa `service_role`; o app ainda não implementa Supabase Auth nem isolamento por usuário/tenant.
- As migrations finais versionadas habilitam `RLS` nas tabelas financeiras, revogam privilégios de `PUBLIC`, `anon` e `authenticated` e concedem somente os privilégios necessários a `service_role`.
- As RPCs sensíveis revogam `EXECUTE` dos papéis públicos e concedem a execução ao `service_role`. As funções `SECURITY DEFINER` revisadas qualificam objetos e usam `search_path` vazio.
- A migration de recorrências inicialmente concedeu privilégios aos papéis `anon`/`authenticated`; a migration posterior `20261128143203_restrict_data_api_access.sql` revoga esses privilégios no estado final da sequência.

**Limite essencial:** `RLS` não isola usuários do backend autenticado com `service_role`. Essa chave é privilegiada e deve permanecer exclusivamente no servidor. A privacidade dos dados depende também da barreira de acesso da aplicação hospedada.

### 2.4 Hospedagem e confirmação manual de acesso

O usuário confirmou manualmente que a aplicação hospedada está restrita e que uma sessão em janela anônima exige login. Essa confirmação foi registrada no Roadmap e em `docs/DEMO_E_TESTES.md`.

A configuração de compartilhamento do Streamlit Cloud não é exposta pelo catálogo do Supabase nem pelo repositório; portanto, não foi possível inspecioná-la diretamente nesta auditoria. A checagem manual deve ser repetida sempre que as permissões de compartilhamento forem alteradas.

### 2.5 GitHub Actions

O workflow `.github/workflows/ci.yml` apresenta:

- `permissions: contents: read`;
- `persist-credentials: false` no checkout;
- nenhuma injeção de secrets de produção;
- suíte PostgreSQL executada em ambiente efêmero isolado da rede;
- execução de `pip check`, Ruff, `compileall` e testes.

A execução push associada ao merge commit `74615e0` terminou com sucesso no run #7: https://github.com/Mataragi/Meu_financeiro/actions/runs/47974604895. Todas as etapas do job foram concluídas com sucesso.

### 2.6 Logs

`services/logging_config.py` evita duplicação de handlers e registra falhas sem incluir `str(erro)` nem conteúdo de respostas externas. A revisão não encontrou chamadas ativas de `logger.exception`, `traceback.print_exc` ou `print()` nos módulos de aplicação auditados. A regra documentada de não registrar tokens, payloads, valores financeiros ou dados pessoais permanece vigente.

## 3. Pendências e riscos que permanecem

1. **Configuração de deploy:** confirmar diretamente no Streamlit Cloud que `FINANCEIRO_PRO_ENV=production` está definido e que os secrets apontam para o projeto correto. Os valores secretos não devem ser copiados para o chat, logs ou repositório.
2. **Baseline de migrations:** a última consulta read-only documentada encontrou o baseline `20260801000000_initial_schema.sql` ausente do histórico remoto de produção. Não executar `supabase db push` até reconciliar o histórico com `migration repair`, revisar o plano e confirmar o projeto de destino.
3. **Projeto demo:** permanece `INACTIVE` no último snapshot conhecido. Não reativar sem decisão explícita sobre necessidade e custo.
4. **Identidade e isolamento:** a aplicação continua sendo um backend de usuário único, protegido pela barreira da hospedagem. Compartilhamento público, múltiplos usuários ou dados por tenant exigem uma iniciativa própria de autenticação e autorização; não devem ser resolvidos apenas alterando políticas `RLS`.
5. **Verificação da hospedagem:** a allow-list foi confirmada manualmente pelo usuário, mas não é um controle que o CI consiga provar. Revalidar o acesso anônimo após qualquer mudança nas configurações do app.
6. **Scanner de secrets:** a varredura foi baseada em padrões simples. A adoção futura de um scanner dedicado no CI pode ampliar a cobertura, mas não foi adicionada dependência nesta Sprint.

O arquivo `supabase/config.toml` é configuração do ambiente local do Supabase CLI. Seus valores locais de rede não devem ser interpretados como evidência da configuração de rede do projeto Supabase hospedado.

## 4. Alterações desta auditoria

- `.gitignore`: passa a ignorar `.env` e `.env.*`, preservando templates de exemplo.
- `docs/DEMO_E_TESTES.md`: registra a confirmação manual do acesso restrito na hospedagem e a limitação de verificabilidade.
- `docs/05_ROADMAP.md`: atualiza o estado da homologação, a data e as pendências reais.
- `docs/SPRINT_11_ESTABILIZACAO_SEGURANCA.md`: atualiza a homologação manual da allow-list e registra a aprovação hospedada do CI.
- `docs/SPRINT_12_3_TESTES_FLUXOS_FINANCEIROS.md`: remove a frase obsoleta que indicava integração do PR #5 ainda pendente.
- `docs/08_DEVELOPMENT_GUIDE.md`, `README.md` e `docs/07_CHANGELOG.md`: alinham as orientações e apontam para esta auditoria.

## 5. Validação e limites

- Nenhum secret foi exibido ou alterado.
- Nenhuma migration foi aplicada, reparada ou enviada.
- Nenhuma leitura ou escrita nova foi executada no Supabase remoto nesta etapa.
- Nenhum dado financeiro foi consultado ou alterado.
- CI do commit-base `74615e0`: aprovado no GitHub Actions, run #7.
- As alterações desta auditoria devem passar pelas verificações locais e pelo CI do PR antes da integração.

## 6. Conclusão

A revisão do código e das permissões SQL versionadas não identificou credenciais literais rastreadas nem uma concessão final de acesso direto aos papéis públicos nas tabelas auditadas. O acesso privado da hospedagem foi confirmado manualmente pelo usuário.

A Sprint 12.4 fica **concluída no escopo do repositório e da documentação**, com duas pendências externas que continuam bloqueando uma homologação operacional integral: a confirmação independente das variáveis do deploy e a reconciliação do baseline de migrations de produção. Nenhuma dessas pendências deve ser resolvida por tentativa de `db push` ou alteração de secrets sem revisão e autorização explícitas.
