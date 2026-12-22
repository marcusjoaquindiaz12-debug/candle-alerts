"""Free 5M candles. Each function returns finished bars only: (open_ms, open, high, low, close)."""
import json,time,urllib.request
BAR=300_000

def _get(url,body=None):
    req=urllib.request.Request(url,data=json.dumps(body).encode() if body else None,
        headers={'Content-Type':'application/json','User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req,timeout=20) as r:return json.load(r)

def hyperliquid(coin,interval='5m',bar=BAR,count=4990):
    now=int(time.time()*1000)
    rows=_get('https://api.hyperliquid.xyz/info',{'type':'candleSnapshot','req':{'coin':coin,'interval':interval,'startTime':now-count*bar,'endTime':now}})
    return [(c['t'],float(c['o']),float(c['h']),float(c['l']),float(c['c'])) for c in rows if c['t']+bar<=now]

def hyperliquid_1h(coin):return hyperliquid(coin,'1h',3_600_000,24*200) # the daily rule needs a long run-in for its ATR

def yahoo(symbol):
    now=int(time.time()*1000)
    q=_get(f'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=5m&range=1mo&includePrePost=true')['chart']['result'][0]
    k=q['indicators']['quote'][0]
    return [(t*1000,o,h,l,c) for t,o,h,l,c in zip(q['timestamp'],k['open'],k['high'],k['low'],k['close'])
            if None not in (o,h,l,c) and t%300==0 and t*1000+BAR<=now]
