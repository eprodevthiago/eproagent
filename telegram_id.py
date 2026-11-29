
import os
import json
import urllib.request
from dotenv import load_dotenv

load_dotenv()

token = os.environ["TELEGRAM_BOT_TOKEN"]

url = f"https://api.telegram.org/bot{token}/getUpdates"

with urllib.request.urlopen(url, timeout=30) as response:
    data = json.load(response)

for update in data.get("result", []):
    chat = update.get("message", {}).get("chat", {})

    if chat:
        print("Nome:", chat.get("first_name"))
        print("CHAT ID:", chat.get("id"))
        print("Tipo:", chat.get("type"))
        print("-" * 40)

if not data.get("result"):
    print("Envie uma mensagem ao bot e tente novamente.")
