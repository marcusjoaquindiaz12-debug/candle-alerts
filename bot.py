"""Signal bot: checks free 5M candles and posts orders to Discord. Never places trades.

python bot.py            loop until the day's sessions are over (or --hours)
python bot.py --once     one check
python bot.py --test     post the latest past setup of each market, marked TEST
Webhook: environment variable DISCORD_WEBHOOK. Without it, messages are printed and charts saved to out/.
"""
import argparse,json,os,time,traceback,urllib.request,uuid
from datetime import datetime,timedelta
import engine,feeds,score
from chart import draw,ph
MARKETS={ # name: (feed, symbol, decimals)
 'NAS100':(feeds.hyperliquid,'xyz:XYZ100',1),
 'US30':(feeds.yahoo,'YM=F',0),
 'GOLD':(feeds.hyperliquid,'xyz:GOLD',2)}
STRICT=dict(mid=False,minR=1.0,cap=1.0)
RULES={'NAS100':STRICT,'GOLD':STRICT} # 1H trend on, target exactly 1R; these markets also use engine.day_gate, the rest use the defaults
HOURLY={'NAS100':feeds.hyperliquid_1h,'GOLD':feeds.hyperliquid_1h}
NOTE={'US30':'Price feed is about 10 minutes behind, so check your chart first.'}
STATE='state/sent.json'
STOP_AT=14*60+40 # NY minutes: last order is 12:00 and expires after 30 bars

def post(text,png=None):
    url=os.environ.get('DISCORD_WEBHOOK','').strip()
    if not url:
        print(text)
        if png:
            os.makedirs('out',exist_ok=True);open(f'out/{uuid.uuid4().hex[:8]}.png','wb').write(png)
        return
    b=uuid.uuid4().hex;pay=json.dumps({'content':text,'allowed_mentions':{'parse':['everyone']}})
    body=f'--{b}\r\nContent-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json\r\n\r\n{pay}\r\n'.encode()
    if png:body+=f'--{b}\r\nContent-Disposition: form-data; name="files[0]"; filename="chart.png"\r\nContent-Type: image/png\r\n\r\n'.encode()+png+b'\r\n'
    req=urllib.request.Request(url,data=body+f'--{b}--\r\n'.encode(),headers={'Content-Type':f'multipart/form-data; boundary={b}','User-Agent':'signal-bot/1.0'})
    for n in range(4):
        try:urllib.request.urlopen(req,timeout=30).close();return
        except urllib.error.HTTPError as x:
            if x.code not in(429,500,502,503) or n==3:raise RuntimeError(f'Discord refused the message: HTTP {x.code}') from None
        except urllib.error.URLError:
            if n==3:raise RuntimeError('Discord could not be reached') from None
        time.sleep(3*(n+1))

def order_msg(name,e,dec):
    """One line, which is also the phone notification. Everything else is drawn on the chart."""
    p=lambda v:f'{v:,.{dec}f}';buy=e['d']==1
    return f"@everyone {'🟢' if buy else '🔴'} **{name} {'BUY' if buy else 'SELL'} LIMIT {p(e['entry'])}** | Stop {p(e['stop'])} | Target {p(e['target'])}"+(f'\n{NOTE[name]}' if name in NOTE else '')

def follow_msg(name,e):
    s='BUY' if e['d']==1 else 'SELL';t=f" ({ph(e['t']+300_000)} PH)"
    text={'fill':(f'▶️ **{name} {s}: entry reached.** Leave the stop and target alone.'),
            'win':(f"✅ **{name} {s}: target hit, +{e.get('r',0):.1f}R.**"),'loss':(f'❌ **{name} {s}: stop hit, -1R.**'),
            'cancel':(f"⚠️ **{name}: CANCEL the {s} limit.** "+('Price reached the target first.' if e.get('why')=='ran' else 'Price took too long to come back.'))}[e['kind']]
    return '@everyone '+text+t

def scan(name,rows,dec,hourly=None):
    B=engine.tag(rows);ev=[];kw=dict(RULES.get(name,{}))
    if name in RULES:kw['gate']=engine.day_gate(B,engine.tag(hourly))
    engine.run(B,events=ev,rnd=dec,**kw)
    return B,ev

def check(name,rows,dec,sent,send=post,hourly=None,log=None):
    """Post what is new. A setup is identified by market, order bar and side, so nothing is sent twice."""
    B,ev=scan(name,rows,dec,hourly);by={}
    for e in ev:by.setdefault((e['armT'],e['d']),[]).append(e)
    for (t,d),es in by.items():
        k=f'{name}|{t}|{d}';done=sent.get(k)
        if done is None:
            if len(es)>1:continue # already filled or cancelled before we ever saw it
            send(order_msg(name,es[0],dec),draw(B,es[0],name,dec));sent[k]=['order']
        else:
            for e in es:
                if e['kind'] not in done:send(follow_msg(name,e));done.append(e['kind'])
        if log is not None:score.record(log,k,name,es)
    return B

def load_state():
    try:return json.load(open(STATE))
    except (OSError,ValueError):return {}
def save_state(s):
    old=(time.time()-14*86400)*1000;s={k:v for k,v in s.items() if int(k.split('|')[1])>old}
    os.makedirs('state',exist_ok=True);json.dump(s,open(STATE,'w'))

def hours(name,sym):
    if name not in HOURLY:return None
    h=HOURLY[name](sym);n=len({b[7] for b in engine.tag(h)})
    if n<25 or time.time()-h[-1][0]/1000>3*3600:raise RuntimeError(f'hourly candles are short or old ({n} sessions)')
    return h

def once(sent,fails,log=None):
    for name,(feed,sym,dec) in MARKETS.items():
        try:
            rows=feed(sym);age=time.time()-(rows[-1][0]/1000+300)
            print(datetime.now(engine.Z).strftime('%H:%M:%S'),name,'bars',len(rows),'last close',rows[-1][4],f'{age/60:.1f} min ago',flush=True)
            if age>1200:raise RuntimeError(f'candles are {age/60:.0f} minutes old')
            check(name,rows,dec,sent,hourly=hours(name,sym),log=log);fails[name]=0
        except Exception as x:
            traceback.print_exc();fails[name]=fails.get(name,0)+1
            if fails[name]==6:
                try:post(f'**{name}: price feed is down.** No {name} signals until it is back.')
                except Exception:traceback.print_exc()
        save_state(sent)
    if log is not None:score.save(log)

def scorecard(sent,fails,log,now,send=post,refresh=once):
    """Once per week, after Friday's close or whenever the bot next runs: update results, then post the total."""
    try:
        week=score.due(log,now)
        if week:
            refresh(sent,fails,log);send(score.weekly(log,week));score.close_week(log,week)
        score.save(log)
    except Exception:traceback.print_exc() # never let the scorecard stop the alerts

def main():
    a=argparse.ArgumentParser();a.add_argument('--once',action='store_true');a.add_argument('--test',action='store_true');a.add_argument('--hours',type=float,default=5.6);a=a.parse_args()
    if a.test:
        for name,(feed,sym,dec) in MARKETS.items():
            B,ev=scan(name,feed(sym),dec,hours(name,sym));o=[e for e in ev if e['kind']=='order']
            if o:
                e=o[-1]
                post(f"@everyone TEST, old setup from {ph(e['armT']+300_000,'%b %-d')}. Do not trade.\n"+order_msg(name,e,dec).replace('@everyone ',''),draw(B[:e['i']+1],e,name,dec))
            else:post(f'TEST: {name} feed works, no setup in the last {len(B)} candles.')
        return
    sent,fails,log=load_state(),{},score.load();end=time.time()+a.hours*3600
    while True:
        n=datetime.now(engine.Z);m=n.hour*60+n.minute
        scorecard(sent,fails,log,n)
        if not a.once and (n.weekday()>4 or m>=STOP_AT or time.time()>end):print('Done for now.');return
        if a.once or m>=115:once(sent,fails,log)
        if a.once:return
        time.sleep(300-time.time()%300+6) # just after each 5M close

if __name__=='__main__':main()
