"""Daily buy rule: buy the open after a weak close, leave at the open after a close in the top half. Buys only.

A day is one session, 18:00 to 17:00 New York. Close in the bottom 20% of its range: buy the next open, stop 2 ATR(14) below.
Close in the top half: sell at the next open.
Backup buy: QUIET days after the last buy, buy the next open whatever the close was, with the same stop and exit. events() replays all sessions, so the same candles always give the same trades.
"""
from datetime import date,datetime,timedelta
from engine import Z
LOW,HIGH,ATRS,LEN,WARM=.2,.5,2.,14,20
QUIET=7 # calendar days since the last buy
MIN_BARS=100 # shorter sessions are holidays

def closed(d):
    """Days the index does not trade at all: New Year, Good Friday, Christmas (or the weekday they are kept on)."""
    a,b,c=d.year%19,d.year//100,d.year%100;h=(19*a+b-b//4-(b-(b+8)//25+1)//3+15)%30;l=(32+2*(b%4)+2*(c//4)-h-c%4)%7;m=(a+11*h+22*l)//451
    easter=date(d.year,(h+l-7*m+114)//31,(h+l-7*m+114)%31+1)
    kept=lambda x:x+timedelta(days=1) if x.weekday()==6 else x
    xmas=date(d.year,12,25);xmas=xmas-timedelta(days=1) if xmas.weekday()==5 else kept(xmas)
    return d in(easter-timedelta(days=2),kept(date(d.year,1,1)),xmas)

def today(now):
    """Day number of the session that is running now, or of the next one if the market is shut."""
    n=now.astimezone(Z);d=n.date()+timedelta(days=n.hour>=17)
    while d.weekday()>4:d+=timedelta(days=1)
    return d.toordinal()
def finished(day,now):return now>=datetime.combine(date.fromordinal(day),datetime.min.time(),Z).replace(hour=17)

def sessions(five,hourly=()):
    """[first ms, open, high, low, close, day number] per session from tagged bars. The last one may still be running.

    Hourly bars fill in the older sessions that the 5M candles do not reach back to."""
    def group(B):
        D={}
        for b in B:
            x=D.setdefault(b[7],[b[0],b[1],b[2],b[3],b[4],b[7],0]);x[2]=max(x[2],b[2]);x[3]=min(x[3],b[3]);x[4]=b[4];x[6]+=1
        return D
    F=group(five);first=min(F)+1 if hourly else 0 # the oldest 5M session is cut off
    D={k:v for k,v in group(hourly).items() if k<first};D.update({k:v for k,v in F.items() if k>=first});last=max(D)
    return [D[k][:6] for k in sorted(D) if not closed(date.fromordinal(k)) and (k==last or D[k][6]>=(MIN_BARS if k>=first else MIN_BARS/12))]

def events(D,done,rnd=1,quiet=QUIET):
    """D = sessions, done = whether the last one has finished. Returns order, win and loss events, oldest first.

    quiet=None leaves out the backup buys. An order with quiet=True is a backup buy."""
    ev=[];pos=None;last=None;leave=False;atr=None;prev=None # prev = (strength, atr) of the finished session before
    for i,(t,o,h,l,c,day) in enumerate(D):
        end=i<len(D)-1 or done
        def close(px,why):
            r=(px-pos['e'])/pos['q'];ev.append(dict(pos['x'],kind='win' if r>0 else 'loss',t=t,r=r,why=why,price=round(px,rnd)))
        fresh=False
        if leave:close(o,'strong');pos=None;leave=False
        elif pos is None and i>WARM and (prev[0]<LOW or (quiet and last and day-last>=quiet)):
            last=day;q=ATRS*prev[1];fresh=True;x=dict(kind='order',t=t,armT=t,d=1,entry=round(o,rnd),stop=round(o-q,rnd),target=None,i=i,strength=prev[0],quiet=prev[0]>=LOW);pos=dict(e=o,q=q,s=o-q,x=x);ev.append(x)
        if pos:
            if not fresh and o<=pos['s']:close(o,'stop');pos=None
            elif l<=pos['s']:close(pos['s'],'stop');pos=None
        if end:
            s=(c-l)/max(h-l,1e-9);tr=h-l if i==0 else max(h,D[i-1][4])-min(l,D[i-1][4]);atr=tr if i==0 else atr+(tr-atr)/LEN;prev=(s,atr)
            leave=bool(pos) and s>HIGH
    return ev
