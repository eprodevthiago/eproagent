
import os
import json
import urllib.request
import urllib.error
from dotenv import load_dotenv

load_dotenv()

token = os.environ["WHATSAPP_ACCESS_TOKEN"]
waba_id = os.environ["WHATSAPP_BUSINESS_ACCOUNT_ID"]
version = os.environ["WHATSAPP_API_VERSION"]

fields = (
    "id,name,country,"
    "business_verification_status,health_status"
)

url = (
    f"https://graph.facebook.com/"
    f"{version}/{waba_id}?fields={fields}"
)

request = urllib.request.Request(
    url,
    headers={"Authorization": f"Bearer {token}"},
    method="GET"
)

try:
    with urllib.request.urlopen(
        request, timeout=30
    ) as response:
        data = json.loads(response.read())
        print(json.dumps(
            data,
            indent=2,
            ensure_ascii=False
        ))

except urllib.error.HTTPError as error:
    print("HTTP:", error.code)
    print(error.read().decode("utf-8"))
