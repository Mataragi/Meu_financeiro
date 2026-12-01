#!/usr/bin/env python3
"""Valida ou importa uma réplica anonimizada no Supabase LOCAL.

Por padrão executa somente verificações read-only e gera um plano (dry-run).
A substituição dos dados exige explicitamente --confirm-local-import.
Nunca usa a API Data REST, secrets.toml, projeto demo ou credenciais remotas.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REPLICA_DIR = ROOT / ".local" / "replicas"
CONTAINER = "supabase_db_financeiro-pro"
DATABASE = "postgres"
TABLES = (
    "recorrencias",
    "transacoes",
    "dividas_informais",
    "configuracao_disponibilidade",
)
DELETE_ORDER = (
    "transacoes",
    "recorrencias",
    "dividas_informais",
    "configuracao_disponibilidade",
)
INSERT_ORDER = (
    "recorrencias",
    "transacoes",
    "dividas_informais",
    "configuracao_disponibilidade",
)
IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]*$")


class ImportErrorSeguro(RuntimeError):
    pass


def _executar_psql(sql: str, *, read_only: bool) -> str:
    """Executa psql somente dentro do container local fixo."""
    if not read_only:
        raise ImportErrorSeguro("Consultas de inspeção devem ser somente leitura.")
    sql = "SET default_transaction_read_only = on;\n" + sql
    comando = [
        "docker", "exec", "-i", CONTAINER,
        "psql", "-X", "-v", "ON_ERROR_STOP=1", "-U", "postgres",
        "-d", DATABASE, "-qAt", "-c", sql,
    ]
    try:
        resultado = subprocess.run(
            comando, input=None, text=True, capture_output=True, check=False,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ImportErrorSeguro(
            f"Não foi possível executar psql no container local ({type(exc).__name__})."
        ) from None
    if resultado.returncode != 0:
        # Não propagar SQLSTATE detalhado, parâmetros ou valores do pacote.
        raise ImportErrorSeguro(
            f"PostgreSQL recusou a operação (código {resultado.returncode})."
        )
    if resultado.stderr.strip():
        # NOTICE/WARNING não são ignorados silenciosamente.
        avisos = [linha for linha in resultado.stderr.splitlines() if linha.strip()]
        if avisos:
            raise ImportErrorSeguro("PostgreSQL retornou aviso; operação interrompida.")
    return resultado.stdout.strip()


def _executar_sql_transacional(sql: str) -> None:
    """Envia SQL por stdin para manter todo o DML em uma única transação."""
    comando = [
        "docker", "exec", "-i", CONTAINER,
        "psql", "-X", "-v", "ON_ERROR_STOP=1", "-U", "postgres",
        "-d", DATABASE, "-q",
    ]
    try:
        resultado = subprocess.run(
            comando, input=sql, text=True, capture_output=True, check=False,
            timeout=180,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ImportErrorSeguro(
            f"Falha ao executar transação no banco local ({type(exc).__name__})."
        ) from None
    if resultado.returncode != 0:
        raise ImportErrorSeguro(
            "Importação falhou. A transação foi abortada; confira o banco antes de tentar novamente."
        )
    if resultado.stderr.strip():
        raise ImportErrorSeguro("PostgreSQL retornou aviso durante a importação.")


def _localizar_pacote(argumento: str | None) -> Path:
    if argumento:
        caminho = Path(argumento).expanduser().resolve()
        if not caminho.is_file() or caminho.suffix != ".gz":
            raise ImportErrorSeguro("Pacote informado não existe ou não é .gz.")
        # Pacotes devem permanecer dentro de .local/replicas.
        try:
            caminho.relative_to(REPLICA_DIR.resolve())
        except ValueError:
            raise ImportErrorSeguro("Por segurança, o pacote deve estar em .local/replicas/.") from None
        return caminho
    candidatos = sorted(REPLICA_DIR.glob("financeiro_pro_replica_*.json.gz"))
    if not candidatos:
        raise ImportErrorSeguro("Nenhum pacote encontrado em .local/replicas/.")
    return candidatos[-1]


def _ler_e_validar_pacote(caminho: Path) -> tuple[dict[str, Any], str]:
    try:
        with gzip.open(caminho, "rt", encoding="utf-8") as arquivo:
            pacote = json.load(arquivo)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ImportErrorSeguro(f"Pacote gzip/JSON inválido ({type(exc).__name__}).") from None
    if not isinstance(pacote, dict) or set(pacote) != {"payload", "sha256"}:
        raise ImportErrorSeguro("Formato externo do pacote inválido.")
    payload = pacote["payload"]
    if not isinstance(payload, dict):
        raise ImportErrorSeguro("Payload ausente ou inválido.")
    canonico = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
    ).encode("utf-8")
    checksum = hashlib.sha256(canonico).hexdigest()
    if not isinstance(pacote["sha256"], str) or checksum != pacote["sha256"]:
        raise ImportErrorSeguro("Checksum SHA-256 não confere. Pacote rejeitado.")
    if payload.get("format") != "financeiro-pro-replica" or payload.get("format_version") != 1:
        raise ImportErrorSeguro("Versão ou formato de réplica não suportado.")
    if payload.get("source") != "production" or payload.get("anonymized") is not True:
        raise ImportErrorSeguro("O pacote não está marcado como réplica anonimizada de produção.")
    tabelas = payload.get("tables")
    contagens = payload.get("counts")
    if not isinstance(tabelas, dict) or set(tabelas) != set(TABLES):
        raise ImportErrorSeguro("Conjunto de tabelas do pacote não corresponde ao contrato.")
    if not isinstance(contagens, dict):
        raise ImportErrorSeguro("Contagens ausentes no pacote.")
    for tabela in TABLES:
        linhas = tabelas[tabela]
        if not isinstance(linhas, list) or contagens.get(tabela) != len(linhas):
            raise ImportErrorSeguro(f"Contagem inválida na tabela {tabela}.")
        vistos: set[Any] = set()
        for linha in linhas:
            if not isinstance(linha, dict):
                raise ImportErrorSeguro(f"Registro inválido na tabela {tabela}.")
            if "id" in linha:
                if linha["id"] in vistos:
                    raise ImportErrorSeguro(f"IDs duplicados na tabela {tabela}.")
                vistos.add(linha["id"])
    ids_recorrencias = {r.get("id") for r in tabelas["recorrencias"]}
    for transacao in tabelas["transacoes"]:
        recorrencia_id = transacao.get("recorrencia_id")
        competencia = transacao.get("competencia_ocorrencia")
        if (recorrencia_id is None) != (competencia is None):
            raise ImportErrorSeguro("Paridade recorrencia_id/competencia_ocorrencia inválida.")
        if recorrencia_id is not None and recorrencia_id not in ids_recorrencias:
            raise ImportErrorSeguro("Há transação apontando para recorrência inexistente.")
    return payload, checksum


def _inspecionar_destino() -> dict[str, Any]:
    sql = """SELECT json_build_object(
      'database', current_database(),
      'server_port', current_setting('port')::integer,
      'user', current_user,
      'tables', (
        SELECT json_object_agg(c.table_name, c.columns)
        FROM (
          SELECT table_name, json_agg(json_build_object(
            'name', column_name,
            'nullable', is_nullable = 'YES',
            'default', column_default,
            'identity', is_identity = 'YES',
            'generated', is_generated <> 'NEVER'
          ) ORDER BY ordinal_position) AS columns
          FROM information_schema.columns
          WHERE table_schema = 'public'
            AND table_name = ANY(ARRAY['recorrencias','transacoes','dividas_informais','configuracao_disponibilidade'])
          GROUP BY table_name
        ) c
      ),
      'foreign_keys', (
        SELECT json_agg(json_build_object('table', tc.table_name, 'constraint', tc.constraint_name))
        FROM information_schema.table_constraints tc
        WHERE tc.constraint_type = 'FOREIGN KEY'
          AND tc.table_schema = 'public'
          AND tc.table_name = 'transacoes'
      )
    )::text;"""
    bruto = _executar_psql(sql, read_only=True)
    try:
        info = json.loads(bruto)
    except json.JSONDecodeError:
        raise ImportErrorSeguro("Não foi possível interpretar a inspeção do banco local.") from None
    if info.get("database") != DATABASE or info.get("server_port") != 5432:
        raise ImportErrorSeguro("Destino não corresponde ao PostgreSQL local esperado.")
    if info.get("user") != "postgres":
        raise ImportErrorSeguro("Usuário do banco local inesperado.")
    if set((info.get("tables") or {}).keys()) != set(TABLES):
        raise ImportErrorSeguro("As quatro tabelas esperadas não estão presentes no schema public.")
    chaves = {item.get("constraint") for item in (info.get("foreign_keys") or [])}
    if "transacoes_recorrencia_fk" not in chaves:
        raise ImportErrorSeguro("A chave estrangeira transacoes_recorrencia_fk não foi encontrada.")
    return info


def _validar_schema(payload: dict[str, Any], info: dict[str, Any]) -> dict[str, list[str]]:
    colunas_insert: dict[str, list[str]] = {}
    for tabela in TABLES:
        metadados = info["tables"][tabela]
        catalogo = {c["name"]: c for c in metadados}
        registros = payload["tables"][tabela]
        chaves_pacote: set[str] = set()
        for registro in registros:
            chaves_pacote.update(registro.keys())
        desconhecidas = chaves_pacote - set(catalogo)
        if desconhecidas:
            raise ImportErrorSeguro(f"Pacote contém colunas desconhecidas em {tabela}.")
        # Colunas geradas são calculadas pelo PostgreSQL e não podem ser inseridas.
        if any(catalogo[c]["generated"] for c in chaves_pacote):
            raise ImportErrorSeguro(f"Pacote tenta fornecer coluna gerada em {tabela}.")
        obrigatorias = {
            nome for nome, meta in catalogo.items()
            if not meta["nullable"] and meta["default"] is None and not meta["identity"]
            and not meta["generated"]
        }
        if registros and not obrigatorias.issubset(chaves_pacote):
            raise ImportErrorSeguro(f"Pacote omite coluna obrigatória em {tabela}.")
        # Usa todas as colunas presentes no contrato da tabela, estáveis e validadas.
        colunas = sorted(chaves_pacote)
        if registros and "id" not in colunas:
            raise ImportErrorSeguro(f"A chave primária id está ausente em {tabela}.")
        for coluna in colunas:
            if not IDENTIFIER.fullmatch(coluna):
                raise ImportErrorSeguro("Nome de coluna inválido no pacote.")
        colunas_insert[tabela] = colunas
    return colunas_insert


def _sql_literal(texto: str) -> str:
    return "'" + texto.replace("'", "''") + "'"


def _montar_sql(payload: dict[str, Any], colunas: dict[str, list[str]]) -> str:
    partes = ["BEGIN;", "SET LOCAL lock_timeout = '5s';", "SET LOCAL statement_timeout = '120s';"]
    # Primeiro remove as linhas filhas, depois os pais. Nenhum schema é alterado.
    for tabela in DELETE_ORDER:
        partes.append(f"DELETE FROM public.{tabela};")
    for tabela in INSERT_ORDER:
        registros = payload["tables"][tabela]
        if not registros:
            continue
        nomes = colunas[tabela]
        if not nomes:
            raise ImportErrorSeguro(f"Não há colunas para inserir em {tabela}.")
        colunas_sql = ", ".join(f'"{nome}"' for nome in nomes)
        json_linhas = json.dumps(registros, ensure_ascii=False, separators=(",", ":"), default=str)
        fonte = f"jsonb_populate_recordset(NULL::public.{tabela}, {_sql_literal(json_linhas)}::jsonb)"
        partes.append(
            f"INSERT INTO public.{tabela} ({colunas_sql}) SELECT {colunas_sql} FROM {fonte};"
        )
    for tabela in ("transacoes", "recorrencias", "dividas_informais"):
        partes.append(
            "SELECT setval(pg_get_serial_sequence("
            + _sql_literal(f"public.{tabela}") + ", 'id'), "
            + f"COALESCE((SELECT MAX(id) FROM public.{tabela}), 1), "
            + f"EXISTS (SELECT 1 FROM public.{tabela}));"
        )
    # Confere as contagens ainda dentro da transação. Qualquer divergência
    # aborta tudo antes do COMMIT, preservando o estado anterior.
    verificacoes = []
    for tabela in TABLES:
        esperado = int(payload["counts"][tabela])
        verificacoes.append(
            f"IF (SELECT count(*) FROM public.{tabela}) <> {esperado} "
            f"THEN RAISE EXCEPTION 'Replica count assertion failed: {tabela}'; END IF;"
        )
    partes.append("DO $$ BEGIN " + " ".join(verificacoes) + " END $$;")
    partes.append("COMMIT;")
    return "\n".join(partes) + "\n"


def _contagens_destino() -> dict[str, int]:
    sql = "SELECT json_build_object(" + ",".join(
        f"'{t}', (SELECT count(*) FROM public.{t})" for t in TABLES
    ) + ")::text;"
    try:
        return json.loads(_executar_psql(sql, read_only=True))
    except json.JSONDecodeError:
        raise ImportErrorSeguro("Não foi possível ler as contagens locais.") from None


def executar(caminho_arg: str | None, confirmar: bool) -> None:
    caminho = _localizar_pacote(caminho_arg)
    payload, checksum = _ler_e_validar_pacote(caminho)
    info = _inspecionar_destino()
    colunas = _validar_schema(payload, info)
    contagens_atuais = _contagens_destino()
    sql = _montar_sql(payload, colunas)

    print("DRY-RUN: pacote e destino validados. Nenhum comando de escrita foi enviado ao PostgreSQL.")
    print(f"Pacote: {caminho.relative_to(ROOT)}")
    print(f"SHA-256: {checksum}")
    print(f"Destino fixo: container={CONTAINER}, database={DATABASE}, porta interna=5432")
    print("Contagens atuais -> previstas:")
    for tabela in TABLES:
        print(f"  {tabela}: {contagens_atuais[tabela]} -> {payload['counts'][tabela]}")
    print("Operações planejadas: DELETE/INSERT transacionais e ajuste de 3 sequences.")
    print("Ordem de remoção: " + " -> ".join(DELETE_ORDER))
    print("Ordem de inserção: " + " -> ".join(INSERT_ORDER))
    if not confirmar:
        print("Nenhuma alteração realizada. Para importar futuramente, será necessária autorização explícita e a flag --confirm-local-import.")
        return

    # Revalida imediatamente antes de enviar o DML; a autorização não vem do dry-run.
    info_final = _inspecionar_destino()
    _validar_schema(payload, info_final)
    _executar_sql_transacional(sql)
    depois = _contagens_destino()
    esperadas = payload["counts"]
    if any(depois[t] != esperadas[t] for t in TABLES):
        raise ImportErrorSeguro("Contagens pós-importação divergentes; interrompido para inspeção.")
    print("Importação local concluída e contagens conferidas.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Valida ou importa réplica anonimizada no Supabase local.")
    parser.add_argument("--package", help="Caminho de pacote dentro de .local/replicas/.")
    parser.add_argument(
        "--confirm-local-import", action="store_true",
        help="Executa substituição transacional no banco local. Exige autorização explícita prévia.",
    )
    args = parser.parse_args()
    try:
        executar(args.package, args.confirm_local_import)
    except ImportErrorSeguro as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"ERRO inesperado ({type(exc).__name__}).", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
