
import logging

from threading import Lock

from flask import (
    Flask,
    request,
    jsonify,
    render_template
)

from database import (
    criar_tabelas,
    processar_mensagem
)

from chamados import (
    criar_tabela_chamados,
    listar_chamados,
    consultar_chamado,
    assumir_chamado
)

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

        "memoria_permanente": True,

        "painel_atendimento": True,

        "consulta_individual": True,

        "interface_detalhes": True,

        "assumir_chamado": True

    })


@app.route("/painel", methods=["GET"])
def painel():

    return render_template("painel.html")


@app.route("/detalhes", methods=["GET"])
def pagina_detalhes():

    resposta = app.make_response(
        render_template("detalhes.html")
    )

    resposta.headers["Cache-Control"] = "no-store"

    return resposta


@app.route("/api/chamados", methods=["GET"])
def consultar_chamados():

    try:

        status = request.args.get("status")

        status_permitidos = {

            "em_triagem",

            "aguardando_humano",

            "em_atendimento",

            "finalizado"

        }

        if status and status not in status_permitidos:

            return jsonify({

                "erro": "Status inválido"

            }), 400

        chamados = listar_chamados(
            status=status
        )

        resposta = jsonify(chamados)

        resposta.headers["Cache-Control"] = "no-store"

        return resposta, 200

    except Exception:

        app.logger.exception(
            "Erro ao consultar chamados"
        )

        return jsonify({

            "erro": "Não foi possível consultar os chamados"

        }), 500


@app.route(
    "/api/chamados/<chamado_id>",
    methods=["GET"]
)
def detalhes_chamado(chamado_id):

    try:

        chamado = consultar_chamado(
            chamado_id
        )

        if chamado is None:

            return jsonify({

                "erro": "Chamado não encontrado"

            }), 404

        resposta = jsonify(chamado)

        resposta.headers["Cache-Control"] = "no-store"

        return resposta, 200

    except Exception:

        app.logger.exception(
            "Erro ao consultar detalhes do chamado"
        )

        return jsonify({

            "erro": "Não foi possível consultar o chamado"

        }), 500


@app.route(
    "/api/chamados/<chamado_id>/assumir",
    methods=["POST"]
)
def assumir_atendimento(chamado_id):

    try:

        # Utilizar o mesmo bloqueio do processamento
        # de mensagens para evitar conflitos.

        with bloqueio_atendimento:

            resultado = assumir_chamado(
                chamado_id
            )

            if not resultado["sucesso"]:

                codigo = resultado.get("codigo")

                if codigo == "nao_encontrado":

                    return jsonify(resultado), 404

                if codigo in (
                    "status_invalido",
                    "conflito"
                ):

                    return jsonify(resultado), 409

                if codigo == "dados_inconsistentes":

                    app.logger.error(
                        "Dados inconsistentes no chamado %s",
                        chamado_id
                    )

                    return jsonify(resultado), 500

                return jsonify(resultado), 400

            app.logger.info(

                "Chamado %s assumido para atendimento humano",

                chamado_id

            )

            resposta = jsonify(resultado)

            resposta.headers["Cache-Control"] = "no-store"

            return resposta, 200

    except Exception:

        app.logger.exception(
            "Erro ao assumir chamado"
        )

        return jsonify({

            "sucesso": False,

            "erro": "Não foi possível assumir o chamado."

        }), 500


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

            # Registrar mensagem e verificar duplicidade.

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

            # Preservar as boas-vindas.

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

    print("=" * 50)
    print("BLIP - SERVIDOR DE TRIAGEM INTELIGENTE")
    print("=" * 50)

    print("Servidor Flask: ATIVO")
    print("Triagem inteligente: ATIVA")
    print("Memoria permanente: ATIVA")
    print("Inteligencia artificial: Ollama")
    print("Painel de atendimento: ATIVO")
    print("Consulta individual: ATIVA")
    print("Interface de detalhes: ATIVA")
    print("API de assumir chamado: ATIVA")

    print("\nACESSOS DISPONIVEIS")

    print("Servidor: http://127.0.0.1:5000")
    print("Painel:   http://127.0.0.1:5000/painel")
    print("API:      http://127.0.0.1:5000/api/chamados")
    print("Detalhes: http://127.0.0.1:5000/detalhes?id=ID")

    print("\nAguardando mensagens...")
    print("=" * 50)

    app.run(

        host="127.0.0.1",

        port=5000,

        debug=False

    )
