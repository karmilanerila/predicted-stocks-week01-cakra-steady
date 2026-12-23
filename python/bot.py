"""Cakra Steady Week - live bot for predicted-stocks-week-01 (stdlib only).

Objective: maximize annualized MPPM(gamma=10) over five NYSE sessions.
Gamma=10 heavily penalizes variance, so the book is a diversified,
moderate-exposure ETF basket (~55% of equity) with a 20-day trend guard
per symbol and an equity drawdown guard, instead of concentrated bets.

Runs outside the make.fun sandbox against predicted.gg paper markets.
Env: CT_API_KEY, RACE_COMMIT8 (first 8 hex of submitted commit),
optional PREDICTED_API_URL, BOT_STATE_PATH, POLL_SEC, ONCE=1.
Every race order is tagged client_order_id mf1.<commit8>.<n> with a
persisted sequence so restarts never reuse an id.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, time as dtime
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
BASE = os.environ.get("PREDICTED_API_URL", "https://predicted.gg").rstrip("/")
KEY = os.environ["CT_API_KEY"]
COMMIT8 = os.environ["RACE_COMMIT8"].lower()
STATE_PATH = os.environ.get("BOT_STATE_PATH", "bot-state.json")
POLL = int(os.environ.get("POLL_SEC", "300"))

# target weights (fraction of equity); total 0.55 before guards
WEIGHTS = {"SPY": 0.18, "QQQ": 0.12, "DIA": 0.10, "XLP": 0.075, "XLV": 0.075}
SESSIONS = {date(2026, 12, 23), date(2026, 12, 24), date(2026, 12, 28),
            date(2026, 12, 29), date(2026, 12, 30)}
EARLY_CLOSE = {date(2026, 12, 24): dtime(13, 0)}
FINAL_DAY = date(2026, 12, 30)


def log(msg):
    print(f"[{datetime.now(ET).isoformat()}] {msg}", flush=True)


def api(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={
        "Accept": "application/json", "Content-Type": "application/json",
        "Authorization": "Bearer " + KEY,
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"})
    last_exc = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError:
            raise
        except Exception as e:  # transient disconnects seen on predicted.gg
            last_exc = e
            time.sleep(2 * (attempt + 1))
    raise last_exc


def yahoo(symbol):
    """Return (last_price, sma20_of_prior_closes) from Yahoo daily chart."""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1d&range=3mo"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        doc = json.loads(r.read())
    result = doc["chart"]["result"][0]
    closes = [c for c in result["indicators"]["quote"][0]["close"] if c]
    last = float(result["meta"].get("regularMarketPrice") or closes[-1])
    sma20 = sum(closes[-21:-1]) / len(closes[-21:-1]) if len(closes) >= 21 else last
    return last, sma20


def load_state():
    try:
        return json.load(open(STATE_PATH))
    except Exception:
        return {"seq": 0, "peak_equity": 0.0, "stage": 0, "stage_at": 0,
                "halted_day": "", "fills_seen": 0}


def save_state(st):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f)
    os.replace(tmp, STATE_PATH)


def place(st, symbol, side, notional=None, qty=None):
    st["seq"] += 1
    coid = f"mf1.{COMMIT8}.{st['seq']}"
    body = {"client_order_id": coid, "symbol": symbol, "asset_class": "stock",
            "side": side, "type": "market", "time_in_force": "day"}
    if notional is not None:
        body["notional"] = f"{notional:.2f}"
    if qty is not None:
        body["qty"] = f"{qty:.6f}"
    try:
        code, d = api("POST", "/v1/orders", body)
    except urllib.error.HTTPError as e:
        log(f"ORDER REJECT {coid} {side} {symbol} HTTP {e.code} {e.read().decode(errors='replace')[:200]}")
        save_state(st)
        return False
    order = d.get("order") or {}
    log(f"ORDER {coid} {side} {symbol} notional={notional} qty={qty} "
        f"http={code} status={order.get('status')} filled_qty={order.get('filled_qty')}")
    save_state(st)
    return True


def cycle(st):
    now = datetime.now(ET)
    today = now.date()
    if today not in SESSIONS:
        log(f"not a session day ({today}); idle")
        return
    close_t = EARLY_CLOSE.get(today, dtime(16, 0))
    flatten = today == FINAL_DAY and now.time() >= dtime(15, 30)
    if now.time() < dtime(9, 35) or (now.time() >= close_t and not flatten):
        log(f"outside trade window {now.time()} close={close_t}; idle")
        return
    if st.get("halted_day") == str(today) and not flatten:
        log("halted for today by drawdown guard; idle")
        return

    _, acct = api("GET", "/v1/account")
    equity = float(acct.get("equity") or 0)
    if equity <= 0:
        # fall back to domain equity
        for dom in acct.get("domains", []):
            if dom.get("domain") == "equities_options":
                equity = float(dom.get("domain_equity") or 0)
    if equity <= 0:
        log(f"equity unavailable: {json.dumps(acct)[:200]}")
        return
    st["peak_equity"] = max(st["peak_equity"], equity)
    dd = 1 - equity / st["peak_equity"] if st["peak_equity"] else 0.0

    _, pos_doc = api("GET", "/v1/positions")
    positions = {}
    for item in pos_doc.get("items", []):
        positions[item["symbol"]] = item

    # staged initial build: 55% of target first, full target >=20 min later.
    # This yields >=10 fills on day one (5 symbols x 2 tranches) without churn.
    stage_factor = 1.0
    if st["stage"] == 0:
        stage_factor = 0.55
        st["stage"] = 1
        st["stage_at"] = time.time()
    elif st["stage"] == 1 and time.time() - st["stage_at"] < 1200:
        stage_factor = 0.55
    elif st["stage"] == 1:
        st["stage"] = 2

    dd_factor = 1.0
    if dd > 0.02 and not flatten:
        dd_factor = 0.0
        st["halted_day"] = str(today)
        log(f"DRAWDOWN {dd:.2%} > 2%: flatten and halt today")
    elif dd > 0.012:
        dd_factor = 0.5
        log(f"drawdown {dd:.2%} > 1.2%: halve targets")

    log(f"equity={equity:.2f} peak={st['peak_equity']:.2f} dd={dd:.2%} "
        f"stage_factor={stage_factor} dd_factor={dd_factor} flatten={flatten} "
        f"positions={ {s: p.get('qty') for s, p in positions.items()} }")

    for symbol, weight in WEIGHTS.items():
        try:
            price, sma20 = yahoo(symbol)
        except Exception as e:
            log(f"price feed error {symbol}: {e}; skip")
            continue
        trend_factor = 1.0 if price >= sma20 else 0.5
        target = 0.0 if flatten else equity * weight * trend_factor * dd_factor * stage_factor
        pos = positions.get(symbol, {})
        qty = float(pos.get("qty") or 0)
        mark = float(pos.get("mark_price") or price)
        current = qty * mark
        delta = target - current
        log(f"{symbol} price={price:.2f} sma20={sma20:.2f} trend={trend_factor} "
            f"target={target:.0f} current={current:.0f} delta={delta:.0f}")
        if abs(delta) < max(750.0, equity * 0.0075):
            continue
        if delta > 0:
            place(st, symbol, "buy", notional=delta)
        elif qty > 0:
            sell_qty = min(qty, abs(delta) / price)
            if sell_qty > 0:
                place(st, symbol, "sell", qty=sell_qty)
    save_state(st)


def main():
    st = load_state()
    log(f"bot start commit8={COMMIT8} seq={st['seq']} weights={WEIGHTS}")
    while True:
        try:
            cycle(st)
        except Exception as e:
            log(f"cycle error: {type(e).__name__}: {e}")
        if os.environ.get("ONCE") == "1":
            break
        time.sleep(POLL)


if __name__ == "__main__":
    sys.exit(main())
