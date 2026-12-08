# Ambiente de desenvolvimento, testes e demonstração

## Ambientes

| Ambiente | Banco | Finalidade | Dados |
|---|---|---|---|
| Produção | `Mataragi's Project` (`biwvxjxmvandzptgudlo`) | Uso real | Dados financeiros pessoais |
| Demo / homologação | `financeiro-pro-demo` (`rikafinyvhivkilnsyxf`) | Validar fluxos e apresentar o app | Somente dados sintéticos |
| Testes locais | PostgreSQL/Supabase local efêmero + mocks | Testes automatizados e integração | Fixtures descartáveis |

A aplicação usa o backend Streamlit com `service_role`. Não há Supabase Auth
nem isolamento por usuário/tenant no modelo atual. Portanto, as chaves
`service_role` devem existir somente no servidor, nunca em navegador,
repositório, logs ou arquivos versionados.

## Configuração local do Streamlit

1. Preserve o arquivo `.streamlit/secrets.toml` existente. Não o substitua.
2. Abra o Dashboard do projeto demo:
   https://supabase.com/dashboard/project/rikafinyvhivkilnsyxf
3. Em Project Settings / API Keys, copie a chave de servidor compatível com
   `service_role` do projeto demo.
4. Adicione ao arquivo local `.streamlit/secrets.toml` o bloco abaixo,
   mantendo intactas as chaves de produção que já estão no nível raiz:

```toml
[demo]
SUPABASE_URL = "https://rikafinyvhivkilnsyxf.supabase.co"
SUPABASE_SERVICE_ROLE_KEY = "COLE_A_CHAVE_SERVICE_ROLE_DO_PROJETO_DEMO"
```

O arquivo `.streamlit/secrets.demo.toml.example` contém o mesmo formato.
Nunca substitua `SUPABASE_SERVICE_ROLE_KEY` por uma chave `anon` ou
publishable. Nunca versione `.streamlit/secrets.toml`.

O código rejeita ambientes desconhecidos, não faz fallback de demo para
produção e também rejeita uma URL demo igual à URL configurada para
produção. Reinicie o processo do Streamlit ao trocar o ambiente, pois o
cliente Supabase é cacheado por processo.

## Inicialização do app demo

No WSL, na raiz do projeto:

```bash
./scripts/run_demo.sh
```

O script define `FINANCEIRO_PRO_ENV=demo` apenas para o processo iniciado.
Para executar manualmente:

```bash
FINANCEIRO_PRO_ENV=demo .venv/bin/streamlit run app.py
```

Não defina a variável globalmente no shell de uso diário. A produção continua
sendo o padrão quando `FINANCEIRO_PRO_ENV` não está definida.

## Banco de dados e migrations

O schema é reconstruído em ordem sequencial:

1. `20260801000000_initial_schema.sql`: tabelas legadas `transacoes`,
   `usuarios` e `dividas_informais`.
2. `20260907030401_add_transaction_payment_and_date_fields.sql`: metadados
   de pagamento e data da transação.
3. `20261004000000_add_recurrencias_foundation.sql`: regras recorrentes,
   vínculo e chave de idempotência das ocorrências.
4. `20261114182454_add_financial_position_foundation.sql`: data efetiva de
   liquidação e configuração de disponibilidade.
5. `20261114182518_atomic_batch_liquidation.sql`: RPC transacional para
   liquidação em lote.
6. `20261128143203_restrict_data_api_access.sql`: RLS e privilégios finais,
   limitando o acesso da Data API ao backend `service_role`.
7. `20261128143239_enforce_credit_invoice_settlement.sql`: instala a RPC especializada para pagamento da fatura e restauração segura do backup.
8. `20261128143504_restrict_rls_auto_enable_execution.sql`: restringe a execução direta da função auxiliar de RLS.
9. `20261202160424_add_atomic_recurrence_deletion.sql`: instala a RPC `excluir_recorrencia(bigint)`, que desvincula as ocorrências materializadas e remove a regra na mesma transação, preservando os dados financeiros das transações.

A migration de exclusão atômica está versionada localmente com o timestamp
`20261202160424`, igual ao histórico remoto de produção. A definição da RPC e
seus privilégios foram conferidos por leitura. Antes de qualquer publicação,
continue verificando o histórico do ambiente de destino. Em produção, não
execute `db push` enquanto o baseline ainda não estiver reconciliado no histórico
remoto. A implantação no projeto demo deve seguir o script protegido abaixo.

No ambiente local, `auto_expose_new_tables = false` evita conceder privilégios
automaticamente a tabelas novas. Em qualquer migration futura no schema
`public`, mantenha o padrão explícito: habilite RLS, revogue os papéis
`anon`/`authenticated`/`public` e conceda somente o necessário a
`service_role`.

A primeira migration é um baseline para instalações novas. Ela foi reconstruída
a partir do catálogo do banco atual, sem copiar linhas. Não aplique esse
baseline sobre um banco existente: ele cria as tabelas-base. A sequência
completa é destinada a banco vazio, como o novo projeto demo e o ambiente local.
No projeto de produção já existente, o baseline 20260801000000 não está no histórico remoto. Não execute `supabase db push` nesse projeto até reconciliar essa versão no histórico com `migration repair`. As migrations incrementais de 2026-11-28 e a migration de exclusão atômica `20261202160424` foram conferidas no histórico remoto em 07/12/2026. Qualquer migration posterior deverá ser confirmada antes de publicação.


## Snapshot remoto de segurança (07/12/2026)

Verificação feita por consultas somente de leitura, sem alterar schema ou dados:

- `Mataragi's Project` (`biwvxjxmvandzptgudlo`): `ACTIVE_HEALTHY`.
- `financeiro-pro-demo` (`rikafinyvhivkilnsyxf`): `INACTIVE` (pausado); histórico remoto não foi consultado e o projeto não foi reativado.
- As tabelas públicas `transacoes`, `recorrencias`, `dividas_informais`, `configuracao_disponibilidade` e `usuarios` estão com RLS habilitado. Não foram encontradas policies públicas; os privilégios diretos de tabela verificados estão concedidos a `service_role`, sem grants para `anon` ou `authenticated`.
- A função `public.excluir_recorrencia(bigint)` existe, usa `SECURITY DEFINER` com `search_path` vazio e permite `EXECUTE` somente a `service_role`.
- O histórico de produção inclui a versão `20261202160424` para `add_atomic_recurrence_deletion`. O baseline local `20260801000000_initial_schema.sql` não consta no histórico remoto e permanece exclusivo de instalações novas; não executar `db push` em produção até reconciliar esse baseline.
- O acesso privado/allow-list da aplicação hospedada no Streamlit Cloud não é exposto pelo catálogo do banco. Em confirmação manual posterior, o usuário informou que a aplicação está restrita e que uma sessão em janela anônima exige login. Essa validação é operacional, não reproduzível pelo repositório/CI, e deve ser repetida após qualquer mudança de compartilhamento. Como o backend utiliza `service_role` e não há Supabase Auth no app, a aplicação não deve ficar publicamente acessível sem essa barreira na hospedagem.

O `supabase migration list --remote` executado pelo WSL não conseguiu abrir conexão PostgreSQL por limitação IPv6 da rede. O histórico acima foi confirmado por consulta read-only à tabela `supabase_migrations.schema_migrations` através da integração Supabase.

### Desenvolvimento local

Requer Docker em execução e Supabase CLI 3.2.0 ou compatível. Para instalar
a versão fixada pelo projeto no WSL:

```bash
./scripts/install_supabase_cli.sh
export PATH="$HOME/.local/bin:$PATH"
supabase --version
```

Depois:

```bash
supabase start
supabase db reset
supabase status
```

`db reset` recria o banco local, aplica todas as migrations e executa
`supabase/seed.sql`. Ele é destrutivo para o banco local. Não use comandos
de reset contra projetos remotos.

### Executar a aplicação contra o Supabase local

O cliente da aplicação possui três ambientes explícitos: `production`, `demo`
e `local`. O padrão é `production`. O modo `local` não consulta
`.streamlit/secrets.toml` nem reutiliza credenciais remotas; exige as variáveis
abaixo e rejeita qualquer host fora de loopback na porta `54321`.

Após `supabase start`, consulte `supabase status -o env` e configure a chave
`SERVICE_ROLE_KEY` emitida pelo Supabase local:

```bash
export FINANCEIRO_PRO_LOCAL_SUPABASE_URL=http://127.0.0.1:54321
export FINANCEIRO_PRO_LOCAL_SUPABASE_KEY="COLE_A_SERVICE_ROLE_KEY_LOCAL"
./scripts/run_local.sh
```

O script valida que as credenciais locais foram informadas e força
`FINANCEIRO_PRO_ENV=local` somente no processo iniciado. O cliente também
valida que a URL aponta para loopback na porta 54321 e não consulta secrets
remotos nesse modo. Não utilize a chave `anon` no lugar da chave de serviço
local. Reinicie o Streamlit ao trocar ambiente ou credenciais.

**Atenção:** `streamlit run app.py` executado diretamente ainda usa
`production` como padrão quando `FINANCEIRO_PRO_ENV` não está definida. Para
desenvolvimento local, prefira sempre `./scripts/run_local.sh`. No Streamlit
Cloud, configure explicitamente `FINANCEIRO_PRO_ENV=production` antes de mudar
o padrão do código em uma sprint futura.

### Réplica local anonimizada da produção

Os scripts de réplica são separados do backup CSV funcional da aplicação:

- `scripts/replicar_producao_local.py` consulta somente por `SELECT` as tabelas
  `recorrencias`, `transacoes`, `dividas_informais` e
  `configuracao_disponibilidade`, em páginas de 500 registros. Exige a flag
  `--confirm-production-read`, valida que a URL é HTTPS e diferente do projeto
  demo e não possui rotinas de escrita remota.
- Antes de gravar o pacote, substitui textos livres de descrições, pessoas e
  observações por rótulos estáveis. Mantém IDs, valores, datas, categorias,
  status e relações para preservar a estrutura dos testes. O pacote comprimido
  recebe SHA-256 e é salvo em `.local/replicas/`, diretório local ignorado pelo
  Git, com permissões restritas quando suportadas pelo sistema.
- `scripts/importar_replica_local.py` nunca usa secrets ou Data API remotos.
  O destino é fixo no container PostgreSQL local `supabase_db_financeiro-pro`.
  Sem confirmação, executa somente inspeções read-only e apresenta um dry-run.
  A flag `--confirm-local-import` autoriza a substituição transacional dos dados
  locais por DELETE/INSERT, com validação de schema, vínculos e contagens.

Comandos:

```bash
.venv/bin/python scripts/replicar_producao_local.py --confirm-production-read
.venv/bin/python scripts/importar_replica_local.py
# Somente após revisar o dry-run e autorizar a substituição do banco local:
.venv/bin/python scripts/importar_replica_local.py --confirm-local-import
```

O pacote exportado ainda contém dados financeiros estruturados (valores,
datas, IDs e padrões de movimentação), mesmo com os textos livres anonimizados.
Trate-o como informação confidencial, mantenha-o em `.local/replicas/` e não
o envie para repositórios, serviços públicos ou projetos compartilhados.
A importação é destrutiva para o banco **local** e nunca deve ser apontada para
produção ou demo. Não execute a flag de confirmação sem autorização explícita.

### Implantação remota no projeto demo

Entre no CLI com sua própria conta Supabase e execute o script protegido:

```bash
supabase login
./scripts/deploy_demo.sh
```

O script fixa o destino no ref `rikafinyvhivkilnsyxf`, pede que você digite
o ref completo, mostra o dry-run das migrations e exige uma segunda
confirmação explícita antes de gravar. A opção `--include-seed` aplica
também `supabase/seed.sql` depois das migrations. Ele não aceita um projeto
diferente como destino.

O CLI pode solicitar autenticação ou a senha do banco. Não coloque esses
segredos em arquivos versionados nem os envie em mensagens. O uso de
`--yes` ocorre somente depois das confirmações interativas do script.

Não faça `db push` contra produção como parte da configuração demo. O
baseline `20260801000000` ainda não existe na história de migrations da
produção, mesmo que as tabelas equivalentes já existam. Antes de qualquer
futura implantação de migrations em produção, será necessário reconciliar a
história do baseline com o estado remoto, revisar o plano e aprovar a operação.

## Dados de demonstração

`supabase/seed.sql` cria dados fictícios e repetíveis para:
- receitas e despesas pagas e pendentes;
- compras parceladas em competências adjacentes;
- uma regra recorrente e sua ocorrência no mês atual;
- dívidas informais fictícias;
- saldo inicial fictício.

Os IDs do seed são reservados e as sequências são avançadas depois da carga.
O seed usa upsert por IDs fixos para que seja reaplicável. Ele não importa,
consulta nem copia dados da produção.

**Proteção operacional:** o seed é destinado somente a banco local vazio ou
ao projeto demo `rikafinyvhivkilnsyxf`. Nunca o execute em produção. O
comentário de segurança dentro do SQL é um lembrete, não uma barreira
criptográfica; confira o projeto de destino antes de executar qualquer carga.

## Testes

Suíte normal:

```bash
.venv/bin/python -m pytest -q
```

Integração PostgreSQL efêmera para a RPC:

```bash
FINANCEIRO_PRO_TEST_POSTGRES=1 .venv/bin/python -m pytest -q tests/test_liquidacao_postgres_integration.py
```

Esses testes não precisam da URL nem das chaves Supabase. Para validar o
ambiente Supabase local completo, execute `supabase db reset` e confira
tabelas, função RPC, privilégios e dados do seed no `supabase status` /
Studio local.

## Checklist antes de apresentar

- [ ] O ref no Dashboard é `rikafinyvhivkilnsyxf`.
- [ ] A chave no bloco `[demo]` pertence ao projeto demo.
- [ ] A URL demo é diferente da URL de produção.
- [ ] `FINANCEIRO_PRO_ENV=demo` foi definido no processo do Streamlit.
- [ ] As tabelas e a RPC estão presentes.
- [ ] O app abre e permite criar, editar, liquidar e excluir registros fictícios.
- [ ] A sincronização de recorrências materializa no máximo uma ocorrência
      para cada par (recorrencia_id, competencia_ocorrencia).
- [ ] Nenhum dado pessoal/financeiro real foi importado para o demo.
