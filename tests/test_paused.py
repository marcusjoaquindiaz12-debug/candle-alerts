import os,sys
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot
def test_paused_market_is_never_fetched(monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path);asked=[]
    def feed(sym):asked.append(sym);raise RuntimeError('no candles in this test')
    monkeypatch.setattr(bot,'MARKETS',{n:(feed,)+m[1:] for n,m in bot.MARKETS.items()});fails={}
    bot.once({},fails)
    assert bot.PAUSED==('GOLD','US30') and bot.MARKETS['NAS100'][1] in asked
    for n in bot.PAUSED:assert bot.MARKETS[n][1] not in asked and n not in fails
