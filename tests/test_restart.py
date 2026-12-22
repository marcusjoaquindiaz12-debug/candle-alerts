import os,sys
from datetime import datetime,timedelta
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from restart import wait,CAP
from engine import Z
def at(*a):return datetime(*a,tzinfo=Z)
def test_no_wait_in_the_trading_day():assert wait(at(2026,12,22,10,36))==0 and wait(at(2026,12,22,14,39))==0
def test_waits_for_the_next_morning():assert wait(at(2026,12,22,22,0))==3.75*3600 and wait(at(2026,12,23,0,45))==3600
def test_any_start_reaches_every_weekday_morning_on_time():
    for h in range(0,24*7*4):
        t=at(2027,3,1)+timedelta(minutes=15*h) # includes the March clock change
        for _ in range(20):
            w=wait(t);assert 0<=w<=CAP
            if not w:break
            t=datetime.fromtimestamp(t.timestamp()+w+60,Z)
        assert w==0 and t.weekday()<5 and (h<0 or t.hour*60+t.minute<14*60+40)
        if h and wait(at(2027,3,1)+timedelta(minutes=15*h)):assert (t.hour,t.minute)==(1,46)
