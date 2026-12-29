import os, json, urllib.request, urllib.parse
BASE="https://api.gateio.ws/api/v4"
BLOCK={"CL","SKHY","XAUT","SPCX","NVDA","SNDK","XAU","QQQ","BZ","MU","TSLA","AAPL","MSFT","AMZN","META","GOOGL","COIN","MSTR","SPY","XAG","USOIL","UKOIL","NGAS"}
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
def ema(vals,n):
    k=2/(n+1); e=vals[0]
    for v in vals[1:]: e=v*k+e*(1-k)
    return e
tickers=get("/futures/usdt/tickers")
alerts=[]
for t in tickers:
    sym=t["contract"]
    if not sym.endswith("_USDT"): continue
    if sym.replace("_USDT","") in BLOCK: continue
    vol=float(t.get("volume_24h_quote") or 0)
    if vol < 3000000: continue
    funding=float(t.get("funding_rate") or 0)
    price=float(t["last"])
    if not (0 < funding <= 0.00005): continue
    try:
        stats=get("/futures/usdt/contract_stats",{"contract":sym,"interval":"1h","limit":13})
        kl=get("/futures/usdt/candlesticks",{"contract":sym,"interval":"15m","limit":288})
    except Exception:
        continue
    if len(stats)<13 or len(kl)<112: continue
    oi_now=float(stats[-1]["open_interest"]); oi_12h=float(stats[0]["open_interest"])
    if oi_12h==0: continue
    oi_chg=(oi_now-oi_12h)/oi_12h*100
    last48=kl[-48:]
    highs=[float(k["h"]) for k in last48]; lows=[float(k["l"]) for k in last48]
    closes=[float(k["c"]) for k in kl]
    resistance=max(highs); support=min(lows)
    range12=(resistance-support)/support*100
    dist=(resistance-price)/price*100
    price_chg=(closes[-1]-closes[-48])/closes[-48]*100
    e7,e14,e28=ema(closes,7),ema(closes,14),ema(closes,28)
    ema_spread=(max(e7,e14,e28)-min(e7,e14,e28))/price*100
    hi,lo=highs[-1],lows[-1]; base_candles=0
    for k in reversed(kl):
        hi=max(hi,float(k["h"])); lo=min(lo,float(k["l"]))
        if (hi-lo)/lo*100 >= 7: break
        base_candles+=1
    base_hours=base_candles/4
    if base_hours>=12 and range12<7 and abs(price_chg)<3 and -15<=oi_chg<=0.5 and 0<=dist<=3.5 and ema_spread<1.2:
        alerts.append(f"FOF DEAD BASE {sym}\nPrice: {price}\nBase duration: {base_hours:.1f}h (at least 12h)\nFunding: {funding*100:.4f}%\nOI flat/down 12h: {oi_chg:.2f}%\nRange 12h: {range12:.2f}% | Price 12h: {price_chg:.2f}%\nEMA spread: {ema_spread:.2f}%\nSupport: {support} | Resistance: {resistance} ({dist:.2f}% away)\nTurnover 24h: {vol/1000000:.1f}M")
send("\n\n".join(alerts) if alerts else "No dead base coin now")
