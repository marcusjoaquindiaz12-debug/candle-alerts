import json,os,sys
from datetime import datetime
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest,bot,score
from engine import Z
T=int(datetime(2026,12,22,9,0,tzinfo=Z).timestamp()*1000)
def ev(kind,t,**k):return dict(kind=kind,t=t,armT=T,d=1,entry=100,stop=90,target=110,**k)
def at(*a):return datetime(*a,tzinfo=Z)
@pytest.fixture(autouse=True)
def here(tmp_path,monkeypatch):monkeypatch.chdir(tmp_path)
def new(posted='2026-12-18'):return {'alerts':{},'posted':posted}

def test_last_close_changes_on_friday_afternoon():
    assert score.last_close(at(2026,12,25,14,39))=='2026-12-18'
    assert score.last_close(at(2026,12,25,14,40))=='2026-12-25'
    assert score.last_close(at(2026,12,28,3,0))=='2026-12-25'
def test_first_run_only_marks_the_start():
    log=score.load();assert score.due(log,at(2026,12,22,5,0)) is None and log['posted']=='2026-12-18'
def test_record_is_repeatable_and_keeps_first_result():
    log=new();E=[ev('order',T),ev('fill',T+1),ev('win',T+2,r=1.0)]
    for n in(1,2,3,3):score.record(log,'k','NAS100',E[:n])
    a=log['alerts']['k'];assert (a['result'],a['r'],a['end'],len(log['alerts']))==('win',1.0,T+2,1)
def test_each_result_is_reported_once_and_open_ones_wait():
    log=new();score.record(log,'a','NAS100',[ev('order',T),ev('win',T+2,r=1.0)]);score.record(log,'b','GOLD',[ev('order',T)])
    s=score.weekly(log,'2026-12-25');assert '**+1.0R**, 1 won, 0 lost (100%)' in s and 'Still open: 1' in s
    score.close_week(log,'2026-12-25');score.record(log,'b','GOLD',[ev('order',T),ev('loss',T+9,r=-1)])
    s=score.weekly(log,'2027-01-01');assert 'This week: **-1.0R**, 0 won, 1 lost' in s and ': **+0.0R**, 1 won, 1 lost (50%)' in s
def test_cancelled_is_not_a_trade():
    log=new();score.record(log,'a','US30',[ev('order',T),ev('cancel',T+2,why='ran')])
    assert 'This week: no trades filled, 1 cancelled' in score.weekly(log,'2026-12-25')
def test_quiet_week_and_length_limit():
    assert 'no trades filled' in score.weekly(new(),'2026-12-25')
    log=new()
    for i in range(80):score.record(log,str(i),'NAS100',[ev('order',T),ev('loss',T+i,r=-1)])
    assert len(score.weekly(log,'2026-12-25'))<2000
def test_failed_post_is_retried_and_success_is_not_repeated():
    log=new();got=[];boom=lambda t:(_ for _ in ()).throw(RuntimeError('x'));go=lambda s:bot.scorecard({},{},log,at(2026,12,25,14,41),send=s,refresh=lambda *a:None)
    go(boom);assert log['posted']=='2026-12-18'
    go(got.append);go(got.append);assert len(got)==1 and json.load(open(score.LOG))['posted']=='2026-12-25'
def test_broken_file_does_not_stop_the_bot():
    os.makedirs('state');open(score.LOG,'w').write('{');assert score.load()['alerts']=={} and os.path.exists(score.LOG+'.broken')
