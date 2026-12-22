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
