"""Compare the daily rule with the trades of the original test, one by one: python tests/match_daily.py n5.pkl trades.csv
The original test had no backup buys and sold after a close in the top 20%, so both are set here.
n5.pkl = 5M candles, trades.csv = first session day, R after costs, % move, days held, stopped."""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd,engine,daily
f=pd.read_pickle(sys.argv[1]);B=engine.tag([(int(t.timestamp()*1000),)+tuple(r) for t,r in zip(f.index,f[['open','high','low','close']].values.tolist())])
daily.HIGH=.8;D=daily.sessions(B);E=daily.events(D,True,6,quiet=None);T=pd.read_csv(sys.argv[2],parse_dates=['t'])
mine={pd.Timestamp.fromordinal(D[e['i']][5]).strftime('%Y-%m-%d'):[e,None] for e in E if e['kind']=='order'}
for e in E:
    if e['kind']!='order':mine[pd.Timestamp.fromordinal(D[e['i']][5]).strftime('%Y-%m-%d')][1]=e
test={r.t.strftime('%Y-%m-%d'):r for r in T.itertuples()};bad=0
for k in sorted(set(mine)|set(test)):
    if k not in mine or k not in test:print('only in','bot' if k in mine else 'test',k);bad+=1;continue
    o,c=mine[k];r=test[k]
    if c is None:print('still open',k);continue
    if abs(c['price']/o['entry']-1-r.pct)>1e-6 or (c['why']=='stop')!=r.stopped:print('differs',k,c,r);bad+=1
print(len(test),'tested trades,',len(mine),'from the bot code,',bad,'differences,',round(sum(c['r'] for _,c in mine.values() if c),1),'R before costs')
