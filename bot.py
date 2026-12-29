"""Signal bot: checks free 5M candles and posts orders to Discord. Never places trades.

python bot.py            loop until the day's sessions are over (or --hours)
python bot.py --once     one check
python bot.py --test-preview  post, edit and delete one old preview, to check Discord accepts all three
python bot.py --test-daily    post one old daily buy, marked TEST, without a push
python bot.py --test-reactions  post one message and wait for a tap, to check the bot can read it
python bot.py --test     post the latest past setup of each market, marked TEST
Webhook: environment variable DISCORD_WEBHOOK. Without it, messages are printed and charts saved to out/.
"""
import argparse,http.client,json,os,time,traceback,urllib.request,uuid
from datetime import datetime,timedelta
import daily,engine,feeds,score,status,taps
from chart import draw,draw_daily,ph
MARKETS={ # name: (feed, symbol, decimals)
 'NAS100':(feeds.hyperliquid,'xyz:XYZ100',1),
 'US30':(feeds.yahoo,'YM=F',0),
 'GOLD':(feeds.hyperliquid,'xyz:GOLD',2)}
PAUSED=('GOLD','US30') # no alerts or previews. Gold lost on real gold prices, 2011 to 2026. US30 lost with its own rules, 2023 to 2026. Remove a name to switch it back on
STRICT=dict(mid=False,minR=1.0,cap=1.0)
RULES={'NAS100':dict(STRICT,goal=2.0),'GOLD':STRICT} # 1H trend on, target exactly 2R on NAS100 and 1R on gold; these markets also use engine.day_gate, the rest use the defaults
PRACTICE={'NAS100':dict(swings=False,rng=0)} # looser day_gate for practice setups: also Asia, London and previous day levels, any day range. Not good enough to trade in the tests
HOURLY={'NAS100':feeds.hyperliquid_1h,'GOLD':feeds.hyperliquid_1h}
NOTE={'US30':'Price feed is about 10 minutes behind, so check your chart first.'}
TAG={'NAS100':'TESTED','GOLD':'TESTED','US30':'UNTESTED, DELAYED FEED'} # preview title
STATE='state/sent.json'
PREVIEWS='state/preview.json' # the preview messages now in Discord
STATUS='state/status.json' # the status message and its text
PRACTICED='state/practice.json' # practice setups: what was sent and their own results
DAILY='state/daily.json' # daily buys already sent
DAILY_ON=('NAS100',) # tested on NAS100 only
EVENING=(18*60+2,19*60+30) # NY minutes, Sunday to Thursday: the new session has just opened
LATE=8*3600 # a daily buy found later than this is skipped; entering up to 8 hours late tested about the same
STOP_AT=14*60+40 # NY minutes: last order is 12:00 and expires after 30 bars

def post(text,png=None,edit=None,silent=False,tries=4,timeout=30):
    """Send a message, or replace message `edit`. Returns the message id, or None if a normal alert was sent but its id could not be read."""
    url=os.environ.get('DISCORD_WEBHOOK','').strip()
    if not url:
        print(text)
        if png:
            os.makedirs('out',exist_ok=True);open(f'out/{uuid.uuid4().hex[:8]}.png','wb').write(png)
        return
    b=uuid.uuid4().hex;pay={'content':text,'allowed_mentions':{'parse':[] if silent else ['everyone']}}
    if edit:pay['attachments']=[] # drop the old chart
    elif silent:pay['flags']=4096 # no push or sound
    pay=json.dumps(pay)
    body=f'--{b}\r\nContent-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json\r\n\r\n{pay}\r\n'.encode()
    if png:body+=f'--{b}\r\nContent-Disposition: form-data; name="files[0]"; filename="chart.png"\r\nContent-Type: image/png\r\n\r\n'.encode()+png+b'\r\n'
    r=discord('PATCH' if edit else 'POST',f'{url}/messages/{edit}' if edit else url+'?wait=true',body+f'--{b}--\r\n'.encode(),{'Content-Type':f'multipart/form-data; boundary={b}'},tries=tries,timeout=timeout)
    try:return json.loads(r)['id']
    except (ValueError,KeyError,TypeError):
        if silent:raise
        return None # the alert is out: only its taps are lost

def unpost(mid):
    url=os.environ.get('DISCORD_WEBHOOK','').strip()
    if url:discord('DELETE',f'{url}/messages/{mid}')
    else:print('deleted',mid)

class Gone(RuntimeError):"""The message is not in Discord any more."""
def discord(method,url,data=None,headers={},tries=4,timeout=30):
    # Errors never include the url: the run log is public and the url is the secret.
    req=urllib.request.Request(url,data=data,method=method,headers={**headers,'User-Agent':'signal-bot/1.0'})
    for n in range(tries):
        try:
            with urllib.request.urlopen(req,timeout=timeout) as r:
                try:return r.read()
                except (OSError,http.client.HTTPException):return b'' # Discord accepted it, only the reply was lost: failing here would send an alert twice
        except urllib.error.HTTPError as x:
            if x.code==404 and method!='POST':raise Gone('Discord message is gone') from None
            if x.code not in(429,500,502,503) or n==tries-1:raise RuntimeError(f'Discord refused the message: HTTP {x.code}') from None
        except urllib.error.URLError:
            if n==tries-1:raise RuntimeError('Discord could not be reached') from None
        time.sleep(3*(n+1))

def reactions(mid):
    """Reactions on one of our own messages. One short try: reading taps must never hold up the next candle."""
    url=os.environ.get('DISCORD_WEBHOOK','').strip()
    return json.loads(discord('GET',f'{url}/messages/{mid}',tries=1,timeout=10)).get('reactions') or [] if url else []

def test_reactions():
    """Live check: can the webhook read a tap? Prints only yes or no, because the run log is public."""
    mid=post('TEST. Tap ✅ on this message within 10 minutes.',silent=True);seen=False
    try:
        for _ in range(40):
            time.sleep(15);seen=any(r['emoji']['name']=='✅' for r in reactions(mid))
            if seen:break
    finally:unpost(mid)
    print('Tap seen' if seen else 'No tap seen');return seen

def order_msg(name,e,dec):
    """One line, which is also the phone notification. Everything else is drawn on the chart."""
    p=lambda v:f'{v:,.{dec}f}';buy=e['d']==1
    return f"@everyone {'🟢' if buy else '🔴'} **{name} {'BUY' if buy else 'SELL'} LIMIT {p(e['entry'])}** | Stop {p(e['stop'])} | Target {p(e['target'])}"+(f'\n{NOTE[name]}' if name in NOTE else '')

def preview_msg(name,e,dec):
    p=lambda v:f'{v:,.{dec}f}';buy=e['d']==1
    return f"👀 **{name} {'BUY' if buy else 'SELL'} PREVIEW {p(e['entry'])}** | Stop {p(e['stop'])} | Target {p(e['target'])} | Needs a 5M close {'above' if buy else 'below'} {p(e['pic']['mss'][0])}"+(f'\n{NOTE[name]}' if name in NOTE else '')

def follow_msg(name,e):
    s='BUY' if e['d']==1 else 'SELL';t=f" ({ph(e['t']+300_000)} PH)"
    text={'fill':(f'▶️ **{name} {s}: entry reached.** Leave the stop and target alone.'),
            'win':(f"✅ **{name} {s}: target hit, +{e.get('r',0):.1f}R.**"),'loss':(f'❌ **{name} {s}: stop hit, -1R.**'),
            'cancel':(f"⚠️ **{name}: CANCEL the {s} limit.** "+('Price moved on without filling it.' if e.get('why')=='ran' else 'Price took too long to come back.'))}[e['kind']]
    return '@everyone '+text+t

def scan(name,rows,dec,hourly=None,previews=None,loose={}):
    B=engine.tag(rows);ev=[];kw=dict(RULES.get(name,{}))
    if name in RULES:kw['gate']=engine.day_gate(B,engine.tag(hourly),**loose)
    engine.run(B,events=ev,rnd=dec,previews=previews,**kw)
    return B,ev

def check(name,rows,dec,sent,send=post,hourly=None,log=None,previews=None):
    """Post what is new. A setup is identified by market, order bar and side, so nothing is sent twice."""
    B,ev=scan(name,rows,dec,hourly,previews);by={}
    for e in ev:by.setdefault((e['armT'],e['d']),[]).append(e)
    for (t,d),es in by.items():
        k=f'{name}|{t}|{d}';done=sent.get(k);mid=None
        if done is None:
            if len(es)>1:continue # already filled or cancelled before we ever saw it
            mid=send(order_msg(name,es[0],dec),draw(B,es[0],name,dec));sent[k]=['order']
        else:
            for e in es:
                if e['kind'] not in done:send(follow_msg(name,e));done.append(e['kind'])
        if log is not None:
            score.record(log,k,name,es)
            if mid:log['alerts'][k]['mid']=mid
    return B

def practice_msg(name,e,dec):
    p=lambda v:f'{v:,.{dec}f}'
    return f"🧪 **PRACTICE, do not trade.** {name} {'BUY' if e['d']==1 else 'SELL'} {p(e['entry'])} | Stop {p(e['stop'])} | Target {p(e['target'])}"

def practice_follow(name,e):
    s=f"{name} {'BUY' if e['d']==1 else 'SELL'}"
    return f"🧪 **PRACTICE** {s}: "+{'fill':'entry reached.','win':f"✅ target hit, +{e.get('r',0):.1f}R.",'loss':'❌ stop hit, -1R.','cancel':'⚠️ cancelled, never filled.'}[e['kind']]+f" ({ph(e['t']+300_000)} PH)"

def practice_step(name,rows,dec,hourly,sent,send=post):
    """Setups the live rules refuse, posted without a push and scored on their own. sent = live alerts, which are never repeated here.

    Extra, and after the alerts: any problem waits for the next candle."""
    if name not in PRACTICE:return
    book=load_state(PRACTICED);done=book.setdefault('sent',{});log=book.setdefault('log',{'alerts':{},'posted':None});quiet=dict(silent=True,tries=1,timeout=10)
    try:
        B,ev=scan(name,rows,dec,hourly,loose=PRACTICE[name]);by={}
        for e in ev:by.setdefault((e['armT'],e['d']),[]).append(e)
        for (t,d),es in by.items():
            k=f'{name}|{t}|{d}'
            if k in sent and k not in done:continue # a live alert
            if k not in done:
                if len(es)>1:continue # already filled or cancelled before we ever saw it
                send(practice_msg(name,es[0],dec),draw(B,es[0],name,dec,practice=True),**quiet);done[k]=['order']
            else:
                for e in es:
                    if e['kind'] not in done[k]:send(practice_follow(name,e),**quiet);done[k].append(e['kind'])
            score.record(log,k,name,es)
    except Exception as x:print('Practice not updated:',type(x).__name__,flush=True) # the log is public: no details
    old=(time.time()-14*86400)*1000;book['sent']={k:v for k,v in done.items() if int(k.split('|')[1])>old}
    os.makedirs('state',exist_ok=True)
    with open(PRACTICED+'.tmp','w') as f:json.dump(book,f)
    os.replace(PRACTICED+'.tmp',PRACTICED)

def sync_previews(name,B,found,dec,live,send=post,drop=unpost):
    """Make Discord show exactly the previews open on the last bar: one silent message per market and side.

    A confirmed or dead setup is no longer open, so its message is deleted. live = {market|side: [message id, text]}."""
    now={f"{name}|{e['d']}":e for e in found if e['i']==len(B)-1}
    for k in [k for k in live if k.startswith(name+'|') and k not in now]:
        try:drop(live[k][0])
        except Gone:pass # already deleted by hand
        del live[k]
    for k,e in now.items():
        text=preview_msg(name,e,dec);old=live.get(k)
        if old and old[1]==text:continue
        png=draw(B,e,name,dec,tag=TAG[name])
        try:mid=send(text,png,edit=old and old[0],silent=True)
        except Gone:mid=old[0] # he deleted it: leave it gone
        live[k]=[mid,text]

def daily_msg(name,e,dec,now=None):
    p=lambda v:f'{v:,.{dec}f}'
    if e['kind']=='order':return f"@everyone 🟢 **{name} {'BACKUP' if e.get('quiet') else 'DAILY'} BUY now, about {p(now or e['entry'])}** | Stop {p(e['stop'])} ({e['entry']-e['stop']:,.0f} points below) | No target, hold until the SELL alert"+(f'\n{daily.QUIET} days without a daily buy. This trade also keeps the account active.' if e.get('quiet') else '')
    if e['why']=='stop':return f"@everyone ❌ **{name} DAILY: stop hit, {e['r']:+.1f}R.**"
    return f"@everyone 🔔 **{name} DAILY: SELL now, close the buy.** {e['r']:+.1f}R at {p(e['price'])} ({ph(e['t']+300_000)} PH)"

def daily_step(name,five,hourly,dec,sent,log=None,send=post,now=None):
    """Send what is new in the daily rule. Returns whether the candles already show the current session."""
    now=now or datetime.now(engine.Z);D=daily.sessions(engine.tag(five),engine.tag(hourly));day=daily.today(now)
    ev=daily.events(D,daily.finished(D[-1][5],now),dec);by={}
    for e in ev:by.setdefault(e['armT'],[]).append(e)
    for t,es in by.items():
        k=f'{name} daily|{t}|1';done=sent.get(k);mid=None
        if done is None:
            if len(es)>1 or now.timestamp()-t/1000>LATE:continue # over, or too late to join
            mid=send(daily_msg(name,es[0],dec,five[-1][4]),draw_daily(D,es[0],name,dec));sent[k]=['order']
        else:
            for e in es:
                if e['kind'] not in done:send(daily_msg(name,e,dec));done.append(e['kind'])
        if log is not None:
            score.record(log,k,name+' daily',es)
            if mid:log['alerts'][k]['mid']=mid
    return D[-1][5]==day or daily.closed(datetime.fromordinal(day).date())

def daily_all(log=None,rows=None):
    """All daily markets. Extra to the 5M signals, so a problem here is only printed. True once nothing is left to wait for."""
    ok=True
    for name in DAILY_ON:
        sent=load_state(DAILY)
        try:
            feed,sym,dec=MARKETS[name];five,hourly=rows or (feed(sym),hours(name,sym));up=daily_step(name,five,hourly,dec,sent,log);ok&=up
            print(datetime.now(engine.Z).strftime('%H:%M:%S'),name,'daily check, session open' if up else 'daily check, waiting for the new session',flush=True)
        except Exception:traceback.print_exc();ok=False
        old=(time.time()-60*86400)*1000;os.makedirs('state',exist_ok=True);json.dump({k:v for k,v in sent.items() if int(k.split('|')[1])>old},open(DAILY,'w'))
    if log is not None:score.save(log)
    return ok

def evening(n):return n.weekday() in(6,0,1,2,3) and EVENING[0]<=n.hour*60+n.minute<EVENING[1]

def load_state(path=STATE):
    try:return json.load(open(path))
    except (OSError,ValueError):return {}
def save_state(s):
    old=(time.time()-14*86400)*1000;s={k:v for k,v in s.items() if int(k.split('|')[1])>old}
    os.makedirs('state',exist_ok=True);json.dump(s,open(STATE,'w'))

def hours(name,sym):
    if name not in HOURLY:return None
    h=HOURLY[name](sym);n=len({b[7] for b in engine.tag(h)})
    if n<25 or time.time()-h[-1][0]/1000>3*3600:raise RuntimeError(f'hourly candles are short or old ({n} sessions)')
    return h

def previews_step(name,*a):
    """Previews are extra: a problem here never stops the signals."""
    live=load_state(PREVIEWS)
    try:sync_previews(name,*a,live)
    except Exception:traceback.print_exc()
    os.makedirs('state',exist_ok=True);json.dump(live,open(PREVIEWS,'w'))

def taps_step(log,get=reactions,now=None):
    """Read the taps on alerts that are still open. Extra, and after the alerts: any problem waits for the next candle."""
    now=now or int(time.time()*1000);end=time.monotonic()+45
    try:
        taps.lock(log,now)
        for a in log['alerts'].values():
            if a['result'] or not a.get('mid') or a['t']<now-14*86400_000:continue
            if time.monotonic()>=end:break
            try:taps.see(a,get(a['mid']),now)
            except Gone:a['mid']=None # he deleted the alert
    except Exception as x:print('Taps not read:',type(x).__name__,flush=True) # the log is public: no details

def status_step(log,sent,send=post,now=None):
    """Keep one silent status message up to date. Extra: any problem waits for the next candle."""
    now=now or int(time.time()*1000);old=load_state(STATUS)
    try:
        body=status.text(log,sent,PAUSED,now,load_state(PRACTICED).get('log'))
        if body==old.get('body') and now-old.get('t',0)<3600_000:return # once an hour anyway, to notice if it was deleted
        put=lambda edit:send(f'{body}\nUpdated {ph(now)} PH',edit=edit,silent=True,tries=1,timeout=10)
        try:mid=put(old.get('id'))
        except Gone:mid=put(None) # deleted by hand, or lost: post a new one
        os.makedirs('state',exist_ok=True)
        with open(STATUS,'w') as f:json.dump(dict(id=mid,body=body,t=now),f)
    except Exception as x:print('Status not updated:',type(x).__name__,flush=True) # the log is public: no details

def once(sent,fails,log=None):
    extra=[]
    for name,(feed,sym,dec) in MARKETS.items():
        if name in PAUSED:
            previews_step(name,[],[],dec);continue # clear a preview left from before the pause
        try:
            rows=feed(sym);age=time.time()-(rows[-1][0]/1000+300)
            print(datetime.now(engine.Z).strftime('%H:%M:%S'),name,'bars',len(rows),'last close',rows[-1][4],f'{age/60:.1f} min ago',flush=True)
            if age>1200:raise RuntimeError(f'candles are {age/60:.0f} minutes old')
            found=[];hourly=hours(name,sym);B=check(name,rows,dec,sent,hourly=hourly,log=log,previews=found);fails[name]=0
            save_state(sent);previews_step(name,B,found,dec);extra.append((name,rows,dec,hourly))
            if name in DAILY_ON:daily_all(log,(rows,hourly))
        except Exception as x:
            traceback.print_exc();fails[name]=fails.get(name,0)+1
            if fails[name]==6:
                previews_step(name,[],[],dec) # no prices, so no preview can be trusted
                try:post(f'**{name}: price feed is down.** No {name} signals until it is back.')
                except Exception:traceback.print_exc()
        save_state(sent)
    for x in extra:practice_step(*x,sent)
    if log is not None:taps_step(log);score.save(log);status_step(log,sent)

def scorecard(sent,fails,log,now,send=post,refresh=once):
    """Once per week, after Friday's close or whenever the bot next runs: update results, then post the total."""
    try:
        week=score.due(log,now)
        if week:
            refresh(sent,fails,log);send(score.weekly(log,week));score.close_week(log,week)
        score.save(log)
    except Exception:traceback.print_exc() # never let the scorecard stop the alerts

def main():
    a=argparse.ArgumentParser();a.add_argument('--once',action='store_true');a.add_argument('--test',action='store_true');a.add_argument('--test-preview',action='store_true');a.add_argument('--test-daily',action='store_true');a.add_argument('--test-reactions',action='store_true');a.add_argument('--hours',type=float,default=5.6);a=a.parse_args()
    if a.test_reactions:raise SystemExit(0 if test_reactions() else 1)
    if a.test_daily:
        name=DAILY_ON[0];feed,sym,dec=MARKETS[name];D=daily.sessions(engine.tag(feed(sym)),engine.tag(hours(name,sym)));e=[e for e in daily.events(D,False,dec) if e['kind']=='order'][-1]
        post('TEST, old setup. Do not trade.\n'+daily_msg(name,e,dec).replace('@everyone ',''),draw_daily(D[:e['i']+1],e,name,dec),silent=True);return
    if a.test_preview:
        for name,(feed,sym,dec) in MARKETS.items():
            found=[];B,_=scan(name,feed(sym),dec,hours(name,sym),found)
            if found:
                e=found[-1];say=lambda n:f'TEST {n} of 2, old preview. Do not trade.\n'+preview_msg(name,e,dec);png=draw(B[:e['i']+1],e,name,dec,tag=TAG[name])
                mid=post(say(1),png,silent=True);time.sleep(3);print('posted');post(say(2),png,edit=mid,silent=True);time.sleep(3);print('edited');unpost(mid);print('deleted');return
        print('No old preview in the candles.');return
    if a.test:
        for name,(feed,sym,dec) in MARKETS.items():
            if name in PAUSED:continue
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
        if not a.once and evening(n): # one short check just after the new session opens
            if m>=18*60+5 and n.second>=5 and daily_all(log):
                taps_step(log);score.save(log);status_step(log,sent);print('Daily check done.');return
            time.sleep(20);continue
        if not a.once and (n.weekday()>4 or m>=STOP_AT or time.time()>end):print('Done for now.');return
        if a.once or m>=115:once(sent,fails,log)
        if a.once:return
        time.sleep(300-time.time()%300+6) # just after each 5M close

if __name__=='__main__':main()
