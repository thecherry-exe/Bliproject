import logging

from threading import Lock

from flask import Flask, request, jsonify

from database import criar_tabelas, processar_mensagem

from chamados import criar_tabela_chamados

from atendimento import processar_atendimento


app = Flask(__name__)

logging.basicConfig(level=logging.INFO)

bloqueio_atendimento = Lock()


MENSAGEM_BOAS_VINDAS = (
    "Olá! Bem vindo a Blip. Recebi sua mensagem! "
    "Em instantes um de nossos Blippers darão "
    "continuidade ao seu chamado.😊"
)


criar_tabelas()

criar_tabela_chamados()


@app.route("/", methods=["GET"])
def inicio():

    return jsonify({
        "sistema": "Chatbot Blip",
        "status": "online",
        "triagem_inteligente": True,
        "memoria_permanente": True
    })


@app.route("/mensagem", methods=["POST"])
def receber_mensagem():

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):

        return jsonify({
            "erro": "Requisição inválida"
        }), 400

    message_id = str(
        dados.get("message_id") or ""
    ).strip()

    telefone = str(
        dados.get("telefone") or ""
    ).strip()

    texto = str(
        dados.get("texto") or ""
    ).strip()

    if not message_id or not telefone or not texto:

        return jsonify({
            "erro": "Dados obrigatórios ausentes"
        }), 400

    try:

        with bloqueio_atendimento:

            # Registrar a mensagem e verificar duplicidade.

            resultado = processar_mensagem(
                message_id,
                telefone,
                texto
            )

            if resultado["duplicada"]:

                return jsonify({
                    "status": "duplicada",
                    "resposta": None
                }), 200

            # Processar a triagem inteligente.

            atendimento = processar_atendimento(
                telefone,
                texto
            )

            resposta = atendimento["resposta"]

            # Preservar as boas-vindas sem reativar
            # chamados aguardando atendimento humano.

            if resultado["novo_atendimento"] and resposta:

                resposta = (
                    MENSAGEM_BOAS_VINDAS
                    + "\n\n"
                    + resposta
                )

            # Registrar informações operacionais.

            app.logger.info(
                "Chamado: %s | Categoria: %s | "
                "Status: %s | Perguntas: %s",
                atendimento["chamado_id"],
                atendimento["categoria"],
                atendimento["status"],
                atendimento["perguntas"]
            )

            return jsonify({
                "status": "sucesso",

                "novo_atendimento":
                    resultado["novo_atendimento"],

                "novo_chamado":
                    atendimento["novo_atendimento"],

                "chamado_id":
                    atendimento["chamado_id"],

                "categoria":
                    atendimento["categoria"],

                "status_atendimento":
                    atendimento["status"],

                "perguntas":
                    atendimento["perguntas"],

                "resposta": resposta

            }), 200

    except Exception:

        app.logger.exception(
            "Erro ao processar atendimento"
        )

        return jsonify({
            "erro": "Erro interno"
        }), 500


if __name__ == "__main__":

    print("=" * 45)
    print("BLIP - SERVIDOR DE TRIAGEM INTELIGENTE")
    print("=" * 45)

    print("Servidor Flask: ATIVO")
    print("Triagem inteligente: ATIVA")
    print("Memoria permanente: ATIVA")
    print("Inteligencia artificial: Ollama")
    print("Aguardando mensagens...")
    print("=" * 45)

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )