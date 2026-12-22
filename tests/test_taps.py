import os,sys
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from taps import choice,lock,parse,see
def r(*names):return [dict(count=1,emoji=dict(name=n)) for n in names]
def a(**k):return dict(dict(market='NAS100',result=None,end=None),**k)

def test_each_tap():
    assert parse(r('✅'))==('took',[]) and parse(r('⏰'))==('miss',[]) and parse(r('❌','🤏🏽','📰'))==('skip',['news','levels'])
def test_conflict_none_and_unknown():
    assert parse(r('✅','❌'))==(None,[]) and parse([])==(None,[]) and parse(r('🔥'))==(None,[])
def test_reason_without_skip_is_ignored():
    assert parse(r('✅','📰'))==('took',[])
def test_custom_emoji_without_a_name():
    assert parse([dict(count=1,emoji=dict(id='5',name=None))]+r('✅'))==('took',[])
def test_change_before_result_counts():
    x=a();see(x,r('❌'),1);see(x,r('❌'),2);see(x,r('✅'),3)
    assert len(x['taps'])==2 and choice(x)==('took',[])
def test_removed_tap_is_no_answer():
    x=a();see(x,r('✅'),1);see(x,[],2);assert choice(x)==(None,[])
def test_nothing_is_stored_without_a_tap():
    x=a();see(x,[],1);assert not x.get('taps')
def test_tap_after_result_does_not_count():
    x=a(market='US30',result='win',end=1_000_000,taps=[[1_200_000,'skip',[]],[1_500_000,'took',[]]])
    lock({'alerts':{'k':x}},1_900_000);assert x['cut']==1_300_000 and choice(x)==('skip',[])
def test_daily_stop_uses_time_noticed():
    x=a(market='NAS100 daily',result='loss',end=0,taps=[[5_000_000,'took',[]]])
    lock({'alerts':{'k':x}},9_000_000);assert choice(x)==('took',[])
def test_lock_happens_once():
    x=a(market='NAS100 daily',result='loss',end=0);L={'alerts':{'k':x}};lock(L,5);lock(L,9);assert x['cut']==5
def test_open_alert_is_not_locked():
    x=a();lock({'alerts':{'k':x}},5);assert 'cut' not in x
def test_old_record():
    assert choice(a())==(None,[])
