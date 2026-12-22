"""Seconds to wait before the next run should start: none during the trading day, otherwise until the next start:
01:45 New York on weekdays, or 18:02 Sunday to Thursday for the short daily check.
Capped at 5.5 hours because one GitHub job may last 6; the next run then waits again."""
from datetime import datetime,timedelta
from bot import EVENING,STOP_AT
from engine import Z
CAP=5.5*3600
def wait(now):
    n=now.astimezone(Z)
    if n.weekday()<5 and n.hour*60+n.minute<STOP_AT:start=datetime(n.year,n.month,n.day,1,45,tzinfo=Z)
    else:
        at=lambda k,m:datetime.combine(n.date()+timedelta(days=k),datetime.min.time(),Z).replace(hour=m//60,minute=m%60)
        start=min(t for k in range(4) for m in(105,EVENING[0]) if (t:=at(k,m))>n and t.weekday() in((0,1,2,3,4) if m==105 else(6,0,1,2,3)))
    return int(min(CAP,max(0,start.timestamp()-n.timestamp())))
if __name__=='__main__':print(wait(datetime.now(Z)))
