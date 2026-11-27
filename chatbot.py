
import logging

from flask import Flask, request, jsonify

from database import criar_tabelas, processar_mensagem


app = Flask(__name__)

logging.basicConfig(level=logging.INFO)


MENSAGEM_BOAS_VINDAS = (
    "Olá! Bem vindo a Blip. Recebi sua mensagem! "
    "Em instantes um de nossos Blippers darão "
    "continuidade ao seu chamado.😊"
)


criar_tabelas()


@app.route("/", methods=["GET"])
def inicio():

    return jsonify({
        "sistema": "Chatbot Blip",
        "status": "online"
    })


@app.route("/mensagem", methods=["POST"])
def receber_mensagem():

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):

        return jsonify({
            "erro": "Requisição inválida"
        }), 400

    message_id = str(dados.get("message_id") or "").strip()
    telefone = str(dados.get("telefone") or "").strip()
    texto = str(dados.get("texto") or "").strip()

    if not message_id or not telefone or not texto:

        return jsonify({
            "erro": "Dados obrigatórios ausentes"
        }), 400

    try:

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

        novo_atendimento = resultado["novo_atendimento"]

        resposta = (
            MENSAGEM_BOAS_VINDAS
            if novo_atendimento
            else None
        )

        app.logger.info(
            "Mensagem registrada | Contato: %s | Novo atendimento: %s",
            telefone,
            novo_atendimento
        )

        return jsonify({
            "status": "sucesso",
            "novo_atendimento": novo_atendimento,
            "resposta": resposta
        }), 200

    except Exception:

        app.logger.exception("Erro ao processar mensagem")

        return jsonify({
            "erro": "Erro interno"
        }), 500


if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
