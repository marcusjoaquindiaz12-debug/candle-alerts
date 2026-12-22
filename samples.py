"""Post one of every message the bot can send, from old setups and marked TEST. Reads and writes no state.

Gold and NAS100 5M setups come from Yahoo futures, which go back further than the live feed, so prices differ a little."""
import time
import bot,chart,daily,engine,feeds,score
from chart import ph

def yahoo60(symbol):
    get=feeds._get
    feeds._get=lambda u,b=None:get(u.replace('range=1mo','range=60d'),b)
    try:return feeds.yahoo(symbol)
    finally:feeds._get=get

def patient(get):
    def f(*a):
        for n in range(5):
            try:return get(*a)
            except OSError:
                if n==4:raise
                time.sleep(15)
    return f
feeds._get=patient(feeds._get) # the free feed limits how often it can be asked

def test(text,when):return f"TEST, old one from {ph(when,'%b %-d')}. Do not trade.\n"+text
def send(text,png=None,silent=False):bot.post(text,png,silent=silent);print('sent:',text.replace('\n',' / '),flush=True);time.sleep(3)
def last(ev,ok):return [e for e in ev if ok(e)][-1]

def main():
    log=dict(alerts={},posted=None);S={}
    for name,sym in (('NAS100','NQ=F'),('GOLD','GC=F')):
        dec=bot.MARKETS[name][2];found=[];B,ev=bot.scan(name,yahoo60(sym),dec,bot.hours(name,bot.MARKETS[name][1]),found);by={}
        for e in ev:by.setdefault((e['armT'],e['d']),[]).append(e)
        for (t,d),es in by.items():score.record(log,f'{name}|{t}|{d}',name,es)
        won=[es for es in by.values() if es[-1]['kind']=='win'];S[name]=(B,(won or list(by.values()))[-1],found,dec)
        print(name,len(B),'bars',[(ph(es[0]['armT'],'%b%d %H:%M'),es[-1]['kind']) for es in by.values()],len(found),'previews')
    feed,sym,dec5=bot.MARKETS['NAS100'];D=daily.sessions(engine.tag(feed(sym)),engine.tag(bot.hours('NAS100',sym))) # all prices are in before anything is posted
    tag=lambda t:t.replace('@everyone ','@everyone TEST ',1)
    for name in S: # 1 and 2: the signal, then its follow-ups
        B,es,_,dec=S[name];e=es[0]
        send('@everyone '+test(bot.order_msg(name,e,dec).replace('@everyone ',''),e['armT']),bot.draw(B[:e['i']+1],e,name,dec))
        if name=='NAS100':
            for x in es[1:]:send(tag(bot.follow_msg(name,x)))
    name,(B,_,found,dec)=next((n,v) for n,v in S.items() if v[2]);e=found[-1] # 3: preview
    send(test(bot.preview_msg(name,e,dec),B[e['i']][0]),bot.draw(B[:e['i']+1],e,name,dec,tag=bot.TAG[name]),silent=True)
    name,dec='NAS100',dec5;ev=daily.events(D,False,dec) # 4: daily buy and its sell
    s=last(ev,lambda e:e.get('why')=='strong');o=last(ev,lambda e:e['kind']=='order' and e['armT']==s['armT'])
    send('@everyone '+test(bot.daily_msg(name,o,dec).replace('@everyone ',''),o['t']),chart.draw_daily(D[:o['i']+1],o,name,dec))
    send('@everyone '+test(bot.daily_msg(name,s,dec).replace('@everyone ',''),s['t']))
    for e in ev: # 5: scorecard, built only from the old setups above
        if e['kind']=='order' and e['armT']>S['NAS100'][0][0][0]:score.record(log,f"d|{e['armT']}|1",name+' daily',[x for x in ev if x['armT']==e['armT']])
    week=score.last_close(bot.datetime.now(engine.Z))
    cut=bot.datetime.fromisoformat(week).timestamp()*1000-6*86400_000
    for a in log['alerts'].values():
        if a['end'] and a['end']<cut:a['week']='old'
    send('TEST scorecard, filled with old setups. Not your real results.\n'+score.weekly(log,week))
if __name__=='__main__':main()
