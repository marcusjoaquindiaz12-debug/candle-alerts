import json,os,sys
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest,bot
B=[(i*300_000,10,11,9,10) for i in range(5)]
def pre(i=4,d=1,entry=100.):return dict(i=i,d=d,entry=entry,stop=90,target=110,pic=dict(mss=(105,1,i)))
@pytest.fixture
def chat(monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path);monkeypatch.setattr(bot,'draw',lambda *a,**k:b'png');log=[]
    def send(text,png,edit=None,silent=False):
        assert silent and '@everyone' not in text;log.append(('edit' if edit else 'new',text));return edit or f'm{len(log)}'
    return log,send,lambda mid:log.append(('del',mid))
def test_life_of_a_preview(chat):
    log,send,drop=chat;live={};go=lambda f:bot.sync_previews('NAS100',B,f,1,live,send,drop)
    go([pre()]);go([pre()]);go([pre(entry=101.)]);go([pre(i=3)]);go([])
    assert [x[0] for x in log]==['new','edit','del'] and live=={} and log[-1][1]=='m1'
def test_markets_and_sides_are_separate(chat):
    log,send,drop=chat;live={'GOLD|1':['g','x']};bot.sync_previews('NAS100',B,[pre(),pre(d=-1)],1,live,send,drop)
    assert set(live)=={'GOLD|1','NAS100|1','NAS100|-1'}
def test_message_deleted_by_hand(chat):
    log,send,_=chat;live={'NAS100|1':['m','old']}
    def gone(*a,**k):raise bot.Gone('x')
    bot.sync_previews('NAS100',B,[pre()],1,live,gone,gone);assert live['NAS100|1'][0]=='m'
    bot.sync_previews('NAS100',B,[],1,live,gone,gone);assert live=={}
def test_failed_delete_is_retried_and_does_not_raise(chat,monkeypatch):
    os.makedirs('state');json.dump({'NAS100|1':['m','x']},open(bot.PREVIEWS,'w'))
    def boom(m):raise RuntimeError('x')
    monkeypatch.setattr(bot.sync_previews,'__defaults__',(bot.post,boom))
    bot.previews_step('NAS100',B,[],1);assert json.load(open(bot.PREVIEWS))=={'NAS100|1':['m','x']}
