
import os
import json
import hmac
import hashlib

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import PlainTextResponse
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(
    title="EproAgent Webhook",
    docs_url=None,
    redoc_url=None,
    openapi_url=None
)

VERIFY_TOKEN = os.environ["WHATSAPP_VERIFY_TOKEN"]
APP_SECRET = os.environ["META_APP_SECRET"]

if not VERIFY_TOKEN or not APP_SECRET:
    raise RuntimeError("Configure as credenciais do webhook.")


@app.get("/webhook")
async def verify_webhook(request: Request):

    params = request.query_params

    mode = params.get("hub.mode", "")
    token = params.get("hub.verify_token", "")
    challenge = params.get("hub.challenge", "")

    if (
        mode == "subscribe"
        and hmac.compare_digest(token, VERIFY_TOKEN)
        and challenge
    ):
        print("[WEBHOOK] Verificacao concluida.")
        return PlainTextResponse(challenge)

    raise HTTPException(status_code=403)


@app.post("/webhook")
async def receive_webhook(request: Request):

    body = await request.body()

    signature = request.headers.get(
        "X-Hub-Signature-256", ""
    )

    expected = "sha256=" + hmac.new(
        APP_SECRET.encode(),
        body,
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(signature, expected):
        print("[WEBHOOK] Assinatura invalida.")
        raise HTTPException(status_code=401)

    data = json.loads(body)

    print("\n[WEBHOOK] Evento recebido")

    for entry in data.get("entry", []):
        for change in entry.get("changes", []):

            value = change.get("value", {})

            for status in value.get("statuses", []):
                print("ID:", status.get("id"))
                print("STATUS:", status.get("status"))

                for error in status.get("errors", []):
                    print("ERRO:", error.get("code"))
                    print("MOTIVO:", error.get("title"))
                    print(
                        "DETALHES:",
                        error.get("error_data", {})
                    )

            for message in value.get("messages", []):
                print(
                    "Mensagem recebida:",
                    message.get("type")
                )

    return {"status": "ok"}
