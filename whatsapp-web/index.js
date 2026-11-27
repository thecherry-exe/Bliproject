
const {
    default: makeWASocket,
    useMultiFileAuthState,
    DisconnectReason,
    normalizeMessageContent
} = require("@whiskeysockets/baileys");

const qrcode = require("qrcode-terminal");
const path = require("path");

const URL_PYTHON = "http://127.0.0.1:5000/mensagem";


async function iniciarBot() {

    const pastaSessao = path.join(__dirname, "sessao");

    const { state, saveCreds } =
        await useMultiFileAuthState(pastaSessao);

    const sock = makeWASocket({
        auth: state
    });

    sock.ev.on("creds.update", saveCreds);

    sock.ev.on("connection.update", (update) => {

        const { connection, qr, lastDisconnect } = update;

        if (qr) {

            console.log("Escaneie o QR Code:");

            qrcode.generate(qr, { small: true });
        }

        if (connection === "open") {

            console.log("Blip conectado ao WhatsApp!");
            console.log("Aguardando mensagens...");
        }

        if (connection === "close") {

            const motivo =
                lastDisconnect?.error?.output?.statusCode;

            if (motivo !== DisconnectReason.loggedOut) {

                setTimeout(() => {
                    iniciarBot().catch(console.error);
                }, 3000);

            } else {

                console.log("Sessão desconectada.");
            }
        }
    });


    sock.ev.on("messages.upsert", async ({ messages, type }) => {

        if (type !== "notify") return;

        for (const msg of messages) {

            const telefone = msg.key?.remoteJid;
            const messageId = msg.key?.id;

            if (!telefone || !messageId || msg.key?.fromMe) continue;

            if (
                !telefone.endsWith("@s.whatsapp.net") &&
                !telefone.endsWith("@lid")
            ) continue;

            if (!msg.message) continue;

            const conteudo =
                normalizeMessageContent(msg.message);

            if (!conteudo || conteudo.protocolMessage) continue;

            const texto =
                conteudo.conversation ||
                conteudo.extendedTextMessage?.text ||
                conteudo.imageMessage?.caption ||
                conteudo.videoMessage?.caption ||
                "[Mensagem sem texto]";

            console.log("\n==========================");
            console.log("MENSAGEM RECEBIDA");
            console.log("Contato:", telefone);
            console.log("Texto:", texto);

            try {

                const respostaPython = await fetch(URL_PYTHON, {

                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({
                        message_id: messageId,
                        telefone: telefone,
                        texto: texto
                    })
                });

                if (!respostaPython.ok) {

                    throw new Error(
                        "Python retornou HTTP " +
                        respostaPython.status
                    );
                }

                const dados = await respostaPython.json();

                if (dados.status === "duplicada") {

                    console.log("Mensagem duplicada ignorada.");

                } else if (dados.resposta) {

                    await sock.sendMessage(telefone, {
                        text: dados.resposta
                    });

                    console.log("Boas-vindas enviadas!");

                } else {

                    console.log("Mensagem registrada.");
                    console.log("Atendimento já em andamento.");
                }

            } catch (erro) {

                console.error(
                    "Erro no processamento:",
                    erro.message
                );
            }

            console.log("==========================\n");
        }
    });
}


iniciarBot().catch(console.error);
