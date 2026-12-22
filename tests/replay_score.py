"""Replay past NAS100 candles as if live, bot off at random times, and compare the weekly scorecards with the engine's own trades.
python tests/replay_score.py n5.pkl"""
import sys,os,random,re,tempfile
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime
import pandas as pd,engine,bot,score
d=pd.read_pickle(sys.argv[1]).iloc[-110000:];rows=[(int(t.timestamp()*1000),)+tuple(map(float,r)) for t,r in zip(d.index,d[['open','high','low','close']].values)]
h=d.resample('1h').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna();hr=[(int(t.timestamp()*1000),)+tuple(map(float,r)) for t,r in zip(h.index,h.values)];hk=[x[0] for x in hr]
from bisect import bisect_right
ix={r[0]:i for i,r in enumerate(rows)}
_,ev=bot.scan('NAS100',rows,1,hr);start=rows[20000][0];ev=[e for e in ev if e['armT']>start]
os.chdir(tempfile.mkdtemp());bot.draw=lambda *a:b'' # charts are tested elsewhere
sent,fails,log={},{},{'alerts':{},'posted':score.last_close(datetime.fromtimestamp(start/1000,engine.Z))};msgs,posts=[],[];rnd=random.Random(3)
def at(i):
    t=rows[i][0];a=bisect_right(hk,t)-1;bot.check('NAS100',rows[max(0,i-4989):i+1],1,sent,lambda m,p=None:msgs.append(m),hr[max(0,a-1440):a+1],log)
orders={ix[e['t']] for e in ev if e['kind']=='order'};later={ix[e['t']] for e in ev if e['kind']!='order'}
fri={}
for i in range(20000,len(rows)):
    w=score.last_close(datetime.fromtimestamp(rows[i][0]/1000+300,engine.Z));fri.setdefault(w,i)
stops=set(fri.values())
for i in sorted(orders|later|stops):
    if i in orders or (i in later and rnd.random()<.5):at(i) # half of the results happen while the bot is off
    if i in stops:bot.scorecard(sent,fails,log,datetime.fromtimestamp(rows[i][0]/1000+300,engine.Z),send=posts.append,refresh=lambda *a:at(i))
want=[e for e in ev if e['kind'] in score.END and ix[e['t']]<=max(stops)];r=sum(e.get('r',0) for e in want)
got=[a for a in log['alerts'].values() if a['week']]
week=lambda p:float((re.search(r'This week: \*\*([+-][\d.]+)R',p) or [0,0])[1])
print('weeks posted',len(posts),'of',len(stops)-1,'| results in engine',len(want),'reported',len(got),'| R engine',round(r,1),'scorecards',round(sum(map(week,posts)),1),'| same outcomes',sorted(e['kind'] for e in want)==sorted(a['result'] for a in got))
print(next(p for p in reversed(posts) if 'won' in p.split('\n')[1]))
