import json,os,sys
from datetime import date,datetime,timedelta
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest,bot,daily,score
from engine import Z
@pytest.fixture(autouse=True)
def here(tmp_path,monkeypatch):monkeypatch.chdir(tmp_path);monkeypatch.setattr(bot,'draw_daily',lambda *a:b'png')
def at(*a):return datetime(*a,tzinfo=Z)
ms=lambda t:int(t.timestamp()*1000)
def bars(days):
    """5M candles for {date: (open, high, low, close)}: a session of 276, or only the first when close is None."""
    out=[]
    for d,(o,h,l,c) in days.items():
        t=datetime(d.year,d.month,d.day,tzinfo=Z)-timedelta(hours=6);n=1 if c is None else 276
        for i in range(n):p=o if i<275 else c;out.append((ms(t)+i*300_000,p,h if i==5 else p,l if i==6 else p,p))
    return out
def calm(n=30,end=date(2026,12,21)): # quiet days closing mid range
    D={};d=end
    while len(D)<n:
        if d.weekday()<5:D[d]=(100.,105.,95.,100.)
        d-=timedelta(days=1)
    return dict(sorted(D.items()))
def go(days,now,sent,log=None):
    got=[];up=bot.daily_step('NAS100',bars(days),[],1,sent,log,lambda t,png=None:got.append(t),now);return got,up
W,X,Y,V=date(2026,12,22),date(2026,12,23),date(2026,12,24),date(2026,12,28)
def test_buy_then_sell_once_each():
    D=calm();sent={};log={'alerts':{},'posted':None};D[W]=(100.,105.,95.,95.5)
    got,up=go(D,at(2026,12,22,17,5),sent,log);assert got==[] and not up # closed weak, new session not open yet
    D[X]=(96.,96.,96.,None);got,up=go(D,at(2026,12,22,18,6),sent,log);assert up and len(got)==1 and 'BUY now, about 96.0' in got[0] and 'Stop 76.0' in got[0]
    assert go(D,at(2026,12,22,18,7),sent,log)[0]==[]
    D[X]=(96.,106.,95.,105.);assert go(D,at(2026,12,23,17,5),sent,log)[0]==[] # strong close: leave at the next open
    D[Y]=(107.,107.,107.,None);got,_=go(D,at(2026,12,23,18,6),sent,log);assert len(got)==1 and 'SELL now' in got[0] and 'at 107.0' in got[0]
    assert go(D,at(2026,12,23,18,7),sent,log)[0]==[]
    a,=log['alerts'].values();assert (a['market'],a['result'])==('NAS100 daily','win') and abs(a['r']-11/20)<.02
def test_stop_hit_and_gap():
    D=calm();sent={};D[W]=(100.,105.,95.,95.5);D[X]=(96.,96.,96.,None);go(D,at(2026,12,22,18,6),sent)
    D[X]=(96.,97.,70.,90.);got,_=go(D,at(2026,12,23,17,1),sent);assert got==['@everyone ❌ **NAS100 DAILY: stop hit, -1.0R.**']
def test_too_late_or_missed_is_skipped():
    D=calm();D[W]=(100.,105.,95.,95.5);D[X]=(96.,96.,96.,None)
    assert len(go(D,at(2026,12,23,1,55),{})[0])==1 and go(D,at(2026,12,23,2,5),{})[0]==[]
    D[X]=(96.,106.,95.,105.);D[Y]=(107.,107.,107.,None);assert go(D,at(2026,12,23,18,6),{})[0]==[]
def test_christmas_is_not_a_session():
    D=calm();D[W]=(100.,105.,95.,100.);D[X]=(100.,105.,95.,100.);D[Y]=(100.,105.,95.,95.5);D[date(2026,12,25)]=(96.,96.,96.,None);sent={}
    got,up=go(D,at(2026,12,24,18,6),sent);assert got==[] and up # nothing to wait for
    D[V]=(97.,97.,97.,None);got,_=go(D,at(2026,12,27,18,6),sent);assert 'BUY now, about 97.0' in got[0]
def test_closed_days():
    assert [d for y in(2026,2027) for i in range(365) if daily.closed(d:=date(y,1,1)+timedelta(days=i))]==[date(2026,1,1),date(2026,4,3),date(2026,12,25),date(2027,1,1),date(2027,3,26),date(2027,12,24)]
def test_evening_window():
    assert bot.evening(at(2026,12,20,18,5)) and bot.evening(at(2026,12,24,18,2)) and not bot.evening(at(2026,12,25,18,5)) and not bot.evening(at(2026,12,22,17,59))
def test_failure_does_not_raise(monkeypatch):
    monkeypatch.setitem(bot.MARKETS,'NAS100',(lambda s:1/0,'x',1));assert bot.daily_all() is False
def test_evening_run_checks_once_and_stops(monkeypatch):
    import sys as y;clock=[at(2026,12,22,18,3)];calls=[]
    class D(datetime):
        @classmethod
        def now(c,tz=None):return clock[0]
    monkeypatch.setattr(bot,'datetime',D);monkeypatch.setattr(bot.time,'sleep',lambda s:clock.__setitem__(0,clock[0]+timedelta(seconds=s)))
    monkeypatch.setattr(bot,'daily_all',lambda log:(calls.append(clock[0]),len(calls)==3)[1]);monkeypatch.setattr(bot,'once',lambda *a:1/0);monkeypatch.setattr(bot,'scorecard',lambda *a:None);monkeypatch.setattr(y,'argv',['bot.py'])
    bot.main();assert len(calls)==3 and calls[0]>=at(2026,12,22,18,5,5)
    calls[:]=[0]*5;clock[0]=at(2026,12,22,19,29);bot.main();assert clock[0]>=at(2026,12,22,19,30) # gives up, the next morning catches up
def test_backup_buy_after_quiet_days():
    D=calm(45,date(2026,12,28));k=list(D);D[k[-6]]=(100.,105.,95.,95.5);D[k[-5]]=(96.,106.,95.,105.) # weak close, buy on 22 Dec, strong close: sold on 23 Dec
    assert k[-5]==date(2026,12,22);O=lambda D,q:[e for e in daily.events(daily.sessions(bot.engine.tag(bars(D))),True,quiet=q) if e['kind']=='order']
    assert [e['quiet'] for e in O(D,7)]==[False] and len(O(D,None))==1
    a,b=date(2026,12,29),date(2026,12,30);sent={};D[a]=(101.,101.,101.,None);got,_=go(D,at(2026,12,28,18,6),sent);assert len(got)==1 and 'BACKUP BUY now, about 101.0' in got[0] and '7 days without a daily buy' in got[0]
    D[a]=(101.,111.,100.,110.);D[b]=(112.,112.,112.,None);got,_=go(D,at(2026,12,29,18,6),sent);assert len(got)==1 and 'SELL now' in got[0]
    assert go(D,at(2026,12,29,18,7),sent)[0]==[] # and no new backup buy yet
def test_sells_after_a_close_in_the_top_half():
    def day(c):
        D=calm();sent={};D[W]=(100.,105.,95.,95.5);D[X]=(96.,96.,96.,None);go(D,at(2026,12,22,18,6),sent)
        D[X]=(96.,106.,95.,c);D[Y]=(c,c,c,None);return go(D,at(2026,12,23,18,6),sent)[0]
    assert day(100.)==[] and 'SELL now' in day(101.)[0] # 45% and 55% of the day's range
def test_no_backup_before_a_first_buy():assert not daily.events(daily.sessions(bot.engine.tag(bars(calm(40)))),True)
