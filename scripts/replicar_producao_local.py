#!/usr/bin/env python3
"""Exporta uma réplica anonimizada da produção para uso local.

Este script executa exclusivamente SELECT na produção. Não possui rotinas de
INSERT, UPDATE, DELETE, RPC ou restauração. A importação local será tratada
em uma etapa separada, após revisão do pacote.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
    import tomli as tomllib

from supabase import create_client


ROOT = Path(__file__).resolve().parents[1]
SECRETS_PATH = ROOT / ".streamlit" / "secrets.toml"
OUTPUT_DIR = ROOT / ".local" / "replicas"
PAGE_SIZE = 500
TABLES = (
    "recorrencias",
    "transacoes",
    "dividas_informais",
    "configuracao_disponibilidade",
)
ANON_FIELDS = {
    "recorrencias": {"descricao": "Recorrência"},
    "transacoes": {"descricao": "Lançamento"},
    "dividas_informais": {
        "pessoa": "Pessoa",
        "descricao": "Dívida",
        "observacao": "Observação",
    },
}


class ExportError(RuntimeError):
    """Falha segura na preparação ou exportação da réplica."""


def _ler_configuracao_producao() -> tuple[str, str]:
    if not SECRETS_PATH.is_file():
        raise ExportError("Arquivo .streamlit/secrets.toml não encontrado.")

    try:
        with SECRETS_PATH.open("rb") as arquivo:
            secrets = tomllib.load(arquivo)
    except Exception as exc:
        raise ExportError("Não foi possível ler a configuração de secrets.") from exc

    url = str(secrets.get("SUPABASE_URL", "")).strip()
    chave = str(secrets.get("SUPABASE_SERVICE_ROLE_KEY", "")).strip()
    if not url or not chave:
        raise ExportError("SUPABASE_URL ou chave de serviço ausente nos secrets.")

    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").casefold()
    except ValueError as exc:
        raise ExportError("URL de produção inválida.") from exc

    if (
        parsed.scheme != "https"
        or not host
        or host in {"localhost", "127.0.0.1", "::1"}
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ExportError("A URL configurada não passou na validação de produção.")

    demo = secrets.get("demo", {})
    demo_url = str(demo.get("SUPABASE_URL", "")).strip() if isinstance(demo, dict) else ""
    if demo_url:
        try:
            demo_host = (urlsplit(demo_url).hostname or "").casefold()
        except ValueError as exc:
            raise ExportError("URL de demo inválida nos secrets.") from exc
        if demo_host and demo_host == host:
            raise ExportError("Produção e demo apontam para o mesmo host. Exportação bloqueada.")

    return url, chave


def _buscar_tabela(cliente, nome: str) -> list[dict]:
    registros: list[dict] = []
    inicio = 0
    while True:
        resposta = (
            cliente.table(nome)
            .select("*")
            .order("id")
            .range(inicio, inicio + PAGE_SIZE - 1)
            .execute()
        )
        pagina = resposta.data or []
        registros.extend(pagina)
        if len(pagina) < PAGE_SIZE:
            break
        inicio += PAGE_SIZE
    return registros


def _anonimizar(tabelas: dict[str, list[dict]]) -> None:
    """Substitui texto livre por rótulos estáveis, sem alterar relações/IDs."""
    for tabela, campos in ANON_FIELDS.items():
        mapas: dict[str, dict[str, str]] = {
            campo: {} for campo in campos
        }
        for registro in tabelas.get(tabela, []):
            for campo, rotulo in campos.items():
                original = registro.get(campo)
                if not isinstance(original, str) or not original.strip():
                    continue
                mapa = mapas[campo]
                if original not in mapa:
                    mapa[original] = f"{rotulo} {len(mapa) + 1:05d}"
                registro[campo] = mapa[original]


def _json_canonico(dados: dict) -> bytes:
    return json.dumps(
        dados,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")


def exportar(confirmado: bool) -> Path:
    if not confirmado:
        raise ExportError("Confirmação ausente. Use --confirm-production-read.")

    url, chave = _ler_configuracao_producao()
    cliente = create_client(url, chave)

    tabelas: dict[str, list[dict]] = {}
    for nome in TABLES:
        try:
            tabelas[nome] = _buscar_tabela(cliente, nome)
        except Exception as exc:
            # Não propaga mensagens do SDK, que podem conter detalhes do serviço.
            raise ExportError(
                f"Falha ao consultar a tabela '{nome}' ({type(exc).__name__}). "
                "Nenhum pacote foi finalizado."
            ) from None

    _anonimizar(tabelas)
    contagens = {nome: len(linhas) for nome, linhas in tabelas.items()}
    conteudo = {
        "format": "financeiro-pro-replica",
        "format_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "production",
        "anonymized": True,
        "tables": tabelas,
        "counts": contagens,
    }
    checksum = hashlib.sha256(_json_canonico(conteudo)).hexdigest()
    pacote = {"payload": conteudo, "sha256": checksum}
    bytes_pacote = _json_canonico(pacote)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(OUTPUT_DIR, 0o700)
    except OSError:
        pass

    carimbo = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    destino = OUTPUT_DIR / f"financeiro_pro_replica_{carimbo}.json.gz"
    temporario = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=OUTPUT_DIR, prefix=".replica-", delete=False
        ) as arquivo:
            temporario = Path(arquivo.name)
            try:
                os.chmod(temporario, 0o600)
            except OSError:
                pass
            with gzip.GzipFile(fileobj=arquivo, mode="wb", mtime=0) as compactador:
                compactador.write(bytes_pacote)
        os.replace(temporario, destino)
        try:
            os.chmod(destino, 0o600)
        except OSError:
            pass
    finally:
        if temporario and temporario.exists():
            temporario.unlink()

    print("Exportação concluída. Nenhum dado pessoal em texto livre foi preservado.")
    print(f"Pacote local: {destino.relative_to(ROOT)}")
    print("Contagens por tabela:")
    for nome, quantidade in contagens.items():
        print(f"  {nome}: {quantidade}")
    print(f"SHA-256 do conteúdo: {checksum}")
    return destino


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Exporta dados de produção anonimizados para réplica local."
    )
    parser.add_argument(
        "--confirm-production-read",
        action="store_true",
        help="Autoriza consultas SELECT somente leitura na produção.",
    )
    args = parser.parse_args()
    try:
        exportar(args.confirm_production_read)
    except ExportError as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(
            f"ERRO inesperado ({type(exc).__name__}). Nenhum detalhe sensível foi exibido.",
            file=sys.stderr,
        )
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
