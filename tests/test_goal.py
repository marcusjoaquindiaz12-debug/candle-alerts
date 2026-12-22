import math,os,sys
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine,bot
def candles():
    """A made-up sweep, MSS, FVG and retrace in New York hours, with a swing high as the level above."""
    t0=1_796_050_800_000-4*86400_000;out=[];p=100.
    for i in range(3000):
        q=100+6*math.sin(i/37)+2.5*math.sin(i/7.3)+1.2*math.sin(i*1.7);out.append((t0+i*300_000,p,max(p,q)+.4,min(p,q)-.4,q));p=q
    return engine.tag(out)
def orders(**k):
    ev=[];engine.run(candles(),events=ev,mid=False,bias=False,minR=1.,cap=1.,**k);return ev
def test_goal_moves_only_the_target():
    a=[e for e in orders() if e['kind']=='order'];b=[e for e in orders(goal=2.) if e['kind']=='order'];assert a and b
    x,y=a[0],b[0];assert (x['t'],x['d'],x['entry'],x['stop'])==(y['t'],y['d'],y['entry'],y['stop'])
    for e in b:assert abs(abs(e['target']-e['entry'])-2*abs(e['entry']-e['stop']))<.04 and e['rr']==2
def test_goal_wins_pay_the_goal():
    w=[e['r'] for e in orders(goal=2.) if e['kind']=='win'];assert w and all(abs(r-2)<1e-9 for r in w)
def test_markets():
    assert bot.RULES['NAS100']['goal']==2 and 'goal' not in bot.RULES['GOLD'] and 'US30' not in bot.RULES
