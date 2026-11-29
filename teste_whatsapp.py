
import os
import json
import urllib.request
import urllib.error
from dotenv import load_dotenv

load_dotenv()

token = os.environ["WHATSAPP_ACCESS_TOKEN"]
phone_id = os.environ["WHATSAPP_PHONE_NUMBER_ID"]
recipient = os.environ["WHATSAPP_RECIPIENT"]
version = os.environ["WHATSAPP_API_VERSION"]

url = (
    f"https://graph.facebook.com/"
    f"{version}/{phone_id}/messages"
)

payload = {
    "messaging_product": "whatsapp",
    "recipient_type": "individual",
    "to": recipient,
    "type": "text",
    "text": {
        "body": "EproAgent - Teste de integracao realizado!"
    }
}

request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    },
    method="POST"
)

try:
    with urllib.request.urlopen(
        request, timeout=30
    ) as response:
        print("HTTP:", response.status)
        print(response.read().decode("utf-8"))

except urllib.error.HTTPError as error:
    print("HTTP:", error.code)
    print(error.read().decode("utf-8"))
