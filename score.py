"""Scorecard: keeps the result of every alert that was sent and builds one weekly total for Discord."""
import json,os
from datetime import datetime,timedelta
from chart import fmt,ph
from engine import Z
LOG='state/score.json'
CLOSE=17*60+1 # Friday, NY minutes: the week's last candle has closed
END=('win','loss','cancel')

def load():
    try:
        with open(LOG) as f:return json.load(f)
    except FileNotFoundError:pass
    except ValueError:os.replace(LOG,LOG+'.broken') # keep the file, start again
    return {'alerts':{},'posted':None}
def save(log):
    os.makedirs('state',exist_ok=True)
    with open(LOG+'.tmp','w') as f:json.dump(log,f)
    os.replace(LOG+'.tmp',LOG)

def record(log,key,name,events):
    """events = everything the engine knows about one alerted setup, oldest first. Safe to repeat."""
    a=log['alerts'].setdefault(key,dict(market=name,d=events[0]['d'],t=events[0]['armT'],entry=events[0]['entry'],stop=events[0]['stop'],target=events[0]['target'],result=None,r=0,end=None,week=None))
    if 'pic' in events[0]:a.setdefault('why',dict(level=events[0]['pic']['level'][0],with1h=events[0].get('with1h'))) # to learn later which setups the owner picks
    e=events[-1]
    if a['result'] is None and e['kind'] in END:a.update(result=e['kind'],r=round(e.get('r',0),2),end=e['t'])

def last_close(now):
    """Latest Friday close at or before now, as a date string."""
    n=now.astimezone(Z);d=n.date()-timedelta(days=(n.weekday()-4)%7)
    if n.weekday()==4 and n.hour*60+n.minute<CLOSE:d-=timedelta(days=7)
    return d.isoformat()

def due(log,now):
    """The week to report, or None. The first call only marks the starting point."""
    w=last_close(now)
    if log['posted'] is None:log['posted']=w
    return w if w>log['posted'] else None

def tally(A):
    w=sum(a['result']=='win' for a in A);l=sum(a['result']=='loss' for a in A);c=sum(a['result']=='cancel' for a in A)
    if not w+l:return 'no trades filled'+(f', {c} cancelled' if c else '')
    return f"**{sum(a['r'] for a in A):+.1f}R**, {w} won, {l} lost ({w/(w+l):.0%})"+(f', {c} cancelled' if c else '')

def weekly(log,week):
    """Text for one week: every result not reported before, so each alert counts once even if the bot was off."""
    every=list(log['alerts'].values());new=sorted((a for a in every if a['result'] and a['week'] is None),key=lambda a:a['end'])
    out=[f"📊 **Scorecard, week ending {fmt(datetime.fromisoformat(week),'%b %-d')}**",f'This week: {tally(new)}']
    for a in new[-20:]:
        res={'win':f"✅ {a['r']:+.1f}R",'loss':f"❌ {a['r']:+.1f}R",'cancel':'⚠️ cancelled'}[a['result']]
        out.append(f"{res}  {a['market']} {'BUY' if a['d']==1 else 'SELL'}, {ph(a['t']+300_000,'%a %b %-d %-I:%M %p')} PH")
    if len(new)>20:out.append(f'...and {len(new)-20} earlier ones')
    fin=[a for a in every if a['result']]
    if fin:
        out.append(f"\nSince {ph(min(a['t'] for a in every),'%b %-d, %Y')}: {tally(fin)}")
        for m in sorted({a['market'] for a in fin}):out.append(f"{m}: {tally([a for a in fin if a['market']==m])}")
    o=sum(a['result'] is None for a in every)
    if o:out.append(f'Still open: {o}')
    return '\n'.join(out+['R is before spread.'])

def close_week(log,week):
    for a in log['alerts'].values():
        if a['result'] and a['week'] is None:a['week']=week
    log['posted']=week
