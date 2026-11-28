# Sprint 07 — Confiabilidade de Backup e Restauração

**Data:** 28 de novembro de 2026  
**Status:** Implementação concluída; validação automatizada executada.  
**Escopo:** geração, leitura, validação, normalização, integridade e restauração dos backups CSV de transações.

---

## 1. Achados da auditoria

1. A leitura anterior inferia tipos automaticamente, podendo transformar descrições numéricas, valores vazios e campos inteiros opcionais.
2. A normalização convertia ausência em valor nulo somente para parte dos campos. Colunas opcionais como vencimento, parcela atual, total de parcelas, categoria e grupo de parcelamento podiam chegar ao PostgreSQL como valores incompatíveis.
3. O arquivo não tinha versão, identidade própria, contagem declarada nem verificação de integridade; uma truncagem ou mistura de arquivos podia passar pela leitura inicial.
4. O normalizador rejeitava formas de pagamento históricas que já existem nos dados, embora sejam valores textuais válidos no schema.
5. A UI apresentava uma prévia simples, mas não validava todo o lote antes de habilitar a restauração e não tratava de forma clara falhas inesperadas.

## 2. Contrato de exportação versão 1

O novo CSV UTF-8 inclui:

- Versão do contrato.
- UUID exclusivo da exportação.
- Quantidade total de registros esperada.
- Checksum SHA-256 do conteúdo canônico, excluindo a própria coluna de checksum.
- Todas as colunas conhecidas de transações cobertas pelo contrato explícito.

A exportação falha de forma explícita se faltar uma coluna esperada, surgir uma coluna de banco sem cobertura do contrato ou houver IDs ausentes/duplicados. Isso obriga uma revisão do formato quando o schema evoluir.

O checksum e a contagem detectam alterações acidentais, truncagem e mistura de backups. O checksum não é assinatura digital nem autenticação criptográfica da origem.

## 3. Compatibilidade de leitura

- Novos arquivos versão 1 exigem todos os campos do contrato e metadados de integridade consistentes.
- Arquivos legados sem versão continuam aceitos se usarem somente colunas conhecidas e contiverem os campos obrigatórios.
- Colunas desconhecidas, duplicadas, ausentes ou linhas com número incorreto de valores são rejeitadas.
- A leitura usa o parser CSV da biblioteca padrão, aceita UTF-8 e UTF-8 com BOM e preserva valores textuais sem inferência de tipos.
- Campos opcionais vazios são convertidos para valores nulos; campos inteiros são validados sem aceitar frações, NaN ou booleanos.
- Tipos, status, competência, descrição, valor e datas são validados antes da persistência.
- Aliases conhecidos de forma de pagamento são normalizados. Formas históricas textuais não reconhecidas são preservadas literalmente para não inviabilizar a restauração de dados legados.

## 4. Contrato de restauração e limites

- A UI valida o lote inteiro e apresenta uma prévia antes de habilitar a ação.
- A restauração continua delegada à RPC PostgreSQL atômica, que exige a tabela transacoes vazia, bloqueia a tabela e insere o lote em uma única transação.
- Falha em qualquer registro causa rollback integral.
- IDs e datas de criação são recriados pelo banco.
- Identificadores de recorrência e competência da ocorrência são descartados porque as regras de recorrência não fazem parte deste backup. As ocorrências voltam como lançamentos históricos independentes.
- Grupos de parcelamento e demais campos financeiros cobertos pelo contrato são preservados.
- O arquivo continua contendo somente transações. Não é backup integral de dívidas informais, regras de recorrência ou saldo inicial.
- A leitura paginada usa o histórico completo do Repository, sem cache da camada de apresentação. Como as páginas são obtidas em chamadas separadas, a exportação não representa uma snapshot transacional única caso haja alterações simultâneas durante a geração.

## 5. Auditoria de compatibilidade dos dados atuais

Foi executada consulta somente de leitura no banco de produção, sem selecionar descrições ou valores individuais. O acervo continha 885 transações. Os campos obrigatórios, tipos, status, competências, valores e vencimentos passaram pelos critérios auditados.

Foram identificadas 10 transações com formas de pagamento históricas fora do catálogo atual: Transferência, Débito automático, PIX Automático e Rendimento. O normalizador passou a preservá-las como texto. Também foram identificados pagamentos legados sem data de liquidação; o fluxo histórico continua preservando esses estados sem inventar datas.

Nenhum dado do banco foi alterado durante a auditoria.

## 6. Testes adicionados/executados

- Round-trip CSV: exportar e validar o mesmo arquivo.
- Descrições numéricas, UTF-8, vírgulas, acentuação e linhas com campos opcionais vazios.
- Compatibilidade com CSV legado sem versão.
- Rejeição de versão desconhecida, colunas desconhecidas, cabeçalhos duplicados, linhas incompletas e campos inteiros fracionários.
- Detecção de adulteração, truncagem, divergência de contagem e IDs duplicados.
- Preservação de formas de pagamento históricas não reconhecidas pelo catálogo atual.
- Integração PostgreSQL da RPC com payload normalizado do CSV, incluindo colunas integer e valores monetários textuais.
- Testes existentes de atomicidade, tabela ocupada, rollback e concorrência da RPC.

## 7. Segurança e implantação

- Nenhuma migration nova é necessária nesta etapa; a assinatura da RPC existente permanece inalterada.
- Nenhuma escrita ou restauração foi executada em produção ou no projeto demo.
- A validação SQL foi realizada em container PostgreSQL descartável, separado do Supabase local já em execução.
- A restauração permanece restrita à tabela vazia e à execução via papel service_role.
- Não houve commit, push ou deploy.
