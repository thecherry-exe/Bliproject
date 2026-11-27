
import sqlite3

from pathlib import Path
from datetime import datetime, timedelta, timezone


BASE_DIR = Path(__file__).resolve().parent

PASTA_DADOS = BASE_DIR / "data"

PASTA_DADOS.mkdir(exist_ok=True)

DB_PATH = PASTA_DADOS / "atendimentos.db"


def conectar():

    return sqlite3.connect(DB_PATH)


def criar_tabelas():

    with conectar() as db:

        db.execute("""
            CREATE TABLE IF NOT EXISTS contatos (
                telefone TEXT PRIMARY KEY,
                ultima_mensagem TEXT,
                ultima_interacao TIMESTAMP
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS mensagens (
                id TEXT PRIMARY KEY,
                telefone TEXT NOT NULL,
                conteudo TEXT NOT NULL,
                data TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def processar_mensagem(message_id, telefone, conteudo):

    agora = datetime.now(timezone.utc)

    with conectar() as db:

        db.execute("BEGIN IMMEDIATE")

        duplicada = db.execute("""
            SELECT id
            FROM mensagens
            WHERE id = ?
        """, (message_id,)).fetchone()

        if duplicada:

            return {
                "duplicada": True,
                "novo_atendimento": False
            }

        contato = db.execute("""
            SELECT ultima_interacao
            FROM contatos
            WHERE telefone = ?
        """, (telefone,)).fetchone()

        novo_atendimento = True

        if contato and contato[0]:

            ultima = datetime.fromisoformat(contato[0])

            if ultima.tzinfo is None:

                ultima = ultima.replace(tzinfo=timezone.utc)

            novo_atendimento = (
                agora - ultima >= timedelta(hours=24)
            )

        db.execute("""
            INSERT INTO mensagens (
                id,
                telefone,
                conteudo,
                data
            )
            VALUES (?, ?, ?, ?)
        """, (
            message_id,
            telefone,
            conteudo,
            agora.isoformat()
        ))

        db.execute("""
            INSERT INTO contatos (
                telefone,
                ultima_mensagem,
                ultima_interacao
            )
            VALUES (?, ?, ?)

            ON CONFLICT(telefone)
            DO UPDATE SET
                ultima_mensagem = excluded.ultima_mensagem,
                ultima_interacao = excluded.ultima_interacao
        """, (
            telefone,
            conteudo,
            agora.isoformat()
        ))

        return {
            "duplicada": False,
            "novo_atendimento": novo_atendimento
        }


if __name__ == "__main__":

    criar_tabelas()

    print("Banco de dados pronto!")
