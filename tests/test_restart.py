import os,sys
from datetime import datetime,timedelta
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from restart import wait,CAP
from engine import Z
def at(*a):return datetime(*a,tzinfo=Z)
def test_no_wait_in_the_trading_day():assert wait(at(2026,12,22,10,36))==0 and wait(at(2026,12,22,14,39))==0
def test_waits_for_the_next_start():
    assert wait(at(2026,12,22,22,0))==3.75*3600 and wait(at(2026,12,23,0,45))==3600 # morning
    assert wait(at(2026,12,22,15,2))==3*3600 and wait(at(2026,12,22,18,6))==CAP # evening check, then the long wait
    assert wait(at(2026,12,25,14,40))==CAP and wait(at(2026,12,27,17,2))==3600 # Friday: next is Sunday evening
def test_any_start_reaches_every_start_on_time():
    starts={(1,45):(0,1,2,3,4),(18,2):(6,0,1,2,3)}
    for h in range(24*7*4):
        t=at(2027,3,1)+timedelta(minutes=15*h) # includes the March clock change
        if wait(t)==0:continue
        for _ in range(20):
            w=wait(t);assert 0<w<=CAP;t=datetime.fromtimestamp(t.timestamp()+w,Z)
            if t.weekday() in starts.get((t.hour,t.minute),()):break
        else:raise AssertionError(f'no start reached from step {h}')
