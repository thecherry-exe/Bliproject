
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

    chamado["assumido_em"] = dados.get(
        "assumido_em"
    )

    return chamado


def assumir_chamado(
    chamado_id,
    db_path=DB_PATH
):

    with closing(sqlite3.connect(db_path)) as db, db:

        db.row_factory = sqlite3.Row

        # Impedir alteracoes concorrentes durante
        # a verificacao e atualizacao do chamado.

        db.execute("BEGIN IMMEDIATE")

        registro = db.execute("""
            SELECT id, status, dados
            FROM chamados
            WHERE id = ?
        """, (chamado_id,)).fetchone()

        # Verificar se o chamado existe.

        if registro is None:

            return {
                "sucesso": False,
                "codigo": "nao_encontrado",
                "erro": "Chamado não encontrado."
            }

        # Somente chamados aguardando atendimento
        # humano podem ser assumidos.

        if registro["status"] != "aguardando_humano":

            return {
                "sucesso": False,
                "codigo": "status_invalido",
                "erro": (
                    "O chamado não está aguardando "
                    "atendimento humano."
                ),
                "status": registro["status"]
            }

        atendimento = json.loads(
            registro["dados"]
        )

        # Verificar a consistencia dos dados internos.

        if atendimento.get("status") != registro["status"]:

            return {
                "sucesso": False,
                "codigo": "dados_inconsistentes",
                "erro": "Status interno inconsistente."
            }

        data = agora()

        atendimento["status"] = "em_atendimento"

        atendimento["assumido_em"] = data

        atendimento["pergunta_pendente"] = None

        # Registrar o evento no historico.

        atendimento.setdefault("historico", []).append({

            "role": "system",

            "content": (
                "Chamado assumido para atendimento humano."
            ),

            "data": data

        })

        dados = json.dumps(
            atendimento,
            ensure_ascii=False
        )

        # Atualizar o status da tabela e os dados
        # internos dentro da mesma transacao.

        cursor = db.execute("""
            UPDATE chamados
            SET
                status = ?,
                dados = ?,
                atualizado_em = ?
            WHERE id = ?
              AND status = ?
        """, (
            "em_atendimento",
            dados,
            data,
            chamado_id,
            "aguardando_humano"
        ))

        if cursor.rowcount != 1:

            return {
                "sucesso": False,
                "codigo": "conflito",
                "erro": "Não foi possível assumir o chamado."
            }

    return {
        "sucesso": True,
        "chamado_id": chamado_id,
        "status": "em_atendimento",
        "assumido_em": data,
        "mensagem": "Chamado assumido com sucesso."
    }


def testar_assumir_chamado():

    from triagem import (
        criar_atendimento,
        processar_triagem
    )

    from concurrent.futures import ThreadPoolExecutor

    print("=" * 50)
    print("BLIP - TESTE DE ASSUMIR CHAMADO")
    print("=" * 50)

    with TemporaryDirectory() as pasta:

        banco_teste = (
            Path(pasta) / "teste_chamados.db"
        )

        criar_tabela_chamados(banco_teste)

        atendimento = criar_atendimento()

        atendimento["status"] = "aguardando_humano"

        atendimento["categoria"] = "chatbot_automacao"

        atendimento["resumo"] = (
            "Cliente relata falha no chatbot."
        )

        atendimento["motivo_encaminhamento"] = (
            "Triagem concluída"
        )

        atendimento["historico"].append({

            "role": "user",

            "content": "Meu chatbot parou de funcionar."

        })

        chamado_id = salvar_chamado(

            "contato_teste",

            atendimento,

            db_path=banco_teste

        )

        # Teste 1: assumir chamado.

        resultado = assumir_chamado(

            chamado_id,

            db_path=banco_teste

        )

        assert resultado["sucesso"] is True

        assert resultado["status"] == "em_atendimento"

        print("[OK] Chamado assumido com sucesso")

        # Teste 2: verificar persistencia.

        chamado = consultar_chamado(

            chamado_id,

            db_path=banco_teste

        )

        assert chamado["status"] == "em_atendimento"

        assert chamado["assumido_em"] is not None

        assert chamado["resumo"] == atendimento["resumo"]

        print("[OK] Status e data persistidos no SQLite")

        # Teste 3: verificar dados internos.

        id_carregado, dados = carregar_atendimento(

            "contato_teste",

            db_path=banco_teste

        )

        assert id_carregado == chamado_id

        assert dados["status"] == "em_atendimento"

        assert dados["pergunta_pendente"] is None

        print("[OK] Status interno sincronizado")

        # Teste 4: preservar historico.

        assert chamado["historico"][0] == (
            atendimento["historico"][0]
        )

        assert chamado["historico"][-1]["role"] == "system"

        assert len(chamado["historico"]) == 2

        print("[OK] Historico preservado e evento registrado")

        # Teste 5: impedir assumir novamente.

        resultado = assumir_chamado(

            chamado_id,

            db_path=banco_teste

        )

        assert resultado["sucesso"] is False

        assert resultado["codigo"] == "status_invalido"

        print("[OK] Segunda tentativa de assumir bloqueada")

        # Teste 6: chamado inexistente.

        resultado = assumir_chamado(

            "chamado_inexistente",

            db_path=banco_teste

        )

        assert resultado["sucesso"] is False

        assert resultado["codigo"] == "nao_encontrado"

        print("[OK] Chamado inexistente tratado corretamente")

        # Teste 7: bloquear chamado em triagem.

        em_triagem = criar_atendimento()

        id_triagem = salvar_chamado(

            "contato_triagem",

            em_triagem,

            db_path=banco_teste

        )

        resultado = assumir_chamado(

            id_triagem,

            db_path=banco_teste

        )

        assert resultado["sucesso"] is False

        assert resultado["codigo"] == "status_invalido"

        print("[OK] Chamado em triagem protegido")

        # Teste 8: bloquear chamado finalizado.

        finalizado = criar_atendimento()

        finalizado["status"] = "finalizado"

        id_finalizado = salvar_chamado(

            "contato_finalizado",

            finalizado,

            db_path=banco_teste

        )

        resultado = assumir_chamado(

            id_finalizado,

            db_path=banco_teste

        )

        assert resultado["sucesso"] is False

        assert resultado["codigo"] == "status_invalido"

        print("[OK] Chamado finalizado protegido")

        # Teste 9: duas tentativas concorrentes.

        concorrente = criar_atendimento()

        concorrente["status"] = "aguardando_humano"

        id_concorrente = salvar_chamado(

            "contato_concorrente",

            concorrente,

            db_path=banco_teste

        )

        with ThreadPoolExecutor(max_workers=2) as executor:

            tarefa1 = executor.submit(

                assumir_chamado,

                id_concorrente,

                banco_teste

            )

            tarefa2 = executor.submit(

                assumir_chamado,

                id_concorrente,

                banco_teste

            )

            resultados = [

                tarefa1.result(),

                tarefa2.result()

            ]

        sucessos = sum(

            resultado["sucesso"]

            for resultado in resultados

        )

        assert sucessos == 1

        print("[OK] Tentativas concorrentes protegidas")

        # Teste 10: verificar silencio do bot
        # usando os dados recuperados do SQLite.

        _, dados = carregar_atendimento(

            "contato_teste",

            db_path=banco_teste

        )

        resposta = processar_triagem(

            "Obrigado pela ajuda.",

            dados

        )

        assert resposta is None

        assert dados["status"] == "em_atendimento"

        salvar_chamado(

            "contato_teste",

            dados,

            chamado_id=chamado_id,

            db_path=banco_teste

        )

        chamado = consultar_chamado(

            chamado_id,

            db_path=banco_teste

        )

        assert chamado["historico"][-1]["content"] == (
            "Obrigado pela ajuda."
        )

        print("[OK] Bot silencioso e mensagem registrada")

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

    testar_assumir_chamado()
