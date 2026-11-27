"""Único arquivo que fala com o banco: reserva o lote, grava o resultado ou marca erro.

As tabelas cliente, consultor, servico e contrato são as mesmas que o Spring Boot
usa nas telas de gestão comercial; o Python só acrescenta a coluna lote_id.
"""
import json
import math
import re
import unicodedata

from sqlalchemy import create_engine, text

from config import database_url

TABELAS = [
    """CREATE TABLE IF NOT EXISTS upload_lote (
        id BIGSERIAL PRIMARY KEY,
        arquivo_nome VARCHAR(255) NOT NULL,
        status VARCHAR(20) NOT NULL,
        total_linhas INTEGER NOT NULL,
        linhas_validas INTEGER NOT NULL,
        linhas_invalidas INTEGER NOT NULL,
        linhas_com_aviso INTEGER NOT NULL,
        linhas_rejeitadas_etl INTEGER NOT NULL DEFAULT 0,
        mensagem VARCHAR(500),
        enviado_por VARCHAR(254),
        criado_em TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
        processado_em TIMESTAMP WITH TIME ZONE)""",
    """CREATE TABLE IF NOT EXISTS segmento (
        id BIGSERIAL PRIMARY KEY,
        nome VARCHAR(100) NOT NULL UNIQUE)""",
    """CREATE TABLE IF NOT EXISTS estatistica_lote (
        id BIGSERIAL PRIMARY KEY,
        lote_id BIGINT NOT NULL UNIQUE REFERENCES upload_lote(id),
        resultado TEXT NOT NULL,
        criado_em TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
    "ALTER TABLE cliente ADD COLUMN IF NOT EXISTS lote_id BIGINT",
    "ALTER TABLE contrato ADD COLUMN IF NOT EXISTS lote_id BIGINT",
]


def criar_engine(url=None):
    """Abre a conexão com o banco do .env (pool_pre_ping acorda o Neon que dormiu)."""
    return create_engine(url or database_url(), pool_pre_ping=True)


def garantir_tabelas(engine):
    """Cria as tabelas do ETL se ainda não existirem (o Spring cria cliente/contrato)."""
    with engine.begin() as conn:
        for ddl in TABELAS:
            conn.execute(text(ddl))


def criar_lote(engine, arquivo_nome, recebidas, invalidas=0, com_aviso=0, enviado_por=None):
    """Cria PENDENTE para que processar_lote possa reservar o novo lote."""
    with engine.begin() as conn:
        return conn.execute(text(
            "INSERT INTO upload_lote (arquivo_nome, status, total_linhas, linhas_validas, linhas_invalidas,"
            " linhas_com_aviso, linhas_rejeitadas_etl, enviado_por, criado_em)"
            " VALUES (:nome, 'PENDENTE', :total, 0, :inv, :aviso, 0, :por, now()) RETURNING id"),
            {"nome": arquivo_nome[:255], "total": recebidas, "inv": invalidas, "aviso": com_aviso, "por": enviado_por},
        ).scalar_one()


def reservar_lote(engine, lote_id):
    """Marca PENDENTE -> PROCESSANDO. Devolve False se outro processo já pegou o lote."""
    with engine.begin() as conn:
        return conn.execute(text(
            "UPDATE upload_lote SET status = 'PROCESSANDO', mensagem = NULL WHERE id = :id AND status = 'PENDENTE'"),
            {"id": lote_id}).rowcount == 1


def _email_consultor(nome):
    # Mesmo e-mail gerado pelo Java (ImportDomainService) para não duplicar consultores.
    slug = re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFD", nome).encode("ascii", "ignore").decode().lower())
    return (slug[:140] or "importacao") + "@cti.local"


def _id_consultor(conn, nome):
    email = _email_consultor(nome)
    achado = conn.execute(text(
        "SELECT id_consultor FROM consultor WHERE lower(email) = lower(:email) OR lower(nome) = lower(:nome)"
        " ORDER BY id_consultor LIMIT 1"), {"email": email, "nome": nome}).scalar()
    if achado:
        return achado
    return conn.execute(text("INSERT INTO consultor (nome, email) VALUES (:nome, :email) RETURNING id_consultor"),
                        {"nome": nome[:150], "email": email}).scalar_one()


def _id_servico(conn, nome):
    achado = conn.execute(text("SELECT id_servico FROM servico WHERE lower(nome) = lower(:nome) ORDER BY id_servico LIMIT 1"),
                          {"nome": nome}).scalar()
    if achado:
        return achado
    return conn.execute(text("INSERT INTO servico (nome) VALUES (:nome) RETURNING id_servico"), {"nome": nome[:150]}).scalar_one()


_CLIENTES = (
    "INSERT INTO cliente (codigo_cti, id_consultor, nome_empresa, segmento, faturamento_anual, nivel,"
    " status, cidade, uf, lote_id)"
    " SELECT x.codigo, x.consultor, x.nome, x.segmento, x.fat, x.nivel, 'ATIVO', x.cidade, x.uf, :lote"
    " FROM jsonb_to_recordset(CAST(:dados AS jsonb)) AS x(codigo text, consultor bigint, nome text,"
    " segmento text, fat numeric, nivel text, cidade text, uf text)"
    " ON CONFLICT (codigo_cti) DO UPDATE SET id_consultor = EXCLUDED.id_consultor,"
    " nome_empresa = EXCLUDED.nome_empresa, segmento = EXCLUDED.segmento,"
    " faturamento_anual = EXCLUDED.faturamento_anual, nivel = EXCLUDED.nivel, status = 'ATIVO',"
    " cidade = EXCLUDED.cidade, uf = EXCLUDED.uf, lote_id = EXCLUDED.lote_id"
    " RETURNING codigo_cti, id_cliente")
_CONTRATOS_RECORDSET = ("jsonb_to_recordset(CAST(:dados AS jsonb))"
                        " AS x(cliente bigint, servico bigint, data date, valor numeric, status text)")
_CONTRATOS_ATUALIZAR = (
    "UPDATE contrato c SET lote_id = :lote, status = x.status, valor = COALESCE(x.valor, c.valor)"
    " FROM " + _CONTRATOS_RECORDSET +
    " WHERE c.id_cliente = x.cliente AND c.id_servico = x.servico AND c.data_inicio = x.data")
_CONTRATOS_INSERIR = (
    "INSERT INTO contrato (id_cliente, id_servico, data_inicio, valor, status, lote_id)"
    " SELECT x.cliente, x.servico, x.data, x.valor, x.status, :lote FROM " + _CONTRATOS_RECORDSET +
    " WHERE NOT EXISTS (SELECT 1 FROM contrato c"
    " WHERE c.id_cliente = x.cliente AND c.id_servico = x.servico AND c.data_inicio = x.data)")


def _numero_ou_nulo(valor):
    """O pandas troca None por NaN em colunas numéricas; NaN não é JSON válido."""
    return None if valor is None or (isinstance(valor, float) and math.isnan(valor)) else float(valor)


def gravar_resultado(engine, lote_id, res, resultado):
    """Grava tudo em UMA transação: se algo falhar no meio, o banco desfaz (ROLLBACK).

    Clientes e contratos vão em lote (jsonb_to_recordset): o número de comandos não cresce com
    as linhas. Linha a linha, um banco remoto (Azure, ~150 ms por ida e volta) levava minutos.
    """
    df = res.tratado
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO segmento (nome) SELECT unnest(CAST(:nomes AS text[])) ON CONFLICT (nome) DO NOTHING"),
                     {"nomes": sorted(df["segmento"].unique())})
        consultores = {nome: _id_consultor(conn, nome) for nome in df["consultor"].unique()}
        servicos = {nome: _id_servico(conn, nome) for lista in df["servicos"] for nome in lista}
        # O ETL já rejeita código repetido; o ON CONFLICT não pode tocar a mesma linha duas vezes.
        clientes = [{"codigo": linha.codigo_cliente, "consultor": int(consultores[linha.consultor]),
                     "nome": linha.nome_cliente[:180], "segmento": linha.segmento[:100],
                     "fat": float(linha.faturamento_anual), "nivel": linha.nivel_cliente,
                     "cidade": linha.cidade, "uf": linha.uf} for linha in df.itertuples()]
        ids = dict(conn.execute(text(_CLIENTES), {"dados": json.dumps(clientes), "lote": lote_id}).all())
        # Mesma chave (cliente, serviço, data) no lote: vale a primeira ocorrência.
        contratos = {}
        for linha in df.itertuples():
            for servico in linha.servicos:
                chave = (int(ids[linha.codigo_cliente]), int(servicos[servico]), linha.data_contratacao)
                contratos.setdefault(chave, (_numero_ou_nulo(getattr(linha, "valor_servico", None)),
                                             getattr(linha, "status_contrato", None) or "ATIVO"))
        if contratos:
            dados = json.dumps([{"cliente": c, "servico": s, "data": d, "valor": valor, "status": status}
                                for (c, s, d), (valor, status) in contratos.items()])
            conn.execute(text(_CONTRATOS_ATUALIZAR), {"dados": dados, "lote": lote_id})
            conn.execute(text(_CONTRATOS_INSERIR), {"dados": dados, "lote": lote_id})
        conn.execute(text(
            "INSERT INTO estatistica_lote (lote_id, resultado, criado_em) VALUES (:lote, :json, now())"
            " ON CONFLICT (lote_id) DO UPDATE SET resultado = EXCLUDED.resultado, criado_em = now()"),
            {"lote": lote_id, "json": json.dumps(resultado, ensure_ascii=False, default=str)})
        conn.execute(text(
            "UPDATE upload_lote SET status = 'PROCESSADO', linhas_validas = :validas, linhas_rejeitadas_etl = :rej,"
            " mensagem = NULL, processado_em = now() WHERE id = :lote"),
            {"validas": int(len(df)), "rej": len(res.rejeitadas), "lote": lote_id})


def marcar_erro(engine, lote_id, mensagem):
    """Grava ERRO e o motivo no lote (a mensagem aparece na tela)."""
    with engine.begin() as conn:
        conn.execute(text("UPDATE upload_lote SET status = 'ERRO', mensagem = :msg, processado_em = now() WHERE id = :id"),
                     {"msg": str(mensagem)[:500], "id": lote_id})


def obter_lote(engine, lote_id):
    with engine.connect() as conn:
        linha = conn.execute(text("SELECT id, arquivo_nome, status, mensagem FROM upload_lote WHERE id = :id"),
                             {"id": lote_id}).mappings().first()
        return dict(linha) if linha else None


def listar_lotes(engine, limite=50):
    with engine.connect() as conn:
        linhas = conn.execute(text(
            "SELECT id, arquivo_nome, status, total_linhas, linhas_validas, mensagem, criado_em, processado_em"
            " FROM upload_lote ORDER BY id DESC LIMIT :limite"), {"limite": limite}).mappings().all()
        return [dict(linha) for linha in linhas]
