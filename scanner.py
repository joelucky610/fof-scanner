import json, os, urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://api.bybit.com"

def get(path):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)["result"]["list"]

def check(t):
    s = t["symbol"]
    try:
        k = get(f"/v5/market/kline?category=linear&symbol={s}&interval=15&limit=48")
        if len(k) < 48: return None
        highs = [float(x[2]) for x in k]; lows = [float(x[3]) for x in k]
        closes = [float(x[4]) for x in k]
        price_range = (max(highs) - min(lows)) / min(lows) * 100
        drift = abs(closes[0] - closes[-1]) / closes[-1] * 100
        if price_range > 4 or drift > 2.5: return None

        oi = get(f"/v5/market/open-interest?category=linear&symbol={s}&intervalTime=1h&limit=24")
        if len(oi) < 20: return None
        vals = [float(x["openInterest"]) for x in oi]
        oi_range = (max(vals) - min(vals)) / (sum(vals)/len(vals)) * 100
        if oi_range > 10: return None

        return (price_range + oi_range, s, float(t["lastPrice"]),
                float(t["price24hPcnt"])*100, price_range, oi_range, vals[0])
    except Exception:
        return None

tickers = get("/v5/market/tickers?category=linear")
cands = [t for t in tickers if t["symbol"].endswith("USDT")
         and -3 <= float(t["price24hPcnt"])*100 <= 3
         and 50000 <= float(t["turnover24h"]) <= 5000000]

with ThreadPoolExecutor(max_workers=10) as ex:
    found = sorted([x for x in ex.map(check, cands) if x])

if found:
    lines = ["FLAT PRICE + FLAT OI FOUND:"]
    for _, s, p, ch, pr, oir, oi in found[:10]:
        lines.append(f"{s} ${p} | 24h {ch:+.2f}% | price range {pr:.2f}% | OI range {oir:.2f}% | OI {oi:,.0f}")
    msg = "\n".join(lines)
else:
    msg = "No flat price + flat OI coin found."
print(msg)

token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
if token and chat:
    data = json.dumps({"chat_id": chat, "text": msg}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",
        data=data, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=20)
