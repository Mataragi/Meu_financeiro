import csv
import hashlib
import hmac
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import io
import math
from uuid import UUID, uuid4

from services import database
from services.cache import cache_data, invalidar_cache
from services.performance import medir_execucao
from utils.forma_pagamento import normalizar_forma_pagamento
from utils.liquidacao import (
    normalizar_data_liquidacao,
    validar_nova_liquidacao,
    validar_status_liquidacao,
)
from utils.status import (
    STATUS_PAGO,
    STATUS_PENDENTE,
    normalizar_status,
    normalizar_status_para_persistencia,
)
from utils.tipo_transacao import (
    TIPO_DESPESA,
    normalizar_tipo,
    normalizar_tipos_dataframe,
)


BACKUP_FORMAT_VERSION = "1"
BACKUP_COLUNAS_EXPORTACAO = (
    "id",
    "criado_em",
    "mes",
    "descricao",
    "valor",
    "tipo",
    "status",
    "ano",
    "categoria",
    "parcela_atual",
    "total_parcelas",
    "grupo_parcelamento",
    "vencimento",
    "forma_pagamento",
    "data_transacao",
    "data_liquidacao",
    "recorrencia_id",
    "competencia_ocorrencia",
)
BACKUP_COLUNAS_CONTROLE = (
    "backup_format_version",
    "backup_id",
    "backup_record_count",
    "backup_sha256",
)
BACKUP_COLUNAS_PERMITIDAS = frozenset(
    {*BACKUP_COLUNAS_CONTROLE, *BACKUP_COLUNAS_EXPORTACAO}
)
BACKUP_CAMPOS_OBRIGATORIOS = frozenset(
    {"ano", "mes", "descricao", "valor", "tipo", "status"}
)
BACKUP_CAMPOS_OPCIONAIS = frozenset(
    {
        "id", "criado_em", "categoria", "parcela_atual", "total_parcelas",
        "grupo_parcelamento", "vencimento", "forma_pagamento",
        "data_transacao", "data_liquidacao", "recorrencia_id",
        "competencia_ocorrencia",
    }
)

MESES_ORDEM = [
    "JANEIRO", "FEVEREIRO", "MARÇO", "ABRIL", "MAIO", "JUNHO",
    "JULHO", "AGOSTO", "SETEMBRO", "OUTUBRO", "NOVEMBRO", "DEZEMBRO",
]

CAMPOS_PERMITIDOS_DURANTE_LIQUIDACAO = frozenset({
    "descricao",
    "categoria",
    "forma_pagamento",
    "vencimento",
    "data_transacao",
})


def normalizar_data_transacao(valor):
    if valor is None or valor == "":
        return None

    if isinstance(valor, datetime):
        return valor.date().isoformat()

    if isinstance(valor, date):
        return valor.isoformat()

    if isinstance(valor, str):
        try:
            return date.fromisoformat(valor.strip()).isoformat()
        except ValueError as exc:
            raise ValueError("Data da transação inválida.") from exc

    raise ValueError("Data da transação inválida.")


def calcular_competencia_credito(data_transacao):
    """Calcula mês e ano da fatura a partir da data real da compra."""
    data_normalizada = normalizar_data_transacao(data_transacao)
    if data_normalizada is None:
        raise ValueError("Data da transação é necessária para calcular a competência do Crédito.")

    data = date.fromisoformat(data_normalizada)
    incremento = 0 if data.day <= 4 else 1
    return calcular_mes_ano_parcela(
        MESES_ORDEM[data.month - 1],
        data.year,
        incremento,
    )


def normalizar_dados_transacao(dados):
    normalizados = dict(dados)

    if "tipo" in normalizados:
        normalizados["tipo"] = normalizar_tipo(normalizados["tipo"])

    if "status" in normalizados:
        normalizados["status"] = normalizar_status_para_persistencia(
            normalizados["status"]
        )

    if "forma_pagamento" in normalizados and normalizados["forma_pagamento"] is not None:
        normalizados["forma_pagamento"] = normalizar_forma_pagamento(
            normalizados["forma_pagamento"]
        )

    if "data_transacao" in normalizados:
        normalizados["data_transacao"] = normalizar_data_transacao(
            normalizados["data_transacao"]
        )

    if "data_liquidacao" in normalizados:
        normalizados["data_liquidacao"] = normalizar_data_liquidacao(
            normalizados["data_liquidacao"]
        )

    if "status" in normalizados and "data_liquidacao" in normalizados:
        validar_status_liquidacao(
            normalizados["status"], normalizados["data_liquidacao"]
        )

    return normalizados


def _validar_valor_transacao(valor):
    if valor is None:
        return
    if isinstance(valor, bool):
        raise ValueError("Valor da transação inválido.")
    try:
        numero = Decimal(str(valor))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Valor da transação inválido.") from exc
    if not numero.is_finite() or numero < 0:
        raise ValueError("Valor da transação deve ser finito e não negativo.")


def normalizar_novo_lancamento(dados, *, recalcular_competencia_credito=False):
    """Aplica as invariantes comuns a qualquer nova transação.

    Compras no Crédito começam pendentes e, quando a data real da compra
    está disponível, sua competência é derivada dela. A restauração de
    backups históricos não usa esta função para preservar o legado.
    """
    normalizados = normalizar_dados_transacao(dados)

    if "valor" in normalizados:
        _validar_valor_transacao(normalizados["valor"])

    if normalizados.get("forma_pagamento") == "Crédito":
        if normalizados.get("tipo") != TIPO_DESPESA:
            raise ValueError(
                "A forma de pagamento Crédito só pode ser utilizada em Despesas."
            )

        if normalizados.get("data_liquidacao") is not None:
            raise ValueError(
                "Compras no Crédito devem permanecer pendentes até a baixa da fatura."
            )

        normalizados["status"] = STATUS_PENDENTE
        data_transacao = normalizados.get("data_transacao")
        if (
            recalcular_competencia_credito
            and data_transacao is not None
            and {"mes", "ano"}.issubset(normalizados)
        ):
            mes, ano = calcular_competencia_credito(data_transacao)
            normalizados["mes"] = mes
            normalizados["ano"] = ano

    if "status" in normalizados:
        data_liquidacao = validar_nova_liquidacao(
            normalizados["status"],
            normalizados.get("data_liquidacao"),
        )
        if (
            normalizados["status"] == STATUS_PAGO
            and normalizados.get("valor") is None
        ):
            raise ValueError("Transações sem valor não podem ser criadas como pagas.")
        if data_liquidacao is not None:
            normalizados["data_liquidacao"] = data_liquidacao
        else:
            normalizados.pop("data_liquidacao", None)

    return normalizados


def normalizar_transacoes_dataframe(df):
    df = normalizar_tipos_dataframe(df)
    if "status" in df.columns:
        df["status"] = df["status"].map(normalizar_status)

    return df


@medir_execucao("dados.carregar_competencia_cache_ou_banco")
@cache_data(ttl=30)
def carregar_dados(mes, ano=None):
    return normalizar_transacoes_dataframe(database.carregar_dados(mes, ano))


@medir_execucao("dados.carregar_historico_cache_ou_banco")
@cache_data(ttl=30)
def carregar_historico_completo():
    """Retorna todo o histórico, paginado no repositório Supabase."""
    return normalizar_transacoes_dataframe(database.carregar_historico_completo())


def _invalidar_caches_transacoes():
    invalidar_cache(carregar_dados)
    invalidar_cache(carregar_historico_completo)


def inserir_dados(dados, *, recalcular_competencia_credito=True):
    if dados:
        # Normalize the full batch before the repository receives any write.
        # Specialized flows may preserve a competence they already calculated
        # (installments, cloning and duplication).
        dados_normalizados = [
            normalizar_novo_lancamento(
                dado,
                recalcular_competencia_credito=recalcular_competencia_credito,
            )
            for dado in dados
        ]
        database.inserir_dados(dados_normalizados)
        _invalidar_caches_transacoes()


def restaurar_backup_historico(dados):
    """Restaura um backup validado sem transformar pagamentos legados.

    Este é deliberadamente um fluxo separado de ``inserir_dados``: registros
    pagos de backups anteriores à coluna ``data_liquidacao`` continuam pagos
    e sem uma data inventada. Novos lançamentos permanecem sujeitos ao
    contrato estrito de liquidação.
    """
    if not isinstance(dados, list) or not dados:
        raise ValueError("O backup deve conter ao menos um registro.")

    restaurados = [_normalizar_registro_backup(registro) for registro in dados]

    # O Repository executa a verificação de tabela vazia, o lock e o INSERT
    # em uma única transação PostgreSQL, protegendo também contra submissões
    # concorrentes do mesmo ou de outro backup.
    quantidade = database.restaurar_backup_transacoes(restaurados)
    if quantidade != len(restaurados):
        raise ValueError(
            "A restauração não foi concluída integralmente pelo banco de dados."
        )
    _invalidar_caches_transacoes()
    return quantidade


def _serializar_linhas_backup(cabecalhos, registros):
    """Serializa linhas de forma determinística para checksum e exportação."""
    saida = io.StringIO(newline="")
    escritor = csv.DictWriter(
        saida,
        fieldnames=list(cabecalhos),
        lineterminator="\n",
        extrasaction="ignore",
    )
    escritor.writeheader()
    escritor.writerows(registros)
    return saida.getvalue()


def _valor_csv_backup(valor):
    if _valor_ausente_backup(valor):
        return ""
    if hasattr(valor, "item"):
        valor = valor.item()
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    return str(valor)


def ler_backup_csv(conteudo):
    """Lê o CSV sem inferência automática de tipos e verifica sua integridade.

    Arquivos legados sem metadados de controle são aceitos. Os backups novos
    incluem versão, identificador, quantidade esperada e SHA-256 do conteúdo.
    """
    if isinstance(conteudo, str):
        texto = conteudo
    elif isinstance(conteudo, (bytes, bytearray)):
        try:
            texto = bytes(conteudo).decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("O backup deve estar codificado em UTF-8.") from exc
    else:
        raise ValueError("Arquivo de backup inválido.")

    if not texto.strip():
        raise ValueError("O arquivo de backup está vazio.")

    try:
        leitor = csv.DictReader(
            io.StringIO(texto, newline=""),
            restkey="__colunas_extras__",
            restval=None,
            strict=True,
        )
        cabecalhos = leitor.fieldnames
        if not cabecalhos:
            raise ValueError("O backup não possui cabeçalho.")
        if any(not str(campo).strip() for campo in cabecalhos):
            raise ValueError("O backup contém coluna sem identificação.")
        if len(cabecalhos) != len(set(cabecalhos)):
            raise ValueError("O backup contém nomes de colunas duplicados.")

        desconhecidas = set(cabecalhos) - BACKUP_COLUNAS_PERMITIDAS
        if desconhecidas:
            raise ValueError(
                "O backup contém colunas não reconhecidas: "
                + ", ".join(sorted(desconhecidas))
                + "."
            )

        ausentes = BACKUP_CAMPOS_OBRIGATORIOS - set(cabecalhos)
        if ausentes:
            raise ValueError(
                "Backup sem colunas obrigatórias: "
                + ", ".join(sorted(ausentes))
                + "."
            )

        versao_declarada = "backup_format_version" in cabecalhos
        registros = []
        for numero_linha, linha in enumerate(leitor, start=2):
            if linha.get("__colunas_extras__") is not None:
                raise ValueError(
                    f"A linha {numero_linha} contém mais valores que o cabeçalho."
                )
            if any(valor is None for valor in linha.values()):
                raise ValueError(
                    f"A linha {numero_linha} está incompleta em relação ao cabeçalho."
                )
            if versao_declarada:
                versao = linha.get("backup_format_version", "").strip()
                if versao != BACKUP_FORMAT_VERSION:
                    raise ValueError(
                        f"Versão de backup não suportada na linha {numero_linha}: {versao}."
                    )
            registros.append(linha)
    except csv.Error as exc:
        raise ValueError(f"CSV inválido ou corrompido: {exc}") from exc

    if not registros:
        raise ValueError("O backup não contém registros para restaurar.")

    # Os arquivos legados também carregavam a chave primária da origem.
    # Quando a coluna existe, impedimos IDs repetidos antes de descartar a chave.
    if not versao_declarada and "id" in cabecalhos:
        ids_legados = [linha["id"].strip() for linha in registros]
        if any(not identificador for identificador in ids_legados):
            raise ValueError("O backup legado contém identificador de transação vazio.")
        if len(ids_legados) != len(set(ids_legados)):
            raise ValueError("O backup legado contém identificadores de transação duplicados.")
        for identificador in ids_legados:
            _inteiro_backup(identificador, "id", obrigatorio=True, minimo=1)

    if versao_declarada:
        colunas_v1_ausentes = set(BACKUP_COLUNAS_EXPORTACAO) - set(cabecalhos)
        if colunas_v1_ausentes:
            raise ValueError(
                "Backup versão 1 sem colunas do contrato: "
                + ", ".join(sorted(colunas_v1_ausentes))
                + "."
            )
        metadados_ausentes = set(BACKUP_COLUNAS_CONTROLE) - set(cabecalhos)
        if metadados_ausentes:
            raise ValueError(
                "Backup versionado sem metadados de integridade: "
                + ", ".join(sorted(metadados_ausentes))
                + "."
            )

        backup_ids = {linha["backup_id"].strip() for linha in registros}
        quantidades = {linha["backup_record_count"].strip() for linha in registros}
        checksums = {linha["backup_sha256"].strip().lower() for linha in registros}
        if len(backup_ids) != 1 or not next(iter(backup_ids)):
            raise ValueError("O arquivo mistura identificadores de backups diferentes.")
        try:
            UUID(next(iter(backup_ids)))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Identificador do backup inválido.") from exc
        if len(quantidades) != 1:
            raise ValueError("O arquivo contém contagens de registros divergentes.")
        try:
            quantidade_declarada = int(next(iter(quantidades)))
        except (ValueError, TypeError) as exc:
            raise ValueError("Quantidade declarada no backup inválida.") from exc
        if quantidade_declarada != len(registros):
            raise ValueError(
                "Backup incompleto: a quantidade de registros não corresponde "
                "ao total declarado no arquivo."
            )
        if len(checksums) != 1 or len(next(iter(checksums))) != 64:
            raise ValueError("Checksum ausente ou divergente no backup.")

        ids_origem = [linha["id"].strip() for linha in registros]
        if any(not identificador for identificador in ids_origem):
            raise ValueError("O backup contém identificador de transação vazio.")
        if len(ids_origem) != len(set(ids_origem)):
            raise ValueError("O backup contém identificadores de transação duplicados.")
        for identificador in ids_origem:
            _inteiro_backup(identificador, "id", obrigatorio=True, minimo=1)

        colunas_checksum = [
            campo for campo in cabecalhos if campo != "backup_sha256"
        ]
        linhas_checksum = [
            {campo: linha[campo] for campo in colunas_checksum}
            for linha in registros
        ]
        checksum_calculado = hashlib.sha256(
            _serializar_linhas_backup(colunas_checksum, linhas_checksum).encode("utf-8")
        ).hexdigest()
        if not hmac.compare_digest(checksum_calculado, next(iter(checksums))):
            raise ValueError(
                "A integridade do backup não foi confirmada. O arquivo pode estar alterado ou corrompido."
            )

        for linha in registros:
            for campo in BACKUP_COLUNAS_CONTROLE:
                linha.pop(campo, None)

    return registros


def _valor_ausente_backup(valor):
    if valor is None:
        return True
    if isinstance(valor, str):
        return not valor.strip()
    if isinstance(valor, float):
        return math.isnan(valor)
    if isinstance(valor, Decimal):
        return valor.is_nan()
    if type(valor).__name__ == "NAType":
        return True

    # Trata também pandas.NaT, pandas.NA e sentinelas NumPy sem depender
    # de uma conversão para string que poderia virar "NaT" no CSV.
    try:
        diferente_de_si = valor != valor
        if isinstance(diferente_de_si, bool) or type(diferente_de_si).__name__ == "bool_":
            return bool(diferente_de_si)
    except (TypeError, ValueError):
        pass
    return False


def _inteiro_backup(valor, campo, *, obrigatorio=False, minimo=None, maximo=None):
    if _valor_ausente_backup(valor):
        if obrigatorio:
            raise ValueError(f"Campo {campo} ausente no backup.")
        return None
    if isinstance(valor, bool):
        raise ValueError(f"Campo {campo} inválido no backup.")
    try:
        numero = Decimal(str(valor).strip())
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"Campo {campo} inválido no backup.") from exc
    if not numero.is_finite() or numero != numero.to_integral_value():
        raise ValueError(f"Campo {campo} deve ser um número inteiro.")
    resultado = int(numero)
    if minimo is not None and resultado < minimo:
        raise ValueError(f"Campo {campo} fora do intervalo permitido.")
    if maximo is not None and resultado > maximo:
        raise ValueError(f"Campo {campo} fora do intervalo permitido.")
    return resultado


def _normalizar_registro_backup(registro):
    if not isinstance(registro, dict):
        raise ValueError("Registro de backup inválido.")

    campos_desconhecidos = set(registro) - BACKUP_COLUNAS_PERMITIDAS
    if campos_desconhecidos:
        raise ValueError(
            "Registro de backup contém campos não reconhecidos: "
            + ", ".join(sorted(campos_desconhecidos))
            + "."
        )

    ausentes = BACKUP_CAMPOS_OBRIGATORIOS - set(registro)
    if ausentes:
        raise ValueError("Backup sem campos obrigatórios: " + ", ".join(sorted(ausentes)))

    dados_origem = dict(registro)
    versao = dados_origem.pop("backup_format_version", None)
    if versao is not None and str(versao).strip() != BACKUP_FORMAT_VERSION:
        raise ValueError(f"Versão de backup não suportada: {versao}.")

    # Todos os campos opcionais vazios devem chegar ao PostgreSQL como NULL.
    # Isso evita NaN/strings vazias em colunas integer, date e text nullable.
    for campo in BACKUP_CAMPOS_OPCIONAIS:
        if campo in dados_origem and _valor_ausente_backup(dados_origem[campo]):
            dados_origem[campo] = None

    # Campos auxiliares da origem não são identidade do destino.
    dados_origem.pop("id", None)
    dados_origem.pop("criado_em", None)
    # Não há backup das regras de recorrência; as ocorrências tornam-se
    # lançamentos históricos independentes.
    dados_origem.pop("recorrencia_id", None)
    dados_origem.pop("competencia_ocorrencia", None)

    # A lista atual de formas de pagamento é mais restrita que o histórico
    # real. Na restauração, aliases conhecidos são canonicalizados, mas valores
    # históricos textuais desconhecidos são preservados sem inventar conversão.
    forma_pagamento_origem = dados_origem.pop("forma_pagamento", None)
    dados = normalizar_dados_transacao(dados_origem)
    if not _valor_ausente_backup(forma_pagamento_origem):
        if not isinstance(forma_pagamento_origem, str):
            raise ValueError("Forma de pagamento do backup inválida.")
        forma_original = forma_pagamento_origem.strip()
        try:
            dados["forma_pagamento"] = normalizar_forma_pagamento(forma_original)
        except ValueError:
            dados["forma_pagamento"] = forma_original

    dados["ano"] = _inteiro_backup(
        dados.get("ano"), "ano", obrigatorio=True, minimo=1, maximo=9999
    )
    dados["mes"] = str(dados["mes"]).strip().upper()
    if dados["mes"] not in MESES_ORDEM:
        raise ValueError("Mês do backup inválido.")
    if not isinstance(dados["descricao"], str) or not dados["descricao"].strip():
        raise ValueError("Descrição do backup inválida.")
    dados["descricao"] = dados["descricao"].strip()

    if isinstance(dados["valor"], bool):
        raise ValueError("Valor do backup inválido.")
    try:
        valor = Decimal(str(dados["valor"]).strip())
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Valor do backup inválido.") from exc
    if not valor.is_finite() or valor < 0:
        raise ValueError("Valor do backup inválido.")

    for campo in ("parcela_atual", "total_parcelas"):
        if campo in dados:
            dados[campo] = _inteiro_backup(
                dados[campo], campo, minimo=1
            )
    if "vencimento" in dados:
        dados["vencimento"] = _inteiro_backup(
            dados["vencimento"], "vencimento", minimo=1, maximo=31
        )

    # validar_status_liquidacao permite Pago sem data exclusivamente para
    # preservar registros legados. Pendente com data continua sendo inválido.
    if dados["status"] == STATUS_PAGO and not dados.get("data_liquidacao"):
        dados.pop("data_liquidacao", None)
    return dados


def validar_backup_csv(conteudo):
    """Retorna todos os registros do CSV normalizados, sem persistir dados."""
    registros = ler_backup_csv(conteudo)
    return [_normalizar_registro_backup(registro) for registro in registros]


def restaurar_backup_csv(conteudo):
    """Valida um CSV de backup e restaura o lote de forma atômica."""
    registros = validar_backup_csv(conteudo)
    return restaurar_backup_historico(registros)


def inserir_ocorrencia_recorrencia(dados):
    """Persiste uma transação vinculada a uma ocorrência idempotente."""
    if not isinstance(dados, dict):
        raise ValueError("Dados da ocorrência inválidos.")

    recorrencia_id = dados.get("recorrencia_id")
    competencia_ocorrencia = dados.get("competencia_ocorrencia")
    if recorrencia_id is None or competencia_ocorrencia is None:
        raise ValueError(
            "recorrencia_id e competencia_ocorrencia são obrigatórios."
        )

    if isinstance(recorrencia_id, bool):
        raise ValueError("recorrencia_id inválido.")

    try:
        recorrencia_id = int(recorrencia_id)
    except (TypeError, ValueError) as exc:
        raise ValueError("recorrencia_id inválido.") from exc

    competencia_normalizada = normalizar_data_transacao(competencia_ocorrencia)
    if competencia_normalizada is None:
        raise ValueError("competencia_ocorrencia inválida.")

    dados_normalizados = normalizar_novo_lancamento(
        dados, recalcular_competencia_credito=True
    )
    dados_normalizados["recorrencia_id"] = recorrencia_id
    dados_normalizados["competencia_ocorrencia"] = competencia_normalizada

    resposta = database.inserir_transacao_recorrencia(dados_normalizados)
    # O repositório usa ``ON CONFLICT DO NOTHING`` para manter a
    # materialização idempotente. Uma ocorrência já existente não modifica
    # dados e, portanto, não deve descartar os snapshots válidos da
    # competência e do histórico em todos os reruns completos.
    if getattr(resposta, "data", None):
        _invalidar_caches_transacoes()
    return resposta


def _valor_ausente(valor):
    if valor is None:
        return True

    try:
        return math.isnan(valor)
    except (TypeError, ValueError):
        return False


def _recorrencia_informada(registro):
    return isinstance(registro, dict) and not _valor_ausente(
        registro.get("recorrencia_id")
    )


def _carregar_transacoes_por_ids(ids):
    ids_validos = [id_registro for id_registro in ids if id_registro]
    if not ids_validos:
        return []
    return database.carregar_transacoes_por_ids(ids_validos)


def _validar_baixa(valor, status):
    if status == STATUS_PAGO and _valor_ausente(valor):
        raise ValueError("Transações sem valor não podem ser marcadas como pagas.")


def _validar_baixa_em_registros(registros):
    for registro in registros:
        _validar_baixa(registro.get("valor"), STATUS_PAGO)


def _normalizar_ids_liquidacao(ids):
    if not isinstance(ids, (list, tuple, set)):
        raise ValueError("Informe ao menos uma transação para liquidação.")

    ids_normalizados = []
    for id_registro in ids:
        if id_registro is None or isinstance(id_registro, bool):
            raise ValueError("Identificador de transação inválido.")
        if id_registro in ids_normalizados:
            raise ValueError("A lista de liquidação contém identificadores duplicados.")
        ids_normalizados.append(id_registro)
    if not ids_normalizados:
        raise ValueError("Informe ao menos uma transação para liquidação.")
    return ids_normalizados


def _validar_registros_para_liquidacao(registros, ids, permitir_credito=False):
    encontrados = {registro.get("id") for registro in registros}
    ausentes = [id_registro for id_registro in ids if id_registro not in encontrados]
    if ausentes:
        raise ValueError("Transação não encontrada para liquidação.")

    if not permitir_credito and any(
        _forma_pagamento_para_duplicacao(registro) == "Crédito"
        for registro in registros
    ):
        raise ValueError(
            "Compras no Crédito devem ser liquidadas pelo pagamento da fatura."
        )

    _validar_baixa_em_registros(registros)
    for registro in registros:
        status = normalizar_status(registro.get("status"))
        data_liquidacao = registro.get("data_liquidacao")
        validar_status_liquidacao(status, data_liquidacao)
        if status == STATUS_PAGO or data_liquidacao is not None:
            raise ValueError("A transação já foi liquidada.")


def _liquidar_transacoes(
    ids, data_liquidacao, dados_adicionais=None, *, permitir_credito=False
):
    """Liquida pendências existentes sem alterar sua competência.

    Esta é a única porta de escrita para uma nova baixa. A atualização no
    repositório possui pré-condições de estado para impedir que concorrência
    transforme uma segunda baixa em sucesso silencioso.
    """
    ids_normalizados = _normalizar_ids_liquidacao(ids)
    data_normalizada = validar_nova_liquidacao(STATUS_PAGO, data_liquidacao)
    adicionais = normalizar_dados_transacao(dados_adicionais or {})
    campos_nao_permitidos = set(adicionais) - CAMPOS_PERMITIDOS_DURANTE_LIQUIDACAO
    if campos_nao_permitidos:
        raise ValueError(
            "A liquidação contém campos não permitidos: "
            + ", ".join(sorted(campos_nao_permitidos))
        )

    registros = _carregar_transacoes_por_ids(ids_normalizados)
    _validar_registros_para_liquidacao(
        registros, ids_normalizados, permitir_credito=permitir_credito
    )
    atualizados = database.liquidar_transacoes(
        ids_normalizados,
        data_normalizada,
        adicionais,
        permitir_credito=permitir_credito,
    )
    if len(atualizados) != len(ids_normalizados):
        raise ValueError(
            "A liquidação não foi concluída: o estado da transação foi alterado."
        )
    _invalidar_caches_transacoes()
    return atualizados


def liquidar_transacoes(ids, data_liquidacao, dados_adicionais=None):
    """Liquida transações comuns; compras no Crédito exigem o fluxo da fatura."""
    return _liquidar_transacoes(ids, data_liquidacao, dados_adicionais)


def liquidar_fatura_cartao(ids, data_liquidacao):
    """Liquida integralmente as compras de cartão informadas, sem novo lançamento."""
    ids_normalizados = _normalizar_ids_liquidacao(ids)
    registros = _carregar_transacoes_por_ids(ids_normalizados)
    if len(registros) != len(ids_normalizados):
        raise ValueError("Transação não encontrada para liquidação.")
    if any(
        _forma_pagamento_para_duplicacao(registro) != "Crédito"
        for registro in registros
    ):
        raise ValueError("A fatura só pode conter compras realizadas no Crédito.")
    try:
        somente_despesas = all(
            normalizar_tipo(registro.get("tipo")) == TIPO_DESPESA
            for registro in registros
        )
    except ValueError:
        somente_despesas = False
    if not somente_despesas:
        raise ValueError("A fatura só pode conter despesas.")
    competencias = {(registro.get("ano"), registro.get("mes")) for registro in registros}
    if len(competencias) != 1:
        raise ValueError("A fatura deve conter compras de uma única competência.")
    return _liquidar_transacoes(
        ids_normalizados, data_liquidacao, permitir_credito=True
    )


def _validar_exclusao(registros):
    if any(_recorrencia_informada(registro) for registro in registros):
        raise ValueError(
            "Ocorrências recorrentes não podem ser excluídas manualmente."
        )


def _forma_pagamento_para_duplicacao(registro):
    forma_pagamento = registro.get("forma_pagamento")
    if forma_pagamento is None:
        return None

    try:
        return normalizar_forma_pagamento(forma_pagamento)
    except ValueError:
        # Registros anteriores à validação podem conter valores legados.
        # A cópia trata a forma incompatível como ausente sem tocar no original.
        return None


def _data_transacao_ausente(valor):
    if valor is None or valor == "":
        return True

    try:
        return bool(valor != valor)
    except (TypeError, ValueError):
        return False


def _normalizar_vencimento_para_duplicacao(valor):
    if _data_transacao_ausente(valor):
        return None

    if isinstance(valor, bool):
        raise ValueError("Vencimento inválido.")

    if isinstance(valor, str):
        valor = valor.strip()
        if not valor:
            return None

    try:
        numero = float(valor)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Vencimento inválido.") from exc

    if not math.isfinite(numero) or not numero.is_integer():
        raise ValueError("Vencimento inválido.")

    vencimento = int(numero)
    if not 1 <= vencimento <= 31:
        raise ValueError("Vencimento inválido.")

    return vencimento


def duplicar_registro(registro, destino_mes, destino_ano):
    if not registro:
        raise ValueError("Registro obrigatório para duplicação")

    if destino_mes not in MESES_ORDEM:
        raise ValueError(f"Mês inválido para duplicação: {destino_mes}")

    novo_registro = {
        "ano": int(destino_ano),
        "mes": destino_mes,
        "descricao": registro.get("descricao", ""),
        "valor": registro.get("valor", 0),
        "tipo": registro.get("tipo", "Despesa"),
        "status": STATUS_PENDENTE,
        "categoria": registro.get("categoria", "Sem categoria"),
        "vencimento": _normalizar_vencimento_para_duplicacao(
            registro.get("vencimento")
        ),
    }

    forma_pagamento = _forma_pagamento_para_duplicacao(registro)
    if forma_pagamento is not None:
        novo_registro["forma_pagamento"] = forma_pagamento

    # A cópia é uma nova obrigação futura. A data da compra original não é
    # evidência da data em que esta nova compra ocorrerá.
    valor_data_transacao = registro.get("data_transacao")
    if forma_pagamento != "Crédito" and not _data_transacao_ausente(valor_data_transacao):
        data_transacao = normalizar_data_transacao(valor_data_transacao)
        if data_transacao is not None:
            novo_registro["data_transacao"] = data_transacao

    inserir_dados([novo_registro], recalcular_competencia_credito=False)
    return novo_registro


def gerar_backup_transacoes():
    """Gera backup CSV versionado, completo e verificável."""
    historico = database.carregar_historico_completo()
    if historico.empty:
        return None

    ausentes = set(BACKUP_COLUNAS_EXPORTACAO) - set(historico.columns)
    inesperadas = set(historico.columns) - set(BACKUP_COLUNAS_EXPORTACAO)
    if inesperadas:
        raise RuntimeError(
            "Não foi possível gerar o backup: existem colunas novas sem contrato "
            "de exportação: " + ", ".join(sorted(inesperadas))
        )
    if ausentes:
        raise RuntimeError(
            "Não foi possível gerar o backup: o banco não retornou as colunas "
            "esperadas: " + ", ".join(sorted(ausentes))
        )

    if historico["id"].isna().any() or historico["id"].duplicated().any():
        raise RuntimeError(
            "Não foi possível gerar o backup: existem identificadores ausentes ou duplicados."
        )

    exportacao = historico.loc[:, list(BACKUP_COLUNAS_EXPORTACAO)]
    linhas = [
        {campo: _valor_csv_backup(valor) for campo, valor in registro.items()}
        for registro in exportacao.to_dict(orient="records")
    ]
    backup_id = str(uuid4())
    metadados = {
        "backup_format_version": BACKUP_FORMAT_VERSION,
        "backup_id": backup_id,
        "backup_record_count": str(len(linhas)),
    }
    colunas_checksum = [*BACKUP_COLUNAS_CONTROLE[:-1], *BACKUP_COLUNAS_EXPORTACAO]
    linhas_checksum = [dict(metadados, **linha) for linha in linhas]
    checksum = hashlib.sha256(
        _serializar_linhas_backup(colunas_checksum, linhas_checksum).encode("utf-8")
    ).hexdigest()

    colunas_finais = [*BACKUP_COLUNAS_CONTROLE, *BACKUP_COLUNAS_EXPORTACAO]
    linhas_finais = [
        dict(metadados, backup_sha256=checksum, **linha) for linha in linhas
    ]
    return _serializar_linhas_backup(colunas_finais, linhas_finais).encode("utf-8")


def calcular_mes_ano_parcela(mes_inicial, ano_inicial, incremento):
    if mes_inicial not in MESES_ORDEM:
        raise ValueError(f"Mês inválido para parcelamento: {mes_inicial}")

    indice_mes = MESES_ORDEM.index(mes_inicial)
    novo_indice_total = indice_mes + incremento

    novo_ano = int(ano_inicial) + (novo_indice_total // 12)
    novo_mes = MESES_ORDEM[novo_indice_total % 12]

    return novo_mes, novo_ano


def _calcular_valores_parcelas(valor_total, total_parcelas):
    """Divide em centavos, distribuindo os resíduos nas últimas parcelas."""
    if isinstance(total_parcelas, bool):
        raise ValueError("Quantidade de parcelas inválida.")

    try:
        quantidade = int(total_parcelas)
        valor_decimal = Decimal(str(valor_total)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    except (TypeError, ValueError, InvalidOperation) as exc:
        raise ValueError("Valor ou quantidade de parcelas inválidos.") from exc

    if quantidade < 1 or quantidade != total_parcelas:
        raise ValueError("Quantidade de parcelas deve ser um inteiro entre 1 e 60.")
    if quantidade > 60:
        raise ValueError("Quantidade de parcelas deve ser um inteiro entre 1 e 60.")
    if not valor_decimal.is_finite() or valor_decimal <= 0:
        raise ValueError("O valor total deve ser maior que zero.")

    total_centavos = int(valor_decimal * 100)
    if total_centavos < quantidade:
        raise ValueError("O valor não permite parcelas mínimas de R$ 0,01.")

    centavos_base, residuo = divmod(total_centavos, quantidade)
    valores_centavos = (
        [centavos_base] * (quantidade - residuo)
        + [centavos_base + 1] * residuo
    )
    return [centavos / 100 for centavos in valores_centavos]


def prever_parcelas(
    ano,
    mes,
    valor_total,
    total_parcelas,
    forma_pagamento=None,
    data_transacao=None,
):
    """Retorna a prévia exata que será usada pelo cadastro de parcelamentos."""
    valores = _calcular_valores_parcelas(valor_total, total_parcelas)
    forma_normalizada = (
        normalizar_forma_pagamento(forma_pagamento)
        if forma_pagamento is not None
        else None
    )
    data_normalizada = normalizar_data_transacao(data_transacao)

    if forma_normalizada == "Crédito" and data_normalizada is not None:
        mes_inicial, ano_inicial = calcular_competencia_credito(data_normalizada)
    else:
        mes_inicial = str(mes).strip().upper()
        ano_inicial = int(ano)
        if mes_inicial not in MESES_ORDEM:
            raise ValueError("Mês inválido para a competência do lançamento.")

    previsao = []
    for indice, valor in enumerate(valores):
        mes_parcela, ano_parcela = calcular_mes_ano_parcela(
            mes_inicial, ano_inicial, indice
        )
        previsao.append({
            "parcela_atual": indice + 1,
            "total_parcelas": len(valores),
            "mes": mes_parcela,
            "ano": ano_parcela,
            "valor": valor,
        })
    return previsao


def inserir_parcelado(
    ano,
    mes,
    descricao,
    valor_total,
    tipo,
    status,
    categoria,
    total_parcelas,
    vencimento=None,
    forma_pagamento=None,
    data_transacao=None,
    data_liquidacao=None,
):
    forma_normalizada = (
        normalizar_forma_pagamento(forma_pagamento)
        if forma_pagamento is not None
        else None
    )
    data_normalizada = normalizar_data_transacao(data_transacao)
    status_inicial = normalizar_status_para_persistencia(status)
    previsao = prever_parcelas(
        ano=ano,
        mes=mes,
        valor_total=valor_total,
        total_parcelas=total_parcelas,
        forma_pagamento=forma_normalizada,
        data_transacao=data_normalizada,
    )

    if forma_normalizada == "Crédito":
        status_inicial = STATUS_PENDENTE

    data_liquidacao_normalizada = validar_nova_liquidacao(
        status_inicial,
        data_liquidacao,
    )

    if len(previsao) == 1:
        parcela = previsao[0]
        registro = {
            "ano": parcela["ano"],
            "mes": parcela["mes"],
            "descricao": descricao,
            "valor": parcela["valor"],
            "tipo": tipo,
            "status": status_inicial,
            "categoria": categoria,
            "parcela_atual": 1,
            "total_parcelas": 1,
            "grupo_parcelamento": None,
            "vencimento": vencimento,
            "forma_pagamento": forma_normalizada,
            "data_transacao": data_normalizada,
        }
        if data_liquidacao_normalizada is not None:
            registro["data_liquidacao"] = data_liquidacao_normalizada
        return inserir_dados(
            [registro], recalcular_competencia_credito=False
        )

    grupo = str(uuid4())
    registros = []
    for parcela in previsao:
        registro = {
            "ano": parcela["ano"],
            "mes": parcela["mes"],
            "descricao": f"{descricao} {parcela['parcela_atual']}/{parcela['total_parcelas']}",
            "valor": parcela["valor"],
            "tipo": tipo,
            "status": status_inicial,
            "categoria": categoria,
            "parcela_atual": parcela["parcela_atual"],
            "total_parcelas": parcela["total_parcelas"],
            "grupo_parcelamento": grupo,
            "vencimento": vencimento,
            "forma_pagamento": forma_normalizada,
            "data_transacao": data_normalizada,
        }
        if data_liquidacao_normalizada is not None:
            registro["data_liquidacao"] = data_liquidacao_normalizada
        registros.append(registro)

    return inserir_dados(
        registros, recalcular_competencia_credito=False
    )


def atualizar_registro(id_registro, dados):
    if id_registro and dados:
        campos_identidade = {"recorrencia_id", "competencia_ocorrencia"}
        if campos_identidade.intersection(dados):
            raise ValueError(
                "A identidade da ocorrência recorrente não pode ser alterada."
            )

        registros = _carregar_transacoes_por_ids([id_registro])
        atual = registros[0] if registros else {}
        dados_normalizados = normalizar_dados_transacao(dados)
        status_atual = normalizar_status(atual.get("status"))
        status_final = dados_normalizados.get("status", atual.get("status"))
        valor_final = dados_normalizados.get("valor", atual.get("valor"))
        status_final = normalizar_status(status_final)
        if "valor" in dados_normalizados:
            _validar_valor_transacao(dados_normalizados["valor"])

        forma_atual = _forma_pagamento_para_duplicacao(atual)
        forma_final = (
            dados_normalizados.get("forma_pagamento")
            if "forma_pagamento" in dados_normalizados
            else forma_atual
        )
        forma_alterada = (
            "forma_pagamento" in dados_normalizados
            and dados_normalizados.get("forma_pagamento") != forma_atual
        )
        data_transacao_alterada = False
        if "data_transacao" in dados_normalizados:
            try:
                data_transacao_atual = normalizar_data_transacao(
                    atual.get("data_transacao")
                )
            except ValueError:
                data_transacao_atual = object()
            data_transacao_alterada = (
                dados_normalizados["data_transacao"] != data_transacao_atual
            )

        data_transacao_final = dados_normalizados.get(
            "data_transacao", atual.get("data_transacao")
        )
        if forma_final == "Crédito":
            tipo_final = dados_normalizados.get("tipo", atual.get("tipo"))
            if tipo_final != TIPO_DESPESA:
                raise ValueError(
                    "A forma de pagamento Crédito só pode ser utilizada em Despesas."
                )

            recalcular_competencia = data_transacao_alterada or (
                forma_alterada
                and status_atual != STATUS_PAGO
                and data_transacao_final is not None
            )
            if recalcular_competencia:
                if data_transacao_final is None:
                    raise ValueError(
                        "Informe a data da compra para recalcular a competência do Crédito."
                    )
                mes_credito, ano_credito = calcular_competencia_credito(
                    data_transacao_final
                )
                dados_normalizados["mes"] = mes_credito
                dados_normalizados["ano"] = ano_credito

        if (
            forma_final == "Crédito"
            and status_final == STATUS_PAGO
            and status_atual != STATUS_PAGO
        ):
            raise ValueError(
                "Compras no Crédito só podem ser liquidadas pelo pagamento da fatura."
            )

        if (
            forma_final == "Crédito"
            and status_atual == STATUS_PAGO
            and "data_liquidacao" in dados_normalizados
            and dados_normalizados["data_liquidacao"]
            != atual.get("data_liquidacao")
        ):
            raise ValueError(
                "A data de liquidação de uma compra no Crédito deve ser ajustada "
                "pelo fluxo de pagamento da fatura."
            )

        data_liquidacao_final = dados_normalizados.get(
            "data_liquidacao",
            atual.get("data_liquidacao"),
        )
        validar_status_liquidacao(status_final, data_liquidacao_final)
        _validar_baixa(valor_final, status_final)

        if (
            _recorrencia_informada(atual)
            and _valor_ausente(atual.get("valor"))
            and not _valor_ausente(valor_final)
            and status_final == STATUS_PAGO
        ):
            raise ValueError(
                "Ocorrências recorrentes devem permanecer pendentes após informar o valor."
            )

        if "status" in dados_normalizados and status_final == STATUS_PAGO:
            if normalizar_status(atual.get("status")) != STATUS_PAGO:
                data_liquidacao = dados_normalizados.pop("data_liquidacao", None)
                dados_normalizados.pop("status", None)
                return liquidar_transacoes(
                    [id_registro],
                    data_liquidacao,
                    dados_normalizados,
                )
            if "data_liquidacao" in dados_normalizados:
                validar_status_liquidacao(
                    STATUS_PAGO, dados_normalizados["data_liquidacao"]
                )
            else:
                # Não reaplica o status em um registro histórico pago sem
                # data: ele continua legível/editável sem criar uma nova baixa.
                dados_normalizados.pop("status", None)

        if (
            "status" in dados_normalizados
            and status_final == STATUS_PENDENTE
            and normalizar_status(atual.get("status")) == STATUS_PAGO
        ):
            raise ValueError(
                "Uma transação liquidada não pode voltar a pendente por esta operação."
            )

        database.atualizar_registro(
            id_registro,
            dados_normalizados,
        )
        _invalidar_caches_transacoes()


def dar_baixa_registro(id_registro, data_liquidacao=None):
    return liquidar_transacoes([id_registro], data_liquidacao)


def dar_baixa_multiplos(ids, data_liquidacao=None):
    return liquidar_transacoes(ids, data_liquidacao)


def atualizar_status_multiplos(ids, status, data_liquidacao=None):
    if not ids:
        return None
    status_normalizado = normalizar_status_para_persistencia(status)
    if status_normalizado == STATUS_PAGO:
        return liquidar_transacoes(ids, data_liquidacao)
    if data_liquidacao is not None:
        raise ValueError("Uma transação pendente não pode possuir data de liquidação.")
    registros = _carregar_transacoes_por_ids(ids)
    if any(normalizar_status(registro.get("status")) == STATUS_PAGO for registro in registros):
        raise ValueError(
            "Uma transação liquidada não pode voltar a pendente por esta operação."
        )
    database.atualizar_status_multiplos(ids, status_normalizado)
    _invalidar_caches_transacoes()


def excluir_registro(id_registro):
    if id_registro:
        _validar_exclusao(_carregar_transacoes_por_ids([id_registro]))
        database.excluir_registro(id_registro)
        _invalidar_caches_transacoes()


def excluir_multiplos(ids):
    if ids:
        _validar_exclusao(_carregar_transacoes_por_ids(ids))
        database.excluir_multiplos(ids)
        _invalidar_caches_transacoes()


def excluir_multiplos_do_mes(ids, mes):
    if ids:
        _validar_exclusao(_carregar_transacoes_por_ids(ids))
        database.excluir_multiplos_do_mes(ids, mes)
        _invalidar_caches_transacoes()


def excluir_grupo_parcelamento(grupo_id):
    if grupo_id:
        _validar_exclusao(
            database.carregar_transacoes_por_grupo_parcelamento(grupo_id)
        )
        database.excluir_grupo_parcelamento(grupo_id)
        _invalidar_caches_transacoes()


def excluir_mes(mes, ano):
    _validar_exclusao(
        database.carregar_dados(mes, ano).to_dict(orient="records")
    )
    database.excluir_mes(mes, ano)
    _invalidar_caches_transacoes()


def clonar_mes(origem_mes, origem_ano, destino_mes, destino_ano):
    registros_origem = database.carregar_dados_mes(origem_mes, origem_ano)

    if not registros_origem:
        return 0

    novos = []
    for registro in registros_origem:
        if not isinstance(registro, dict):
            continue

        novo = {
            "ano": destino_ano,
            "mes": destino_mes,
            "descricao": registro["descricao"],
            "valor": registro["valor"],
            "tipo": registro["tipo"],
            "status": STATUS_PENDENTE,
            "categoria": registro.get("categoria", "Sem categoria"),
            "vencimento": registro.get("vencimento"),
        }
        forma_pagamento = _forma_pagamento_para_duplicacao(registro)
        if registro.get("forma_pagamento") is not None:
            novo["forma_pagamento"] = registro.get("forma_pagamento")
        # A competência de destino é escolhida pelo usuário. A data da compra
        # original não deve ser copiada para a nova obrigação de Crédito.
        if forma_pagamento != "Crédito" and registro.get("data_transacao") is not None:
            novo["data_transacao"] = registro.get("data_transacao")
        novos.append(novo)

    inserir_dados(novos, recalcular_competencia_credito=False)
    return len(novos)
