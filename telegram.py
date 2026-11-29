"""Telegram delivery, restricted to the configured demonstration chat."""
import hashlib
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import requests

MAX_CAPTION = 1024
TIMEOUT = (20, 60)
ROOT = Path(__file__).resolve().parent


def _error_kind(exc):
    # Never serialize exception messages: requests URLs contain the bot token.
    for typ, label in ((requests.exceptions.SSLError, "TLS"),
                       (requests.exceptions.ProxyError, "PROXY"),
                       (requests.exceptions.ConnectTimeout, "TIMEOUT_CONEXAO"),
                       (requests.exceptions.ReadTimeout, "TIMEOUT_RESPOSTA"),
                       (requests.exceptions.Timeout, "TIMEOUT"),
                       (requests.exceptions.ConnectionError, "CONEXAO"),
                       (requests.exceptions.RequestException, "HTTP_TRANSPORTE")):
        if isinstance(exc, typ):
            return label
    return "RESPOSTA_INVALIDA"


def check_connection():
    """Read-only getMe/getChat. No message or AI request."""
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat.isdecimal() or int(chat) <= 0:
        return {"ok": False, "diagnostico": "CONFIGURACAO_INVALIDA"}
    started = time.monotonic()
    for method, params in (("getMe", {}), ("getChat", {"chat_id": chat})):
        try:
            r = requests.get(f"https://api.telegram.org/bot{token}/{method}",
                             params=params, timeout=TIMEOUT, allow_redirects=False)
            data = r.json()
            if not r.ok or data.get("ok") is not True:
                return {"ok": False, "etapa": method, "http": r.status_code,
                        "diagnostico": "API_REJEITOU", "codigo": r.status_code}
            if method == "getChat" and (str(data.get("result", {}).get("id")) != chat or data.get("result", {}).get("type") != "private"):
                return {"ok": False, "etapa": method, "diagnostico": "CHAT_DIVERGENTE"}
        except (requests.RequestException, ValueError, TypeError, AttributeError) as exc:
            return {"ok": False, "etapa": method, "diagnostico": _error_kind(exc)}
    return {"ok": True, "diagnostico": "BOT_E_CHAT_VALIDOS", "tempo_ms": round((time.monotonic()-started)*1000)}


def send_document(path, caption, *, ledger=None):
    """Send once per PDF content + caption + authorized chat.

    An uncertain delivery is never retried automatically.
    """
    if os.getenv("TELEGRAM_SEND_ENABLED", "").lower() != "true":
        return {"status": "ENVIO_DESABILITADO", "mensagem": "Operador deve habilitar envio no .env."}
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat.isdecimal() or int(chat) <= 0:
        raise ValueError("Configure token e Chat ID privado autorizado.")
    if not isinstance(caption, str) or len(caption) > MAX_CAPTION:
        raise ValueError("Legenda invalida ou maior que 1024 caracteres.")
    path = Path(path)
    payload = path.read_bytes()
    if not payload.startswith(b"%PDF-") or len(payload) > 10_000_000:
        raise ValueError("PDF invalido ou acima do limite da demo.")
    digest = hashlib.sha256(payload).hexdigest()
    key = hashlib.sha256((chat + "|" + digest + "|" + caption).encode()).hexdigest()
    ledger = Path(ledger) if ledger is not None else ROOT / "telegram_delivery.sqlite3"
    with closing(sqlite3.connect(ledger)) as con, con:
        con.execute("""CREATE TABLE IF NOT EXISTS deliveries (
            key TEXT PRIMARY KEY, state TEXT NOT NULL, message_id INTEGER
        )""")
        con.execute("BEGIN IMMEDIATE")
        previous = con.execute(
            "SELECT state, message_id FROM deliveries WHERE key=?", (key,)
        ).fetchone()
        if previous:
            return {"status": "DUPLICADO_BLOQUEADO", "estado_anterior": previous[0],
                    "message_id": previous[1], "arquivo": path.name, "sha256": digest}
        con.execute("INSERT INTO deliveries VALUES (?, 'PENDENTE', NULL)", (key,))

    state = "ENVIO_INCERTO"
    message_id = None
    result = {"arquivo": path.name, "sha256": digest}
    started = time.monotonic()
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{token}/sendDocument",
            data={"chat_id": chat, "caption": caption},
            files={"document": (path.name, payload, "application/pdf")},
            timeout=TIMEOUT,
            allow_redirects=False,
        )
        result["http"] = response.status_code
        data = response.json()
        if response.ok and data.get("ok") is True:
            mid = data.get("result", {}).get("message_id")
            if type(mid) is int and mid > 0:
                message_id = mid
                state = "ACEITO_PELO_TELEGRAM"
            else:
                result["diagnostico"] = "SEM_MESSAGE_ID"
                result["mensagem"] = "Resposta sem ID; confira o Telegram."
        elif data.get("ok") is False and 400 <= response.status_code < 500:
            state = "REJEITADO"
            result["codigo"] = response.status_code
            result["diagnostico"] = "API_REJEITOU"
        else:
            result["diagnostico"] = "RESPOSTA_INCONCLUSIVA"
            result["mensagem"] = "Resposta inconclusiva; confira o Telegram."
    except (requests.RequestException, ValueError, TypeError, AttributeError) as exc:
        result["diagnostico"] = _error_kind(exc)
        result["mensagem"] = "Resposta incerta; confira o Telegram antes de qualquer novo envio."
    finally:
        result["tempo_ms"] = round((time.monotonic()-started)*1000)
        with closing(sqlite3.connect(ledger)) as con, con:
            con.execute("UPDATE deliveries SET state=?, message_id=? WHERE key=?",
                        (state, message_id, key))
    return {**result, "status": state, "message_id": message_id}
