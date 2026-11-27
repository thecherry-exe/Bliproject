import json
import sqlite3

from contextlib import closing
from uuid import uuid4
from datetime import datetime, timezone
from tempfile import TemporaryDirectory
from pathlib import Path

from database import DB_PATH


def agora():

    return datetime.now(timezone.utc).isoformat()


def criar_tabela_chamados(db_path=DB_PATH):

    with closing(sqlite3.connect(db_path)) as db, db:

        db.execute("""
            CREATE TABLE IF NOT EXISTS chamados (
                id TEXT PRIMARY KEY,
                telefone TEXT NOT NULL,
                categoria TEXT,
                status TEXT NOT NULL,
                resumo TEXT,
                dados TEXT NOT NULL,
                criado_em TEXT NOT NULL,
                atualizado_em TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE INDEX IF NOT EXISTS idx_chamados_telefone
            ON chamados (telefone, atualizado_em)
        """)


def salvar_chamado(
    telefone,
    atendimento,
    chamado_id=None,
    db_path=DB_PATH
):

    if chamado_id is None:

        chamado_id = uuid4().hex

    data = agora()

    dados = json.dumps(
        atendimento,
        ensure_ascii=False
    )

    with closing(sqlite3.connect(db_path)) as db, db:

        db.execute("""
            INSERT INTO chamados (
                id,
                telefone,
                categoria,
                status,
                resumo,
                dados,
                criado_em,
                atualizado_em
            )

            VALUES (?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(id)
            DO UPDATE SET
                categoria = excluded.categoria,
                status = excluded.status,
                resumo = excluded.resumo,
                dados = excluded.dados,
                atualizado_em = excluded.atualizado_em

            WHERE chamados.telefone = excluded.telefone
        """, (
            chamado_id,
            telefone,
            atendimento.get("categoria"),
            atendimento["status"],
            atendimento.get("resumo"),
            dados,
            data,
            data
        ))

    return chamado_id


def carregar_atendimento(
    telefone,
    db_path=DB_PATH
):

    with closing(sqlite3.connect(db_path)) as db, db:

        registro = db.execute("""
            SELECT id, dados
            FROM chamados
            WHERE telefone = ?
            ORDER BY atualizado_em DESC
            LIMIT 1
        """, (telefone,)).fetchone()

    if registro is None:

        return None, None

    chamado_id = registro[0]

    atendimento = json.loads(registro[1])

    return chamado_id, atendimento


def listar_chamados(
    status=None,
    db_path=DB_PATH
):

    with closing(sqlite3.connect(db_path)) as db, db:

        db.row_factory = sqlite3.Row

        consulta = """
            SELECT
                id,
                telefone,
                categoria,
                status,
                resumo,
                criado_em,
                atualizado_em
            FROM chamados
        """

        parametros = []

        if status:

            consulta += " WHERE status = ?"

            parametros.append(status)

        consulta += " ORDER BY atualizado_em DESC"

        registros = db.execute(
            consulta,
            parametros
        ).fetchall()

    return [
        dict(registro)
        for registro in registros
    ]


if __name__ == "__main__":

    from triagem import criar_atendimento

    print("=" * 45)
    print("BLIP - MEMORIA PERMANENTE")
    print("=" * 45)

    with TemporaryDirectory() as pasta:

        banco_teste = Path(pasta) / "teste.db"

        criar_tabela_chamados(banco_teste)

        telefone_a = "cliente_teste_a"

        telefone_b = "cliente_teste_b"

        atendimento_a = criar_atendimento()

        atendimento_a["categoria"] = "financeiro"

        atendimento_a["informacoes"] = {
            "descricao_inicial": "Cobranca duplicada."
        }

        atendimento_a["status"] = "aguardando_humano"

        atendimento_a["resumo"] = (
            "Cliente relata cobranca duplicada."
        )

        atendimento_b = criar_atendimento()

        atendimento_b["categoria"] = "chatbot_automacao"

        atendimento_b["informacoes"] = {
            "descricao_inicial": "Chatbot nao responde."
        }

        id_a = salvar_chamado(
            telefone_a,
            atendimento_a,
            db_path=banco_teste
        )

        id_b = salvar_chamado(
            telefone_b,
            atendimento_b,
            db_path=banco_teste
        )

        print("\n[OK] Dois chamados registrados.")

        del atendimento_a
        del atendimento_b

        id_recuperado, recuperado = carregar_atendimento(
            telefone_a,
            banco_teste
        )

        assert id_recuperado == id_a

        assert recuperado["categoria"] == "financeiro"

        assert recuperado["status"] == "aguardando_humano"

        print("[OK] Atendimento recuperado do SQLite.")

        id_recuperado_b, recuperado_b = carregar_atendimento(
            telefone_b,
            banco_teste
        )

        assert id_recuperado_b == id_b

        assert recuperado_b["categoria"] == "chatbot_automacao"

        print("[OK] Historicos individuais preservados.")

        recuperado["informacoes"]["periodo"] = "Novembro"

        salvar_chamado(
            telefone_a,
            recuperado,
            chamado_id=id_a,
            db_path=banco_teste
        )

        _, atualizado = carregar_atendimento(
            telefone_a,
            banco_teste
        )

        assert atualizado["informacoes"]["periodo"] == "Novembro"

        assert len(
            listar_chamados(db_path=banco_teste)
        ) == 2

        print("[OK] Chamado atualizado sem duplicacao.")

        pendentes = listar_chamados(
            status="aguardando_humano",
            db_path=banco_teste
        )

        assert len(pendentes) == 1

        assert pendentes[0]["id"] == id_a

        print("[OK] Filtro de chamados pendentes funcionando.")

        print("\nCHAMADOS AGUARDANDO ATENDIMENTO")
        print("-" * 45)

        for chamado in pendentes:

            print("ID:", chamado["id"])
            print("Contato:", chamado["telefone"])
            print("Categoria:", chamado["categoria"])
            print("Status:", chamado["status"])
            print("Resumo:", chamado["resumo"])

        print("\nTODOS OS TESTES APROVADOS!")

    print("\nBanco temporario removido.")
    print("Banco de producao preservado.")