import os,sys
from datetime import datetime
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot,engine,score,status
from test_goal import candles
NOW=2_000_000_000_000
def order(**k):return dict(kind='order',i=0,arm=0,t=NOW,armT=NOW,d=1,entry=100.,stop=90.,target=120.,pic=dict(level=('L',95.,3)),**k)
def test_alert_says_level_and_trend():
    s=bot.order_msg('NAS100',order(with1h=True),1);assert 'Swept London low | With the 1H trend' in s and s.startswith('@everyone')
    assert 'Against the 1H trend' in bot.order_msg('NAS100',order(with1h=False),1) and 'Swept' not in bot.order_msg('US30',order(),0)
def test_hours_and_both_sides_of_the_trend():
    ev=[];engine.run(candles(),events=ev,**bot.PICK);o=[e for e in ev if e['kind']=='order'];assert o
    B=candles();assert all(6<=B[e['i']][5]<17 for e in o) and False in {e['with1h'] for e in o}
def test_pick_facts_are_kept_for_learning():
    log={'alerts':{},'posted':None};score.record(log,'k','NAS100',[order(with1h=True)]);assert log['alerts']['k']['why']==dict(level='L',with1h=True)
def test_watching_only_open_sweeps():
    a=lambda **k:{'alerts':{'x':dict(dict(market='NAS100',result=None,t=NOW),**k)}}
    assert bot.watching(a(),NOW) and not bot.watching(a(result='win'),NOW) and not bot.watching(a(market='NAS100 daily'),NOW) and not bot.watching(a(t=NOW-3*86400_000),NOW)
def test_evening_goes_on_while_an_order_is_open(monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path);clock=[datetime(2026,12,29,18,6,tzinfo=engine.Z).timestamp()];runs=[]
    log={'alerts':{'x':dict(market='NAS100',result=None,t=clock[0]*1000)},'posted':'2026-12-25'}
    class D(datetime):
        @classmethod
        def now(cls,tz=None):return datetime.fromtimestamp(clock[0],tz)
    monkeypatch.setattr(bot,'datetime',D);monkeypatch.setattr(bot.time,'time',lambda:clock[0]);monkeypatch.setattr(bot.time,'sleep',lambda s:clock.__setitem__(0,clock[0]+s))
    monkeypatch.setattr(bot.score,'load',lambda:log);monkeypatch.setattr(bot,'daily_all',lambda *a:True);monkeypatch.setattr(sys,'argv',['bot.py'])
    for n in('taps_step','status_step'):monkeypatch.setattr(bot,n,lambda *a:None)
    def once(*a):
        runs.append(1)
        if len(runs)==4:log['alerts']['x']['result']='cancel'
    monkeypatch.setattr(bot,'once',once);bot.main();assert len(runs)==4
def test_status_shows_his_picks():
    a=dict(market='NAS100',d=1,t=NOW-9,entry=1.,stop=.5,target=2.,result='win',r=2.,end=NOW,week=None,taps=[[NOW-9,'took',[]]])
    assert 'You took: **+2.0R**, 1 won' in status.text({'alerts':{'a':a}},{},(),NOW)
