import os, json, urllib.request, urllib.parse
BASE="https://api.gateio.ws/api/v4"
def get(path, params=None):
    url=BASE+path
    if params: url+="?"+urllib.parse.urlencode(params)
    req=urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)
def send(msg):
    print(msg)
    token=os.getenv("TELEGRAM_TOKEN"); chat=os.getenv("TELEGRAM_CHAT_ID")
    if token and chat:
        data=urllib.parse.urlencode({"chat_id":chat,"text":msg}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=20)
tickers=get("/futures/usdt/tickers")
alerts=[]
for t in tickers:
    sym=t["contract"]
    if not sym.endswith("_USDT"): continue
    if float(t.get("volume_24h_quote") or 0) < 5000000: continue
    funding=float(t.get("funding_rate") or 0)
    price=float(t["last"])
    if not ((0 <= funding <= 0.00015) or abs(funding) >= 0.001): continue
    try:
        stats=get("/futures/usdt/contract_stats",{"contract":sym,"interval":"1h","limit":13})
        kl=get("/futures/usdt/candlesticks",{"contract":sym,"interval":"1h","limit":13})
    except Exception:
        continue
    if len(stats)<13 or len(kl)<13: continue
    oi_now=float(stats[-1]["open_interest"]); oi_1h=float(stats[-2]["open_interest"]); oi_12h=float(stats[0]["open_interest"])
    if oi_1h==0 or oi_12h==0: continue
    oi_chg_1h=(oi_now-oi_1h)/oi_1h*100
    oi_chg_12h=(oi_now-oi_12h)/oi_12h*100
    highs=[float(k["h"]) for k in kl]; lows=[float(k["l"]) for k in kl]
    range12=(max(highs)-min(lows))/min(lows)*100
    price_1h=(float(kl[-1]["c"])-float(kl[-2]["c"]))/float(kl[-2]["c"])*100
    kind=None
    if 0 <= funding <= 0.00015 and range12 < 7 and oi_chg_1h >= 5 and abs(price_1h) < 3:
        kind="FOF IGNITION"
    elif funding <= -0.001 and range12 < 7 and oi_chg_12h <= 2:
        kind="EFOP PUMP"
    elif funding >= 0.001 and range12 < 7 and oi_chg_12h <= 2:
        kind="EFOP DUMP"
    if kind:
        alerts.append(f"{kind} {sym}\nPrice: {price}\nFunding: {funding*100:.4f}%\nOI 1h: {oi_chg_1h:.2f}% | OI 12h: {oi_chg_12h:.2f}%\nRange 12h: {range12:.2f}%\nSupport: {min(lows)} | Resistance: {max(highs)}")
send("\n\n".join(alerts) if alerts else "No FOF/EFOP coin now")
