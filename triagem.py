from categorias import (
    classificar_chamado,
    obter_perguntas,
    normalizar
)

from resumo import gerar_resumo


LIMITE_PERGUNTAS = 5

STATUS_TRIAGEM = "em_triagem"

STATUS_HUMANO = "aguardando_humano"


MENSAGEM_ENCAMINHAMENTO = (
    "Obrigado pelas informações! "
    "Sua solicitação está aguardando "
    "a continuidade do atendimento humano. 😊"
)


PEDIDOS_ATENDIMENTO_HUMANO = [
    "atendente humano",
    "atendimento humano",
    "falar com atendente",
    "falar com um atendente",
    "falar com uma atendente",
    "falar com uma pessoa",
    "falar com humano",
    "falar com um humano",
    "falar com um blipper",
    "falar com o suporte humano",
    "quero um atendente",
    "quero uma atendente",
    "quero falar com alguem",
    "transferir para atendente"
]


def solicitou_humano(mensagem):

    texto = normalizar(mensagem)

    return any(
        expressao in texto
        for expressao in PEDIDOS_ATENDIMENTO_HUMANO
    )


def criar_atendimento():

    return {
        "status": STATUS_TRIAGEM,
        "categoria": None,
        "perguntas": 0,
        "perguntas_realizadas": [],
        "pergunta_pendente": None,
        "informacoes": {},
        "historico": [],
        "motivo_encaminhamento": None,
        "resumo": None
    }


def encaminhar_atendimento(atendimento, motivo):

    atendimento["status"] = STATUS_HUMANO

    atendimento["motivo_encaminhamento"] = motivo

    atendimento["pergunta_pendente"] = None

    if atendimento["categoria"] is None:

        atendimento["categoria"] = "outros"

    atendimento["resumo"] = gerar_resumo(
        atendimento
    )

    atendimento["historico"].append({
        "role": "assistant",
        "content": MENSAGEM_ENCAMINHAMENTO
    })

    return MENSAGEM_ENCAMINHAMENTO


def processar_triagem(mensagem, atendimento):

    atendimento["historico"].append({
        "role": "user",
        "content": mensagem
    })

    # Bloquear respostas após encaminhamento.

    if atendimento["status"] == STATUS_HUMANO:

        return None

    # Registrar a descrição inicial.

    if "descricao_inicial" not in atendimento["informacoes"]:

        atendimento["informacoes"][
            "descricao_inicial"
        ] = mensagem

    # Identificar a categoria.

    if atendimento["categoria"] in (None, "outros"):

        atendimento["categoria"] = classificar_chamado(
            mensagem
        )

    # Priorizar atendimento humano.

    if solicitou_humano(mensagem):

        atendimento["informacoes"][
            "solicitacao_atendimento_humano"
        ] = mensagem

        return encaminhar_atendimento(
            atendimento,
            "Solicitação do cliente"
        )

    # Registrar a resposta à pergunta anterior.

    pergunta_anterior = atendimento["pergunta_pendente"]

    if pergunta_anterior:

        atendimento["informacoes"][
            pergunta_anterior
        ] = mensagem

        atendimento["pergunta_pendente"] = None

    # Verificar o limite de perguntas.

    if atendimento["perguntas"] >= LIMITE_PERGUNTAS:

        return encaminhar_atendimento(
            atendimento,
            "Limite de perguntas atingido"
        )

    # Obter perguntas da categoria.

    perguntas = obter_perguntas(
        atendimento["categoria"]
    )

    # Selecionar uma pergunta ainda não realizada.

    for pergunta in perguntas:

        if pergunta in atendimento["perguntas_realizadas"]:

            continue

        atendimento["perguntas_realizadas"].append(
            pergunta
        )

        atendimento["pergunta_pendente"] = pergunta

        atendimento["perguntas"] += 1

        atendimento["historico"].append({
            "role": "assistant",
            "content": pergunta
        })

        return pergunta

    # Encaminhar quando não houver mais perguntas.

    return encaminhar_atendimento(
        atendimento,
        "Triagem concluída"
    )


if __name__ == "__main__":

    atendimento = criar_atendimento()

    print("=" * 45)
    print("BLIP - TRIAGEM INTELIGENTE")
    print("=" * 45)

    print("Digite 'sair' para encerrar.")
    print("Digite 'limpar' para reiniciar.")
    print("Digite 'status' para consultar o atendimento.")
    print("Digite 'dados' para consultar as informações.")
    print("Digite 'resumo' para consultar o resumo.\n")

    while True:

        mensagem = input("Cliente: ").strip()

        if mensagem.lower() == "sair":

            break

        if mensagem.lower() == "limpar":

            atendimento = criar_atendimento()

            print("\nNovo atendimento iniciado.\n")

            continue

        if mensagem.lower() == "status":

            print("\nStatus:", atendimento["status"])

            print("Categoria:", atendimento["categoria"])

            print("Perguntas:", atendimento["perguntas"])

            print(
                "Motivo do encaminhamento:",
                atendimento["motivo_encaminhamento"]
            )

            print()

            continue

        if mensagem.lower() == "dados":

            print("\nINFORMAÇÕES COLETADAS")
            print("-" * 45)

            for campo, valor in atendimento[
                "informacoes"
            ].items():

                print(f"{campo}: {valor}")

            print("-" * 45)
            print()

            continue

        if mensagem.lower() == "resumo":

            print("\nRESUMO DO CHAMADO")
            print("-" * 45)

            print(
                atendimento["resumo"]
                or "Resumo ainda não gerado."
            )

            print("-" * 45)
            print()

            continue

        if not mensagem:

            continue

        resposta = processar_triagem(
            mensagem,
            atendimento
        )

        if resposta:

            print(f"\nBlip: {resposta}\n")

        else:

            print(
                "\n[SISTEMA] Resposta automática bloqueada. "
                "Aguardando atendimento humano.\n"
            )