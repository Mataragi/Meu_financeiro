# Sprint 11 — Estabilização e Segurança Operacional

**Status:** implementação local concluída; homologação de hospedagem e publicação pendentes.
**Data:** 07 de dezembro de 2026
**Escopo:** esteira automatizada, validação real das RPCs, alinhamento do histórico de migrations e consolidação documental.
**Produção:** somente consultas read-only; nenhuma migration ou escrita executada.

## 1. Entregas realizadas

- Workflow `.github/workflows/ci.yml` para push em `main`, pull requests e execução manual, com permissões `contents: read`.
- Python 3.14 na CI, Ruff, compilação e suíte completa com PostgreSQL efêmero.
- `requirements-dev.txt` com Ruff `0.17.6`; SDK Supabase fixado em `2.31.0`, versão instalada e usada na validação.
- `scripts/run_local.sh` força o ambiente `local` e exige credenciais do Supabase em loopback, reduzindo o risco de executar o app local conectado à produção.
- Configuração Ruff inicial limitada a `E4`, `E7`, `E9` e `F`, priorizando erros de importação, sintaxe e nomes indefinidos sem impor refatoração de estilo no legado.
- Remoção de código inalcançável, imports/variáveis não utilizados e captura genérica de exceção em `utils/formatacao.py`.
- Migration local renomeada para `20261202160424_add_atomic_recurrence_deletion.sql`, alinhando o timestamp registrado na produção. O SQL da RPC e seus privilégios foram comparados com o catálogo remoto.
- Testes PostgreSQL adicionados para exclusão de recorrência, desvinculação sem perda de transações, rejeição de ID inexistente, rollback em falha e restrição de `EXECUTE` a `service_role`.
- Roadmap, Decisions Log, Architecture, Development Guide, README e documentação de ambientes atualizados.

## 2. Verificação remota somente de leitura

- Produção `biwvxjxmvandzptgudlo`: `ACTIVE_HEALTHY`.
- Demo `rikafinyvhivkilnsyxf`: `INACTIVE`; não foi reativada.
- RLS habilitado nas cinco tabelas públicas verificadas. Nenhuma policy pública encontrada. Privilégios diretos de tabela observados somente para `service_role`, sem grants para `anon` ou `authenticated`.
- `public.excluir_recorrencia(bigint)` existe em produção, usa `SECURITY DEFINER`, `search_path` vazio e `EXECUTE` somente para `service_role`.
- O histórico remoto registra `20261202160424` para a migration de exclusão atômica; o arquivo local agora usa o mesmo timestamp.
- O baseline `20260801000000_initial_schema.sql` continua ausente do histórico remoto de produção. Não executar `db push` antes de reconciliar o baseline com `migration repair` e revisar o plano.

## 3. Testes locais

Validação final executada após todas as alterações:

- Ruff 0.17.6: **aprovado**, sem violações nas pastas verificadas.
- `compileall`: **aprovado**.
- `pip check`: **nenhuma dependência quebrada**.
- `git diff --check`: **aprovado**.
- Suíte completa com `FINANCEIRO_PRO_TEST_POSTGRES=1`: **569 aprovados**, incluindo 16 testes PostgreSQL de integração.

Os testes PostgreSQL usam container efêmero `--network=none`, removido ao final. Nenhum teste usa o Supabase remoto. O workflow foi validado pelos mesmos comandos localmente; sua primeira execução hospedada depende de publicar os arquivos no GitHub.

## 4. Pendências que exigem acesso externo ou decisão

1. Conferir no Streamlit Cloud se a aplicação está restrita por allow-list/controle de acesso. O backend utiliza `service_role` e o app não possui Supabase Auth; a configuração da hospedagem não é verificável pelo banco.
2. Confirmar no ambiente de deploy a variável `FINANCEIRO_PRO_ENV=production`. O código mantém o padrão `production` quando ausente para não quebrar o app; não alterar esse contrato antes de confirmar a configuração da hospedagem.
3. O projeto demo está pausado (`INACTIVE`). Reativação não foi tentada, pois pode gerar cobrança e não é necessária para as alterações locais.
4. Reconciliar o baseline ausente na história de migrations de produção antes de qualquer `db push`.
5. Publicar as alterações no GitHub e observar a primeira execução real do workflow.
6. Executar homologação visual manual da Sprint 10 e dos fluxos principais na versão hospedada.

## 5. Fora do escopo

- Nenhuma alteração de schema, migration remota, policy ou dado financeiro.
- Nenhuma alteração no controle de autenticação da aplicação antes de confirmar a configuração atual do Streamlit Cloud.
- Nenhuma reativação do projeto Supabase demo.
- Nenhuma refatoração ampla de Services ou Components.
