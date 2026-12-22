"""Signal bot: checks free 5M candles and posts orders to Discord. Never places trades.

python bot.py            loop until the day's sessions are over (or --hours)
python bot.py --once     one check
python bot.py --test     post the latest past setup of each market, marked TEST
Webhook: environment variable DISCORD_WEBHOOK. Without it, messages are printed and charts saved to out/.
"""
import argparse,json,os,time,traceback,urllib.request,uuid
from datetime import datetime,timedelta
import engine,feeds
from chart import draw,ph
MARKETS={ # name: (feed, symbol, decimals)
 'NAS100':(feeds.hyperliquid,'xyz:XYZ100',1),
 'US30':(feeds.yahoo,'YM=F',0),
 'GOLD':(feeds.hyperliquid,'xyz:GOLD',2)}
NOTE={'US30':'Price feed is about 10 minutes behind, so check your chart first.'}
STATE='state/sent.json'
STOP_AT=14*60+40 # NY minutes: last order is 12:00 and expires after 30 bars

def post(text,png=None,embed=None):
    url=os.environ.get('DISCORD_WEBHOOK','').strip()
    if not url:
        print(text,json.dumps(embed,indent=1,ensure_ascii=False) if embed else '')
        if png:
            os.makedirs('out',exist_ok=True);open(f'out/{uuid.uuid4().hex[:8]}.png','wb').write(png)
        return
    b=uuid.uuid4().hex;msg={'content':text,'allowed_mentions':{'parse':['everyone']}}
    if embed:msg['embeds']=[dict(embed,**({'image':{'url':'attachment://chart.png'}} if png else {}))]
    pay=json.dumps(msg)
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

GREEN,RED,GREY=0x0aac23,0xdc3c3d,0x8a8a8a
NAMES={'S':'swing','A':'Asia','L':'London','PD':"yesterday's"}
WAIT=30*300_000 # an unfilled order is cancelled after 30 candles

def order_msg(name,e,dec):
    """Headline (also the phone notification) and the card under it. Times are Philippine time."""
    p=lambda v:f'{v:,.{dec}f}';buy=e['d']==1;at=e['armT']+300_000
    head=f"@everyone **{name} {'BUY' if buy else 'SELL'} LIMIT {p(e['entry'])}** | Stop {p(e['stop'])} | Target {p(e['target'])}"
    f=lambda n,v:{'name':n,'value':v,'inline':True}
    why=f"{NAMES[e['pic']['level'][0]].capitalize()} {'low' if buy else 'high'} swept, then MSS {'up' if buy else 'down'} with an FVG. 1H trend {'up' if buy else 'down'}."
    if name in NOTE:why+='\n'+NOTE[name]
    return head,{'title':f"{'🟢 BUY' if buy else '🔴 SELL'} {name}",'color':GREEN if buy else RED,'description':why,'fields':[
        f('Entry (limit)',p(e['entry'])),f('Stop',f"{p(e['stop'])}\n{p(abs(e['entry']-e['stop']))} pts"),
        f('Target',f"{p(e['target'])}\n{p(abs(e['target']-e['entry']))} pts, {e['rr']:.1f}R"),
        f('Signal time',f'{ph(at)} PH'),f('Cancel if not filled by',f'{ph(at+WAIT)} PH')]}

def follow_msg(name,e):
    s='BUY' if e['d']==1 else 'SELL';t=f" ({ph(e['t']+300_000)} PH)"
    text={'fill':(f'▶️ **{name} {s}: entry reached.** Leave the stop and target alone.'),
            'win':(f"✅ **{name} {s}: target hit, +{e.get('r',0):.1f}R.**"),'loss':(f'❌ **{name} {s}: stop hit, -1R.**'),
            'cancel':(f"⚠️ **{name}: CANCEL the {s} limit.** "+('Price reached the target first.' if e.get('why')=='ran' else 'Price took too long to come back.'))}[e['kind']]
    return ('@everyone ' if e['kind']=='cancel' else '')+text+t

def scan(name,rows,dec):
    B=engine.tag(rows);ev=[];engine.run(B,events=ev,rnd=dec)
    return B,ev

def check(name,rows,dec,sent,send=post):
    """Post what is new. A setup is identified by market, order bar and side, so nothing is sent twice."""
    B,ev=scan(name,rows,dec);by={}
    for e in ev:by.setdefault((e['armT'],e['d']),[]).append(e)
    for (t,d),es in by.items():
        k=f'{name}|{t}|{d}';done=sent.get(k)
        if done is None:
            if len(es)>1:continue # already filled or cancelled before we ever saw it
            head,card=order_msg(name,es[0],dec);send(head,draw(B,es[0],name,dec),card);sent[k]=['order']
        else:
            for e in es:
                if e['kind'] not in done:send(follow_msg(name,e));done.append(e['kind'])
    return B

def load_state():
    try:return json.load(open(STATE))
    except (OSError,ValueError):return {}
def save_state(s):
    old=(time.time()-14*86400)*1000;s={k:v for k,v in s.items() if int(k.split('|')[1])>old}
    os.makedirs('state',exist_ok=True);json.dump(s,open(STATE,'w'))

def once(sent,fails):
    for name,(feed,sym,dec) in MARKETS.items():
        try:
            rows=feed(sym);age=time.time()-(rows[-1][0]/1000+300)
            print(datetime.now(engine.Z).strftime('%H:%M:%S'),name,'bars',len(rows),'last close',rows[-1][4],f'{age/60:.1f} min ago',flush=True)
            if age>1200:raise RuntimeError(f'candles are {age/60:.0f} minutes old')
            check(name,rows,dec,sent);fails[name]=0
        except Exception as x:
            traceback.print_exc();fails[name]=fails.get(name,0)+1
            if fails[name]==6:
                try:post(f'**{name}: price feed is down.** No {name} signals until it is back.')
                except Exception:traceback.print_exc()
        save_state(sent)

def main():
    a=argparse.ArgumentParser();a.add_argument('--once',action='store_true');a.add_argument('--test',action='store_true');a.add_argument('--hours',type=float,default=5.6);a=a.parse_args()
    if a.test:
        for name,(feed,sym,dec) in MARKETS.items():
            B,ev=scan(name,feed(sym),dec);o=[e for e in ev if e['kind']=='order']
            if o:
                e=o[-1];head,card=order_msg(name,e,dec);card['title']='TEST '+card['title']
                post(f"TEST, old setup from {ph(e['armT']+300_000,'%b %-d')}. Do not trade.\n"+head.replace('@everyone ',''),draw(B[:e['i']+1],e,name,dec),card)
            else:post(f'TEST: {name} feed works, no setup in the last {len(B)} candles.')
        return
    sent,fails=load_state(),{};end=time.time()+a.hours*3600
    while True:
        n=datetime.now(engine.Z);m=n.hour*60+n.minute
        if not a.once and (n.weekday()>4 or m>=STOP_AT or time.time()>end):print('Done for now.');return
        if a.once or m>=115:once(sent,fails)
        if a.once:return
        time.sleep(300-time.time()%300+6) # just after each 5M close

if __name__=='__main__':main()
