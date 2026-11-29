
import os
import sys
import hashlib
import requests

from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

DOWNLOADS = (
    Path.home() / "Downloads" / "EproAgentDemo"
).resolve()

if len(sys.argv) != 2:
    sys.exit("Informe o nome do arquivo PDF.")

arquivo = (DOWNLOADS / sys.argv[1]).resolve()

if not arquivo.is_relative_to(DOWNLOADS):
    sys.exit("Arquivo fora da pasta autorizada.")

if not arquivo.is_file():
    sys.exit(f"Arquivo nao encontrado: {arquivo}")

if arquivo.suffix.lower() != ".pdf":
    sys.exit("Somente arquivos PDF sao permitidos.")

conteudo = arquivo.read_bytes()

if not conteudo.startswith(b"%PDF-"):
    sys.exit("Documento PDF invalido.")

sha256 = hashlib.sha256(conteudo).hexdigest()

legenda = (
    "EPROAGENT | INTELIGENCIA LOGISTICA\n\n"
    "Relatorio operacional de demonstracao.\n\n"
    "Documento localizado e validado "
    "automaticamente pelo Python.\n\n"
    "Desenvolvido pela eprodev."
)

url = (
    f"https://api.telegram.org/bot{TOKEN}"
    "/sendDocument"
)

print("[EPROAGENT] Iniciando envio...")
print("[ARQUIVO]", arquivo.name)
print("[TAMANHO]", len(conteudo), "bytes")
print("[SHA256]", sha256)

try:
    resposta = requests.post(
        url,
        data={
            "chat_id": CHAT_ID,
            "caption": legenda
        },
        files={
            "document": (
                arquivo.name,
                conteudo,
                "application/pdf"
            )
        },
        timeout=60
    )

    dados = resposta.json()

    print("[HTTP]", resposta.status_code)

    if resposta.ok and dados.get("ok"):
        resultado = dados["result"]

        print("[STATUS] ENVIO REAL CONCLUIDO")
        print("[MESSAGE ID]", resultado["message_id"])
        print("[ARQUIVO]", arquivo.name)

    else:
        print("[STATUS] FALHA NO ENVIO")
        print("[ERRO]", dados.get("description"))

except requests.RequestException:
    print("[ERRO] Falha de comunicacao com Telegram.")
    print("Verifique o celular antes de tentar novamente.")
