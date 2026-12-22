import json,os,sys
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest,bot,status
from datetime import datetime,timedelta
from engine import Z
NOW=2_000_000_000_000
@pytest.fixture(autouse=True)
def here(tmp_path,monkeypatch):monkeypatch.chdir(tmp_path)
def rec(result=None,r=0,tap=None,why=(),market='NAS100',t=NOW-3600_000,**k):
    a=dict(market=market,d=1,t=t,entry=25140.0,stop=25100.0,target=25220.0,result=result,r=r,end=t+300_000 if result else None,week=None,**k)
    if tap:a['taps']=[[t,tap,list(why)]]
    return a
def book(*a):return {'alerts':{str(i):x for i,x in enumerate(a)},'posted':None}
def text(log,sent={}):return status.text(log,sent,('GOLD',),NOW)
def test_empty_log():
    s=text(book());assert '**Open**\nNone' in s and '**Last 5 alerts**\nNone' in s and 'GOLD sweeps (paused)' in s and 'NAS100 sweeps (live): no trades filled' in s
def test_waiting_and_in_trade():
    s=text(book(rec(),rec(market='US30'),rec(market='NAS100 daily')),{'1':['order','fill']}).split('**Last')[0]
    assert 'NAS100 BUY 25,140.0, waiting for entry' in s and 'US30 BUY 25,140.0, in trade' in s and 'NAS100 daily BUY 25,140.0, in trade' in s
def test_old_open_alert_is_not_listed_as_open():
    assert '**Open**\nNone' in text(book(rec(t=NOW-15*86400_000)))
def test_choices_leave_out_cancelled():
    s=text(book(rec('win',2.0,'took'),rec('loss',-1,'skip',['news']),rec('cancel',0,'skip',['market'])))
    assert '✅ Took: **+2.0R**, 1 won, 0 lost (100%)' in s and '❌ Skipped: **-1.0R**, 0 won, 1 lost (0%)' in s and '📰 1  📉 0  🤏 0' in s and 'No answer: 0' in s
def test_too_early_until_30():
    line=lambda n:next(l for l in text(book(*[rec('win',2.0)]*n)).split('\n') if l.startswith('NAS100 sweeps'))
    assert 'Too early to judge (29 of 30 trades)' in line(29) and 'Too early' not in line(30)
def test_old_records_are_no_answer():
    s=text(book(rec('win',2.0)));assert 'No answer: 1' in s and 'no answer' in s.split('**Results')[0]
def test_length():
    s=text(book(*[rec('win',2.0,'took',t=NOW-i*1000-10_000_000) for i in range(180)],*[rec(market='NAS100 daily',t=NOW-i) for i in range(20)]))
    assert len(s)<1900 and '...and 15 more' in s
def test_posts_once_then_edits_only_on_change():
    log=book();got=[]
    def send(t,edit=None,silent=False,**k):got.append((edit,t,silent,k));return edit or '9'
    bot.status_step(log,{},send,NOW);bot.status_step(log,{},send,NOW+300_000);log['alerts']['x']=rec();bot.status_step(log,{},send,NOW+600_000)
    assert [g[0] for g in got]==[None,'9'] and all(g[2] and '@everyone' not in g[1] and 'Updated ' in g[1] and g[3]==dict(tries=1,timeout=10) for g in got)
def test_deleted_status_is_posted_again():
    ids=['9','10']
    def send(t,edit=None,**k):
        if edit:raise bot.Gone('x')
        return ids.pop(0)
    bot.status_step(book(),{},send,NOW);bot.status_step(book(rec()),{},send,NOW);assert json.load(open(bot.STATUS))['id']=='10'
def test_status_failure_is_quiet(capsys):
    bot.status_step(book(),{},lambda *a,**k:'9',NOW)
    def down(*a,**k):raise RuntimeError('private text')
    bot.status_step(book(rec()),{},down,NOW);out=capsys.readouterr();assert json.load(open(bot.STATUS))['id']=='9' and 'private' not in out.out+out.err
    got=[];bot.status_step(book(rec()),{},lambda *a,**k:got.append(k['edit']) or '9',NOW);assert got==['9'] # tried again
def test_status_uses_short_single_try(monkeypatch):
    monkeypatch.setenv('DISCORD_WEBHOOK','https://example.test/hook');seen=[]
    monkeypatch.setattr(bot,'discord',lambda *a,**k:(seen.append(k),b'{"id":"9"}')[1]);bot.post('x',silent=True,tries=1,timeout=10);bot.post('x');assert seen==[dict(tries=1,timeout=10),dict(tries=4,timeout=30)]
def test_evening_updates_after_the_daily_check(monkeypatch):
    seq=[];clock=[datetime(2026,12,22,18,5,10,tzinfo=Z)]
    class D(datetime):
        @classmethod
        def now(c,tz=None):return clock[0]
    monkeypatch.setattr(bot,'datetime',D);monkeypatch.setattr(bot.time,'sleep',lambda s:clock.__setitem__(0,clock[0]+timedelta(seconds=s)));monkeypatch.setattr(bot,'scorecard',lambda *a:None);monkeypatch.setattr(sys,'argv',['bot.py'])
    monkeypatch.setattr(bot,'daily_all',lambda log:(seq.append('daily'),len(seq)==2)[1]);monkeypatch.setattr(bot,'taps_step',lambda log:seq.append('taps'));monkeypatch.setattr(bot,'status_step',lambda *a:seq.append('status'))
    bot.main();assert seq==['daily','daily','taps','status']
def test_unchanged_status_is_refreshed_hourly_so_a_deleted_one_comes_back():
    ids=['9','10'];calls=[]
    def send(t,edit=None,**k):
        calls.append(edit)
        if edit:raise bot.Gone('x')
        return ids.pop(0)
    bot.status_step(book(),{},send,NOW);bot.status_step(book(),{},send,NOW+3_000_000);assert calls==[None]
    bot.status_step(book(),{},send,NOW+3_600_000);assert calls==[None,'9',None] and json.load(open(bot.STATUS))['id']=='10'
