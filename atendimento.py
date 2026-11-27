from pathlib import Path
from tempfile import TemporaryDirectory

from database import DB_PATH

from chamados import (
    criar_tabela_chamados,
    carregar_atendimento,
    salvar_chamado,
    listar_chamados
)

from triagem import (
    criar_atendimento,
    processar_triagem
)


def processar_atendimento(
    telefone,
    mensagem,
    db_path=DB_PATH
):

    telefone = telefone.strip()
    mensagem = mensagem.strip()

    if not telefone or not mensagem:

        raise ValueError(
            "Telefone e mensagem são obrigatórios."
        )

    criar_tabela_chamados(db_path)

    chamado_id, atendimento = carregar_atendimento(
        telefone,
        db_path
    )

    novo_atendimento = atendimento is None

    if novo_atendimento:

        atendimento = criar_atendimento()

    resposta = processar_triagem(
        mensagem,
        atendimento
    )

    chamado_id = salvar_chamado(
        telefone,
        atendimento,
        chamado_id=chamado_id,
        db_path=db_path
    )

    return {
        "chamado_id": chamado_id,
        "telefone": telefone,
        "novo_atendimento": novo_atendimento,
        "categoria": atendimento["categoria"],
        "status": atendimento["status"],
        "perguntas": atendimento["perguntas"],
        "resposta": resposta,
        "resumo": atendimento.get("resumo")
    }


if __name__ == "__main__":

    print("=" * 45)
    print("BLIP - ATENDIMENTO PERSISTENTE")
    print("=" * 45)

    with TemporaryDirectory() as pasta:

        banco_teste = Path(pasta) / "teste.db"

        criar_tabela_chamados(banco_teste)

        cliente_a = "cliente_teste_a"

        cliente_b = "cliente_teste_b"

        # Iniciar atendimento do primeiro cliente.

        resultado_a = processar_atendimento(
            cliente_a,
            "Meu chatbot parou de funcionar.",
            banco_teste
        )

        assert resultado_a["novo_atendimento"] is True

        assert resultado_a["categoria"] == "chatbot_automacao"

        assert resultado_a["perguntas"] == 1

        id_a = resultado_a["chamado_id"]

        print("\nCLIENTE A")

        print("Cliente: Meu chatbot parou de funcionar.")

        print("Blip:", resultado_a["resposta"])

        print("[OK] Primeiro atendimento iniciado.")

        # Iniciar atendimento de outro cliente.

        resultado_b = processar_atendimento(
            cliente_b,
            "Estou com problemas na minha fatura.",
            banco_teste
        )

        assert resultado_b["novo_atendimento"] is True

        assert resultado_b["categoria"] == "financeiro"

        assert resultado_b["chamado_id"] != id_a

        print("\nCLIENTE B")

        print("Cliente: Estou com problemas na minha fatura.")

        print("Blip:", resultado_b["resposta"])

        print("[OK] Segundo atendimento independente.")

        # Retomar atendimento do primeiro cliente.

        resultado_a = processar_atendimento(
            cliente_a,
            "No WhatsApp.",
            banco_teste
        )

        assert resultado_a["novo_atendimento"] is False

        assert resultado_a["chamado_id"] == id_a

        assert resultado_a["perguntas"] == 2

        print("\nCLIENTE A")

        print("Cliente: No WhatsApp.")

        print("Blip:", resultado_a["resposta"])

        print("[OK] Atendimento anterior recuperado.")

        # Solicitar atendimento humano.

        resultado_a = processar_atendimento(
            cliente_a,
            "Quero falar com um atendente humano.",
            banco_teste
        )

        assert resultado_a["status"] == "aguardando_humano"

        assert resultado_a["resumo"]

        print("\nCLIENTE A")

        print(
            "Cliente: Quero falar com um atendente humano."
        )

        print("Blip:", resultado_a["resposta"])

        print("[OK] Encaminhamento registrado.")

        # Verificar bloqueio após encaminhamento.

        resultado_a = processar_atendimento(
            cliente_a,
            "Tem alguem ai?",
            banco_teste
        )

        assert resultado_a["resposta"] is None

        assert resultado_a["status"] == "aguardando_humano"

        print("[OK] Resposta automatica bloqueada.")

        # Confirmar que o segundo cliente continua ativo.

        resultado_b = processar_atendimento(
            cliente_b,
            "Recebi uma cobranca duplicada.",
            banco_teste
        )

        assert resultado_b["status"] == "em_triagem"

        assert resultado_b["perguntas"] == 2

        print("\nCLIENTE B")

        print("Cliente: Recebi uma cobranca duplicada.")

        print("Blip:", resultado_b["resposta"])

        print("[OK] Segundo atendimento continua ativo.")

        # Consultar chamados pendentes.

        pendentes = listar_chamados(
            status="aguardando_humano",
            db_path=banco_teste
        )

        assert len(pendentes) == 1

        assert pendentes[0]["id"] == id_a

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