"""Taps on Discord alerts: took it, skipped it or missed it, and why it was skipped.

A tap counts only if the bot saw it before the trade ended, so hindsight cannot change the numbers."""
MAIN={'✅':'took','❌':'skip','⏰':'miss'}
WHY={'📰':'news','📉':'market','🤏':'levels'} # second tap after ❌

def parse(reactions):
    """(main, why). Two different main taps, or none, is no answer: None."""
    seen={(r['emoji'].get('name') or '')[:1] for r in reactions} # first character: drops skin tones and style marks
    main=[v for k,v in MAIN.items() if k in seen];main=main[0] if len(main)==1 else None
    return main,[v for k,v in WHY.items() if k in seen] if main=='skip' else []

def see(a,reactions,now):
    """Note what is tapped now, if it changed."""
    main,why=parse(reactions);last=a['taps'][-1][1:] if a.get('taps') else [None,[]]
    if [main,why]!=last:a.setdefault('taps',[]).append([now,main,why])

def lock(log,now):
    """Fix the last moment a tap could count, once the result is known.

    That is the close of the candle that ended the trade. A daily event carries its session's open instead, so there it is now."""
    for a in log['alerts'].values():
        if a['result'] and 'cut' not in a:a['cut']=now if a['market'].endswith(' daily') else min(now,a['end']+300_000)

def choice(a):
    """(main, why) that counts for this alert."""
    ok=[t for t in a.get('taps',[]) if t[0]<=a.get('cut',t[0])]
    return (ok[-1][1],ok[-1][2]) if ok else (None,[])
