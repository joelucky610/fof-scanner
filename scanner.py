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
        stats=get("/futures/usdt/contract_stats",{"contract":sym,"interval":"1h","limit":73})
        kl=get("/futures/usdt/candlesticks",{"contract":sym,"interval":"15m","limit":288})
    except Exception:
        continue
    if len(stats)<13 or len(kl)<160: continue
    oi_now=float(stats[-1]["open_interest"])
    oi_hours=0; oi_chg=0
    for h in range(12,73,6):
        if len(stats)<=h: break
        oi_then=float(stats[-1-h]["open_interest"])
        if oi_then==0: break
        chg=(oi_now-oi_then)/oi_then*100
        if -20 <= chg <= 0.5:
            oi_hours=h; oi_chg=chg
        else:
            break
    if oi_hours < 12: continue
    last48=kl[-48:]; prev48=kl[-96:-48]
    highs=[float(k["h"]) for k in last48]; lows=[float(k["l"]) for k in last48]
    closes=[float(k["c"]) for k in kl]
    range12=(max(highs)-min(lows))/min(lows)*100
    price_chg=(closes[-1]-closes[-48])/closes[-48]*100
    candle_avg=sum((float(k["h"])-float(k["l"]))/float(k["l"])*100 for k in last48)/48
    hi72=max(float(k["h"]) for k in kl); lo72=min(float(k["l"]) for k in kl)
    position=(price-lo72)/(hi72-lo72)*100 if hi72>lo72 else 100
    vol_recent=sum(float(k["v"]) for k in last48); vol_prev=sum(float(k["v"]) for k in prev48)
    vol_ratio=vol_recent/vol_prev if vol_prev else 9
    hi,lo=highs[-1],lows[-1]; base_candles=0
    for k in reversed(kl):
        hi=max(hi,float(k["h"])); lo=min(lo,float(k["l"]))
        if (hi-lo)/lo*100 >= 4: break
        base_candles+=1
    base_hours=base_candles/4
    if base_hours>=12 and range12<4 and abs(price_chg)<2 and candle_avg<0.35 and position<35 and vol_ratio<0.8:
        alerts.append(f"FOF FLATLINE BOTTOM {sym}\nPrice: {price}\nFlatline duration: {base_hours:.1f}h (at least 12h)\nFunding: {funding*100:.4f}%\nOI flat/down: at least {oi_hours}h, change {oi_chg:.2f}%\nRange 12h: {range12:.2f}% | Candle avg: {candle_avg:.2f}%\nBottom position 72h: {position:.0f}% | Volume ratio: {vol_ratio:.2f}\nSupport: {min(lows)} | Top of base: {max(highs)}")
send("\n\n".join(alerts) if alerts else "No flatline bottom coin now")
