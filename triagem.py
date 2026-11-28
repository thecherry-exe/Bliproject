
import json

from categorias import (
    classificar_chamado,
    obter_perguntas,
    normalizar
)

from resumo import gerar_resumo


LIMITE_PERGUNTAS = 5

STATUS_TRIAGEM = "em_triagem"
STATUS_HUMANO = "aguardando_humano"
STATUS_ATENDIMENTO = "em_atendimento"
STATUS_FINALIZADO = "finalizado"


MENSAGEM_ENCAMINHAMENTO = (
    "Obrigado pelas informações! "
    "Sua solicitação está aguardando a continuidade "
    "do atendimento humano. 😊"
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


def bot_pode_responder(atendimento):

    return atendimento.get("status") == STATUS_TRIAGEM


def encaminhar_atendimento(atendimento, motivo):

    if not bot_pode_responder(atendimento):

        return None

    atendimento["status"] = STATUS_HUMANO

    atendimento["motivo_encaminhamento"] = motivo

    atendimento["pergunta_pendente"] = None

    if atendimento["categoria"] is None:

        atendimento["categoria"] = "outros"

    atendimento["resumo"] = gerar_resumo(atendimento)

    atendimento["historico"].append({

        "role": "assistant",

        "content": MENSAGEM_ENCAMINHAMENTO

    })

    return MENSAGEM_ENCAMINHAMENTO


def processar_triagem(mensagem, atendimento):

    # Registrar a mensagem recebida independentemente
    # do status atual do atendimento.

    atendimento["historico"].append({

        "role": "user",

        "content": mensagem

    })

    # O bot somente pode responder durante a triagem.
    # Qualquer outro status bloqueia respostas automaticas.

    if not bot_pode_responder(atendimento):

        return None

    # Registrar a descricao inicial.

    if "descricao_inicial" not in atendimento["informacoes"]:

        atendimento["informacoes"]["descricao_inicial"] = (
            mensagem
        )

    # Classificar ou atualizar a categoria.

    if atendimento["categoria"] in (None, "outros"):

        atendimento["categoria"] = classificar_chamado(
            mensagem
        )

    # Verificar solicitacao de atendimento humano.

    if solicitou_humano(mensagem):

        atendimento["informacoes"][
            "solicitacao_atendimento_humano"
        ] = mensagem

        return encaminhar_atendimento(

            atendimento,

            "Solicitação do cliente"

        )

    # Registrar resposta da pergunta anterior.

    pergunta_anterior = atendimento["pergunta_pendente"]

    if pergunta_anterior:

        atendimento["informacoes"][
            pergunta_anterior
        ] = mensagem

        atendimento["pergunta_pendente"] = None

    # Verificar limite de perguntas.

    if atendimento["perguntas"] >= LIMITE_PERGUNTAS:

        return encaminhar_atendimento(

            atendimento,

            "Limite de perguntas atingido"

        )

    # Obter perguntas relacionadas a categoria.

    perguntas = obter_perguntas(
        atendimento["categoria"]
    )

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

    # Encaminhar quando todas as perguntas forem realizadas.

    return encaminhar_atendimento(

        atendimento,

        "Triagem concluída"

    )


def testar_protecao_atendimento():

    print("=" * 50)
    print("BLIP - TESTE DE PROTECAO DO ATENDIMENTO")
    print("=" * 50)

    # Teste 1: triagem normal.

    atendimento = criar_atendimento()

    resposta = processar_triagem(

        "Meu chatbot parou de funcionar.",

        atendimento

    )

    assert resposta is not None

    assert atendimento["status"] == STATUS_TRIAGEM

    assert atendimento["perguntas"] == 1

    assert atendimento["categoria"] == "chatbot_automacao"

    print("[OK] Triagem normal preservada")

    # Teste 2: aguardando atendimento humano.

    atendimento["status"] = STATUS_HUMANO

    perguntas_anteriores = atendimento["perguntas"]

    historico_anterior = len(atendimento["historico"])

    resposta = processar_triagem(

        "Tem alguem ai?",

        atendimento

    )

    assert resposta is None

    assert atendimento["status"] == STATUS_HUMANO

    assert atendimento["perguntas"] == perguntas_anteriores

    assert len(atendimento["historico"]) == (
        historico_anterior + 1
    )

    print("[OK] Bot silencioso enquanto aguarda atendimento")

    # Teste 3: atendimento humano em andamento.

    atendimento["status"] = STATUS_ATENDIMENTO

    historico_anterior = len(atendimento["historico"])

    resposta = processar_triagem(

        "Obrigado pela ajuda.",

        atendimento

    )

    assert resposta is None

    assert atendimento["status"] == STATUS_ATENDIMENTO

    assert atendimento["perguntas"] == perguntas_anteriores

    assert len(atendimento["historico"]) == (
        historico_anterior + 1
    )

    print("[OK] Bot silencioso durante atendimento humano")

    # Teste 4: preservar historico do cliente.

    ultima_mensagem = atendimento["historico"][-1]

    assert ultima_mensagem["role"] == "user"

    assert ultima_mensagem["content"] == (
        "Obrigado pela ajuda."
    )

    print("[OK] Historico preservado durante atendimento")

    # Teste 5: impedir novo encaminhamento indevido.

    resposta = encaminhar_atendimento(

        atendimento,

        "Teste de encaminhamento indevido"

    )

    assert resposta is None

    assert atendimento["status"] == STATUS_ATENDIMENTO

    print("[OK] Encaminhamento indevido bloqueado")

    # Teste 6: chamado finalizado.

    atendimento["status"] = STATUS_FINALIZADO

    resposta = processar_triagem(

        "Preciso de mais ajuda.",

        atendimento

    )

    assert resposta is None

    assert atendimento["status"] == STATUS_FINALIZADO

    print("[OK] Resposta automatica bloqueada em chamado finalizado")

    # Teste 7: status desconhecido.

    atendimento["status"] = "status_desconhecido"

    resposta = processar_triagem(

        "Ola",

        atendimento

    )

    assert resposta is None

    print("[OK] Status desconhecido bloqueado por seguranca")

    # Teste 8: novo atendimento independente.

    novo_atendimento = criar_atendimento()

    resposta = processar_triagem(

        "Estou com problemas na minha fatura.",

        novo_atendimento

    )

    assert resposta is not None

    assert novo_atendimento["status"] == STATUS_TRIAGEM

    assert novo_atendimento["categoria"] == "financeiro"

    print("[OK] Novo atendimento funciona normalmente")

    print("\n" + "=" * 50)
    print("TODOS OS TESTES FORAM APROVADOS")
    print("=" * 50)


def executar_modo_interativo():

    atendimento = criar_atendimento()

    print("=" * 50)
    print("BLIP - SIMULADOR DE TRIAGEM INTELIGENTE")
    print("=" * 50)

    print("Comandos disponiveis:")
    print("sair, limpar, status, dados, resumo")
    print()

    while True:

        mensagem = input("Cliente: ").strip()

        if not mensagem:

            continue

        comando = mensagem.lower()

        if comando == "sair":

            break

        if comando == "limpar":

            atendimento = criar_atendimento()

            print("Atendimento reiniciado.")

            continue

        if comando == "status":

            print(atendimento["status"])

            continue

        if comando == "dados":

            print(json.dumps(

                atendimento,

                ensure_ascii=False,

                indent=4

            ))

            continue

        if comando == "resumo":

            print(

                atendimento["resumo"]

                or "Resumo ainda nao disponivel."

            )

            continue

        resposta = processar_triagem(

            mensagem,

            atendimento

        )

        if resposta:

            print("Blip:", resposta)

        else:

            print("[Bot em silencio]")


if __name__ == "__main__":

    import sys

    if "--teste" in sys.argv:

        testar_protecao_atendimento()

    else:

        executar_modo_interativo()
