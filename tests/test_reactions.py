import json,os,sys,urllib.error
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest,bot
class Fake:
    def __init__(s):s.calls=[];s.reply=b'{"id":"1"}'
    def __call__(s,method,url,data=None,headers={},**k):s.calls.append((method,url,k));return s.reply
@pytest.fixture
def fake(monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path);monkeypatch.setenv('DISCORD_WEBHOOK','https://example.test/hook');f=Fake();monkeypatch.setattr(bot,'discord',f);return f
def tap(*names):return [dict(count=1,emoji=dict(name=n)) for n in names]

def test_reads_reactions(fake):
    fake.reply=json.dumps(dict(id='1',reactions=tap('✅'))).encode()
    assert bot.reactions('1')[0]['emoji']['name']=='✅' and fake.calls==[('GET','https://example.test/hook/messages/1',dict(tries=1,timeout=10))]
def test_message_without_reactions(fake):assert bot.reactions('1')==[]
def test_one_try_means_one_try(monkeypatch):
    n=[]
    def down(req,timeout):n.append(timeout);raise urllib.error.URLError('x')
    monkeypatch.setattr(bot.urllib.request,'urlopen',down);monkeypatch.setattr(bot.time,'sleep',lambda s:n.append('slept'))
    with pytest.raises(RuntimeError):bot.discord('GET','https://example.test',tries=1,timeout=10)
    assert n==[10]
def live(monkeypatch,replies):
    out=[];monkeypatch.setattr(bot,'post',lambda t,silent=False:(out.append(t),'7')[1] if silent else 1/0);monkeypatch.setattr(bot,'unpost',lambda m:out.append('deleted '+m))
    monkeypatch.setattr(bot,'reactions',lambda m:replies.pop(0) if replies else []);monkeypatch.setattr(bot.time,'sleep',lambda s:None);return out
def test_live_check_sees_the_tap(monkeypatch,capsys):
    out=live(monkeypatch,[[],tap('✅')]);assert bot.test_reactions() and len(out)==2 and out[1]=='deleted 7' and capsys.readouterr().out.strip()=='Tap seen'
def test_live_check_gives_up(monkeypatch,capsys):
    out=live(monkeypatch,[]);assert not bot.test_reactions() and out[1]=='deleted 7' and capsys.readouterr().out.strip()=='No tap seen'

import taps
NOW=2_000_000_000_000
def rec(**k):return dict(dict(market='NAS100',d=1,t=NOW-1000,entry=1,stop=0,target=3,result=None,r=0,end=None,week=None,mid='7'),**k)
def book(*a):return {'alerts':{str(i):x for i,x in enumerate(a)},'posted':None}
def test_alert_returns_its_id(fake):
    fake.reply=b'{"id":"7"}';assert bot.post('x')=='7' and fake.calls[0][:2]==('POST','https://example.test/hook?wait=true')
@pytest.mark.parametrize('reply',[b'',b'[]',b'{}'])
def test_unreadable_reply_still_counts_as_sent(fake,reply):
    fake.reply=reply;assert bot.post('x') is None and len(fake.calls)==1
def order(monkeypatch):
    e=dict(kind='order',t=NOW,armT=NOW,d=1,entry=1,stop=0,target=3)
    monkeypatch.setattr(bot,'scan',lambda *a:([],[e]));monkeypatch.setattr(bot,'draw',lambda *a,**k:b'');monkeypatch.setattr(bot,'order_msg',lambda *a:'x')
def test_check_saves_id(monkeypatch):
    order(monkeypatch);log=book();sent={};bot.check('NAS100',[],1,sent,send=lambda *a:'7',log=log)
    k=f'NAS100|{NOW}|1';assert log['alerts'][k]['mid']=='7'
    bot.check('NAS100',[],1,sent,send=lambda *a:1/0,log=log);assert log['alerts'][k]['mid']=='7'
def test_tap_is_saved():
    x=rec();bot.taps_step(book(x),lambda m:tap('✅'),NOW);assert taps.choice(x)==('took',[])
def test_finished_alert_is_not_read():
    x=rec(result='win',end=NOW-900_000);bot.taps_step(book(x),lambda m:1/0,NOW);assert x['cut']==NOW-600_000
def test_old_or_unknown_alerts_are_not_read(capsys):
    bot.taps_step(book(rec(t=NOW-15*86400_000),rec(mid=None)),lambda m:1/0,NOW);assert capsys.readouterr().out==''
def test_deleted_alert_is_skipped():
    x,y=rec(mid='1'),rec(mid='2')
    def get(m):
        if m=='1':raise bot.Gone('x')
        return tap('❌')
    bot.taps_step(book(x,y),get,NOW);assert x['mid'] is None and taps.choice(y)==('skip',[])
def test_discord_down_stops_quietly(capsys):
    n=[]
    def get(m):n.append(m);raise RuntimeError('private text')
    bot.taps_step(book(rec(),rec()),get,NOW);out=capsys.readouterr();assert len(n)==1 and 'private' not in out.out+out.err
def test_stops_after_45_seconds(monkeypatch):
    n=[];clock=[0]
    monkeypatch.setattr(bot.time,'monotonic',lambda:clock[0])
    def get(m):n.append(m);clock[0]+=30;return []
    bot.taps_step(book(rec(),rec(),rec(),rec()),get,NOW);assert len(n)==2
def test_alerts_go_out_before_taps_are_read(monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path);monkeypatch.setattr(bot,'PAUSED',('GOLD',));seq=[];rows=[(int(bot.time.time()*1000),1,1,1,1)]
    monkeypatch.setattr(bot,'MARKETS',{n:(lambda s:rows,)+m[1:] for n,m in bot.MARKETS.items()});monkeypatch.setattr(bot,'hours',lambda *a:None)
    monkeypatch.setattr(bot,'check',lambda name,*a,**k:(seq.append(name),[])[1]);monkeypatch.setattr(bot,'previews_step',lambda *a:None);monkeypatch.setattr(bot,'daily_all',lambda *a:True)
    monkeypatch.setattr(bot,'taps_step',lambda log:seq.append('taps'));monkeypatch.setattr(bot,'status_step',lambda *a:seq.append('status'));bot.once({},{},book());assert seq==['NAS100','US30','taps','status']
import http.client
@pytest.mark.parametrize('broken',[TimeoutError(),ConnectionResetError(),http.client.IncompleteRead(b'{')])
def test_reply_lost_after_discord_accepted_the_alert(monkeypatch,broken):
    monkeypatch.setenv('DISCORD_WEBHOOK','https://example.test/hook');n=[]
    class Reply:
        def __enter__(s):return s
        def __exit__(s,*a):return False
        def read(s):raise broken
    monkeypatch.setattr(bot.urllib.request,'urlopen',lambda *a,**k:(n.append(1),Reply())[1])
    assert bot.post('x') is None and len(n)==1 # sent once, so the caller must not see a failure
    with pytest.raises(ValueError):bot.reactions('7') # an unread message is not the same as no taps
