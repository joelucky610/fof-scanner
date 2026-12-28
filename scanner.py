import os, json, urllib.request, urllib.parse

BASE="https://api.bybit.com"
def get(path, params):
    url=BASE+path+"?"+urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.load(r)["result"]

def send(msg):
    print(msg)
    token=os.getenv("TELEGRAM_TOKEN"); chat=os.getenv("TELEGRAM_CHAT_ID")
    if token and chat:
        data=urllib.parse.urlencode({"chat_id":chat,"text":msg}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=20)

tickers=get("/v5/market/tickers",{"category":"linear"})["list"]
alerts=[]
for t in tickers:
    sym=t["symbol"]
    if not sym.endswith("USDT"): continue
    turnover=float(t.get("turnover24h") or 0)
    if turnover < 5000000: continue
    funding=float(t.get("fundingRate") or 0)
    price=float(t["lastPrice"])
    # quick funding pre-filter: FOF normal or EFOP extreme
    if not ((0 <= funding <= 0.00015) or abs(funding) >= 0.001):
        continue
    try:
        oi=get("/v5/market/open-interest",{"category":"linear","symbol":sym,"intervalTime":"1h","limit":13})["list"]
        kl=get("/v5/market/kline",{"category":"linear","symbol":sym,"interval":"60","limit":13})["list"]
    except Exception as e:
        continue
    if len(oi)<13 or len(kl)<13: continue
    oi_now=float(oi[0]["openInterest"]); oi_1h=float(oi[1]["openInterest"]); oi_12h=float(oi[12]["openInterest"])
    oi_chg_1h=(oi_now-oi_1h)/oi_1h*100
    oi_chg_12h=(oi_now-oi_12h)/oi_12h*100
    highs=[float(k[2]) for k in kl]; lows=[float(k[3]) for k in kl]
    range12=(max(highs)-min(lows))/min(lows)*100
    price_1h=(float(kl[0][4])-float(kl[1][4]))/float(kl[1][4])*100
    resistance=max(highs); support=min(lows)
    kind=None
    if 0 <= funding <= 0.00015 and range12 < 7 and oi_chg_1h >= 5 and abs(price_1h) < 3:
        kind="FOF IGNITION"
    elif funding <= -0.001 and range12 < 7 and oi_chg_12h <= 2:
        kind="EFOP PUMP"
    elif funding >= 0.001 and range12 < 7 and oi_chg_12h <= 2:
        kind="EFOP DUMP"
    if kind:
        alerts.append(f"{kind} {sym}\nPrice: {price}\nFunding: {funding*100:.4f}%\nOI 1h: {oi_chg_1h:.2f}% | OI 12h: {oi_chg_12h:.2f}%\nRange 12h: {range12:.2f}%\nSupport: {support} | Resistance: {resistance}")

send("\n\n".join(alerts) if alerts else "No FOF/EFOP coin now")
