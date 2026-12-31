import json, os, urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://api.gateio.ws/api/v4"

# Stock, oil, gold, forex, index tokens - REMOVE
BLACKLIST = {
"NOK","TENCENT","ASML","HYUNDAI","MSFT","NFLX","AAPL","TSLA","NVDA","AMZN",
"GOOGL","GOOG","META","AMD","INTC","MU","QCOM","AVGO","PLTR","COIN","MSTR",
"HOOD","BABA","TSM","ORCL","CRM","ADBE","PYPL","UBER","ABNB","SHOP","SQ",
"XAU","XAG","GOLD","SILVER","WTI","BRENT","OIL","NATGAS","COPPER","USOIL","UKOIL",
"SPX","NDX","DJI","US30","US500","NAS100","EUR","GBP","JPY","AUD","CAD","CHF",
"HK50","JP225","GER40","UK100","A50","CHINA50"
}

def get(path):
    req = urllib.request.Request(BASE + path, headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def check(t):
    s = t["contract"]
    try:
        k = get(f"/futures/usdt/candlesticks?contract={s}&interval=15m&limit=48")
        if len(k) < 48: return None
        highs=[float(x["h"]) for x in k]; lows=[float(x["l"]) for x in k]; closes=[float(x["c"]) for x in k]
        price_range=(max(highs)-min(lows))/min(lows)*100
        drift=abs(closes[-1]-closes[0])/closes[0]*100
        if price_range>4 or drift>2.5: return None
        stats=get(f"/futures/usdt/contract_stats?contract={s}&interval=1h&limit=24")
        vals=[]
        for x in stats:
            v=x.get("open_interest_usd") or x.get("open_interest")
            if v: vals.append(float(v))
        if len(vals)<20: return None
        oi_range=(max(vals)-min(vals))/(sum(vals)/len(vals))*100
        if oi_range>10: return None
        return (price_range+oi_range,s,float(t["last"]),float(t["change_percentage"]),price_range,oi_range,vals[-1])
    except Exception as e:
        print(s,e); return None

tickers=get("/futures/usdt/tickers")
cands=[]
for t in tickers:
    try:
        name=t["contract"].replace("_USDT","")
        ch=float(t["change_percentage"])
        vol=float(t.get("volume_24h_quote") or t.get("quote_volume") or 0)
        if name in BLACKLIST: continue
        if t["contract"].endswith("_USDT") and -3<=ch<=3 and 50000<=vol<=5000000:
            cands.append(t)
    except Exception:
        pass

print(f"Checking {len(cands)} crypto candidates")
with ThreadPoolExecutor(max_workers=10) as ex:
    found=sorted([x for x in ex.map(check,cands) if x])

if found:
    lines=["GATE.IO CRYPTO FLAT PRICE + FLAT OI:"]
    for _,s,p,ch,pr,oir,oi in found[:10]:
        lines.append(f"{s} ${p} | 24h {ch:+.2f}% | price range {pr:.2f}% | OI range {oir:.2f}% | OI {oi:,.0f}")
    msg="\n".join(lines)
else:
    msg="No flat price + flat OI crypto found on Gate.io."
print(msg)

token,chat=os.getenv("TELEGRAM_TOKEN"),os.getenv("TELEGRAM_CHAT_ID")
if token and chat:
    data=json.dumps({"chat_id":chat,"text":msg}).encode()
    req=urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",data=data,headers={"Content-Type":"application/json"})
    urllib.request.urlopen(req,timeout=20)
