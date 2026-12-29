"""Text of the one status message in Discord: open setups, last alerts, results against the backtest, and the owner's taps."""
from chart import ph
from score import tally
from taps import MAIN,WHY,choice
ROWS={ # market in the scorecard: (name, stage, tested result)
 'NAS100':('NAS100 sweeps','live','50% wins, +0.5R per trade'),
 'NAS100 daily':('NAS100 daily','live','68% wins, +0.08R per trade after spread'),
 'US30':('US30 sweeps','unproven, delayed feed',None),
 'GOLD':('GOLD sweeps','live',None)}
ENOUGH=30 # finished trades before a live result says anything
SAID={'took':'took','skip':'skipped','miss':'missed',None:'no answer'}
RECENT=14*86400_000

def text(log,sent,paused,now,practice=None):
    """Everything but the update time. sent = what was posted per alert, to tell a filled order from a waiting one."""
    every=sorted(log['alerts'].items(),key=lambda x:-x[1]['t']);A=[a for _,a in every]
    side=lambda a:f"{a['market']} {'BUY' if a['d']==1 else 'SELL'}";out=['📋 **BOT STATUS**','**Open**']
    live=[(k,a) for k,a in every if a['result'] is None and a['t']>now-RECENT]
    for k,a in live[:5]:out.append(f"{side(a)} {a['entry']:,}, {'in trade' if a['market'].endswith(' daily') or 'fill' in sent.get(k,()) else 'waiting for entry'}")
    if len(live)>5:out.append(f'...and {len(live)-5} more')
    if not live:out.append('None')
    out.append('**Last 5 alerts**')
    for a in A[:5]:
        res={'win':f"✅ {a['r']:+.1f}R",'loss':f"❌ {a['r']:+.1f}R",'cancel':'⚠️ cancelled',None:'⏳ open'}[a['result']]
        out.append(f"{res}  {side(a)}, {ph(a['t']+300_000,'%a %b %-d %-I:%M %p')}, {SAID[choice(a)[0]]}")
    if not A:out.append('None')
    out.append('**Results before spread**');done=[a for a in A if a['result'] in('win','loss')]
    for m,(name,stage,tested) in ROWS.items():
        mine=[a for a in done if a['market']==m];n=len(mine)
        out.append(f"{name} ({'paused' if m in paused else stage}): {tally(mine)}"+(f'. Too early to judge ({n} of {ENOUGH} trades)' if 0<n<ENOUGH else ''))
        if tested:out.append(f' Tested: {tested}')
    mine=[a for a in (practice or {}).get('alerts',{}).values() if a['result'] in('win','loss')]
    out.append(f"🧪 Practice sweeps (do not trade): {tally(mine)}"+(f'. Too early to judge ({len(mine)} of {ENOUGH} trades)' if 0<len(mine)<ENOUGH else ''))
    out.append('**Your choices**')
    for icon,main in MAIN.items():out.append(f"{icon} {SAID[main].capitalize()}: {tally([a for a in done if choice(a)[0]==main])}")
    out.append(f'No answer: {sum(choice(a)[0] is None for a in done)}')
    why=[w for a in done for w in choice(a)[1]];out.append('Skip reasons: '+'  '.join(f'{i} {why.count(w)}' for i,w in WHY.items()))
    return '\n'.join(out)
