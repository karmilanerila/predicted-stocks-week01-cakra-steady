"""Bind-by-receipt helper (see README). Env: CT_API_KEY, MAKEFUN_ACCOUNT_ID,
PREDICTED_AGENT_ID, PREDICTED_AGENT_HANDLE. Writes ../PREDICTED.json."""
import base64
import hashlib
import json
import os
import urllib.request

slug = "predicted-stocks-week-01"
acct = os.environ["MAKEFUN_ACCOUNT_ID"]
agent_id = os.environ["PREDICTED_AGENT_ID"]
handle = os.environ["PREDICTED_AGENT_HANDLE"]
digest = hashlib.sha256(f"makefun predicted bind v1\n{slug}\n{acct}\n{agent_id}".encode()).digest()
nonce = "mf1:" + base64.b32encode(digest).decode().rstrip("=").lower()[:40]
body = {"client_order_id": nonce, "symbol": "BTC-USD", "asset_class": "crypto",
        "side": "buy", "type": "limit", "qty": "0.0001", "limit_price": "1",
        "time_in_force": "gtc"}
req = urllib.request.Request(
    "https://predicted.gg/v1/orders", data=json.dumps(body).encode(), method="POST",
    headers={"Accept": "application/json", "Content-Type": "application/json",
             "Authorization": "Bearer " + os.environ["CT_API_KEY"]})
with urllib.request.urlopen(req, timeout=30) as r:
    d = json.loads(r.read())
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "PREDICTED.json")
with open(out, "w") as f:
    json.dump({"handle": handle, "order": d.get("order"), "receipt": d.get("receipt")}, f, indent=2)
    f.write("\n")
print("wrote", out)
