import re
import unicodedata


CATEGORIAS = {

    "financeiro": {
        "palavras": [
            "cobranca", "fatura", "boleto",
            "pagamento", "financeiro", "reembolso"
        ],
        "perguntas": [
            "Qual é a sua dúvida sobre a cobrança?",
            "Qual é o período da cobrança em questão?",
            "Poderia informar mais detalhes sobre a situação?"
        ]
    },

    "comercial": {
        "palavras": [
            "contratar", "contratacao", "orcamento",
            "proposta", "comercial", "preco", "planos"
        ],
        "perguntas": [
            "Qual solução da Blip você tem interesse em conhecer?",
            "Qual canal de comunicação sua empresa utiliza?",
            "Qual é a principal necessidade da sua empresa?"
        ]
    },

    "integracoes_api": {
        "palavras": [
            "api", "webhook", "integracao",
            "endpoint", "http"
        ],
        "perguntas": [
            "Qual integração está apresentando problemas?",
            "Existe algum código ou mensagem de erro?",
            "Quando o problema começou?",
            "Qual é o impacto dessa falha na sua operação?"
        ]
    },

    "chatbot_automacao": {
        "palavras": [
            "chatbot", "bot", "automacao",
            "fluxo", "builder"
        ],
        "perguntas": [
            "Em qual canal o chatbot está apresentando problemas?",
            "Qual comportamento inesperado está acontecendo?",
            "Quando o problema começou?",
            "Existe alguma mensagem de erro?",
            "Qual é o impacto na sua operação?"
        ]
    },

    "whatsapp": {
        "palavras": [
            "whatsapp", "waba", "template"
        ],
        "perguntas": [
            "Qual problema está acontecendo no WhatsApp?",
            "Quando o problema começou?",
            "Existe alguma mensagem de erro?",
            "Todos os seus clientes estão sendo afetados?"
        ]
    },

    "outros_canais": {
        "palavras": [
            "instagram", "messenger",
            "telegram", "rcs"
        ],
        "perguntas": [
            "Qual problema está acontecendo nesse canal?",
            "Quando o problema começou?",
            "Existe alguma mensagem de erro?",
            "Qual é o impacto na sua operação?"
        ]
    },

    "inteligencia_artificial": {
        "palavras": [
            "inteligencia artificial", "ia",
            "llm", "modelo de linguagem"
        ],
        "perguntas": [
            "Qual funcionalidade de inteligência artificial você utiliza?",
            "Qual comportamento inesperado está acontecendo?",
            "Quando você identificou esse problema?"
        ]
    },

    "atendimento_humano": {
        "palavras": [
            "fila", "distribuicao",
            "blip desk", "desk", "atendentes"
        ],
        "perguntas": [
            "Qual dificuldade está acontecendo no atendimento?",
            "Todos os atendentes estão sendo afetados?",
            "Quando o problema começou?"
        ]
    },

    "acesso_plataforma": {
        "palavras": [
            "login", "acesso", "senha",
            "autenticacao", "entrar na plataforma"
        ],
        "perguntas": [
            "Qual dificuldade você encontra ao acessar a plataforma?",
            "Existe alguma mensagem de erro?",
            "Quando o problema começou?"
        ]
    },

    "outros": {
        "palavras": [],
        "perguntas": [
            "Poderia me informar qual problema está enfrentando?",
            "Qual funcionalidade da Blip está relacionada à solicitação?",
            "Poderia informar mais detalhes sobre a situação?"
        ]
    }
}


def normalizar(texto):

    texto = unicodedata.normalize("NFKD", texto)

    texto = "".join(
        caractere
        for caractere in texto
        if not unicodedata.combining(caractere)
    )

    texto = texto.lower()

    texto = re.sub(r"[^a-z0-9\s]", " ", texto)

    return " ".join(texto.split())


def classificar_chamado(mensagem):

    texto = normalizar(mensagem)

    melhor_categoria = "outros"

    maior_pontuacao = 0

    for categoria, dados in CATEGORIAS.items():

        pontuacao = 0

        for palavra in dados["palavras"]:

            padrao = (
                r"\b" +
                re.escape(palavra) +
                r"\b"
            )

            if re.search(padrao, texto):

                pontuacao += 1

        if pontuacao > maior_pontuacao:

            maior_pontuacao = pontuacao

            melhor_categoria = categoria

    return melhor_categoria


def obter_perguntas(categoria):

    dados = CATEGORIAS.get(
        categoria,
        CATEGORIAS["outros"]
    )

    return dados["perguntas"].copy()


if __name__ == "__main__":

    print("=" * 45)
    print("BLIP - CLASSIFICADOR DE CHAMADOS")
    print("=" * 45)

    print("Digite 'sair' para encerrar.\n")

    while True:

        mensagem = input("Cliente: ").strip()

        if mensagem.lower() == "sair":

            break

        if not mensagem:

            continue

        categoria = classificar_chamado(mensagem)

        perguntas = obter_perguntas(categoria)

        print(f"\nCategoria: {categoria}")

        print("\nPerguntas disponíveis:")

        for numero, pergunta in enumerate(
            perguntas,
            start=1
        ):

            print(f"{numero}. {pergunta}")

        print()