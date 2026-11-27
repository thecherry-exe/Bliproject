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

    return registro[0], json.loads(registro[1])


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


def consultar_chamado(
    chamado_id,
    db_path=DB_PATH
):

    with closing(sqlite3.connect(db_path)) as db, db:

        db.row_factory = sqlite3.Row

        registro = db.execute("""
            SELECT
                id,
                telefone,
                categoria,
                status,
                resumo,
                dados,
                criado_em,
                atualizado_em
            FROM chamados
            WHERE id = ?
        """, (chamado_id,)).fetchone()

    if registro is None:

        return None

    chamado = dict(registro)

    dados = json.loads(
        chamado.pop("dados")
    )

    chamado["historico"] = dados.get(
        "historico",
        []
    )

    chamado["informacoes"] = dados.get(
        "informacoes",
        {}
    )

    chamado["perguntas"] = dados.get(
        "perguntas",
        0
    )

    chamado["perguntas_realizadas"] = dados.get(
        "perguntas_realizadas",
        []
    )

    chamado["motivo_encaminhamento"] = dados.get(
        "motivo_encaminhamento"
    )

    return chamado


def testar_consulta_individual():

    print("=" * 50)
    print("BLIP - TESTE DE CONSULTA INDIVIDUAL")
    print("=" * 50)

    with TemporaryDirectory() as pasta:

        banco_teste = (
            Path(pasta) / "teste_chamados.db"
        )

        criar_tabela_chamados(banco_teste)

        atendimento = {

            "status": "aguardando_humano",

            "categoria": "chatbot_automacao",

            "perguntas": 1,

            "perguntas_realizadas": [
                "Em qual canal o problema acontece?"
            ],

            "pergunta_pendente": None,

            "informacoes": {

                "descricao_inicial":
                    "Meu chatbot parou de funcionar.",

                "Em qual canal o problema acontece?":
                    "WhatsApp"

            },

            "historico": [

                {
                    "role": "user",
                    "content":
                        "Meu chatbot parou de funcionar."
                },

                {
                    "role": "assistant",
                    "content":
                        "Em qual canal o problema acontece?"
                },

                {
                    "role": "user",
                    "content": "WhatsApp"
                }

            ],

            "motivo_encaminhamento":
                "Triagem concluída",

            "resumo":
                "Cliente relata falha no chatbot do WhatsApp."

        }

        chamado_id = salvar_chamado(
            "contato_teste",
            atendimento,
            db_path=banco_teste
        )

        chamado = consultar_chamado(
            chamado_id,
            db_path=banco_teste
        )

        assert chamado is not None

        assert chamado["id"] == chamado_id

        assert chamado["telefone"] == "contato_teste"

        assert chamado["status"] == "aguardando_humano"

        assert chamado["categoria"] == "chatbot_automacao"

        print("[OK] Consulta individual")

        assert chamado["historico"] == atendimento["historico"]

        print("[OK] Historico da conversa")

        assert chamado["informacoes"] == atendimento["informacoes"]

        assert chamado["perguntas"] == 1

        assert (
            chamado["perguntas_realizadas"]
            == atendimento["perguntas_realizadas"]
        )

        print("[OK] Informacoes da triagem")

        assert chamado["resumo"] == atendimento["resumo"]

        print("[OK] Resumo do atendimento")

        assert (
            chamado["motivo_encaminhamento"]
            == "Triagem concluída"
        )

        print("[OK] Motivo do encaminhamento")

        assert consultar_chamado(
            "chamado_inexistente",
            db_path=banco_teste
        ) is None

        print("[OK] Tratamento de chamado inexistente")

        print("\nDETALHES DO CHAMADO:\n")

        print(json.dumps(
            chamado,
            ensure_ascii=False,
            indent=4
        ))

    print("\n[OK] Banco temporario removido")

    print("=" * 50)
    print("TODOS OS TESTES FORAM APROVADOS")
    print("=" * 50)


if __name__ == "__main__":

    testar_consulta_individual()