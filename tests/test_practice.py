import json,os,sys
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest,bot,engine,status,time
T=int(time.time()*1000)-3600_000;K=f'NAS100|{T}|1'
def ev(kind,t=T,**k):return dict(kind=kind,i=0,arm=0,t=t,armT=T,d=1,entry=100.,stop=90.,target=120.,**k)
@pytest.fixture
def world(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);w=dict(ev=[],got=[],loose=None)
    def scan(*a,loose={},**k):w['loose']=loose;return [],list(w['ev'])
    monkeypatch.setattr(bot,'scan',scan);monkeypatch.setattr(bot,'draw',lambda *a,**k:b'')
    w['go']=lambda sent={},send=None:bot.practice_step('NAS100',[],1,[],sent,send or (lambda t,p=None,**k:w['got'].append((t,k))))
    w['book']=lambda:json.load(open(bot.PRACTICED));return w
def test_silent_marked_and_scored_apart(world):
    world['ev']=[ev('order')];world['go']();world['go']()
    world['ev']+=[ev('fill',T+1),ev('win',T+2,r=2.)];world['go']();world['go']()
    assert len(world['got'])==3 and all('PRACTICE' in t and '@everyone' not in t and k['silent'] for t,k in world['got'])
    assert 'do not trade' in world['got'][0][0] and world['book']()['log']['alerts'][K]['r']==2. and world['loose']==bot.PRACTICE['NAS100']
    s=status.text({'alerts':{}},{},(),T,world['book']()['log']);assert 'Practice sweeps (do not trade): **+2.0R**, 1 won' in s and 'NAS100 sweeps (live): no trades filled' in s
def test_live_alert_is_not_repeated(world):
    world['ev']=[ev('order')];world['go']({K:['order']});assert not world['got'] and not world['book']()['log']['alerts']
def test_missed_setup_is_skipped(world):
    world['ev']=[ev('order'),ev('fill',T+1)];world['go']();assert not world['got']
def test_discord_problem_is_retried_and_never_raises(world):
    def boom(*a,**k):raise RuntimeError('x')
    world['ev']=[ev('order')];world['go'](send=boom);world['go']();assert len(world['got'])==1
def test_no_practice_for_other_markets(world):
    bot.practice_step('US30',[],0,None,{});assert not os.path.exists(bot.PRACTICED)
def test_gate_options():
    H=[(d*86400000,1,100+d,90+d,95+d,9,d,d,d*24+h) for d in range(30) for h in range(10)];B=[(30*86400000,1,130,129.9,130,9,30,30,720)]
    live,loose=engine.day_gate(B,H),engine.day_gate(B,H,**bot.PRACTICE['NAS100'])
    assert not live(0,1,('S',1,0)) and not live(0,1,('A',1,0)) and loose(0,1,('S',1,0)) and loose(0,1,('A',1,0)) and not loose(0,-1,('A',1,0))
