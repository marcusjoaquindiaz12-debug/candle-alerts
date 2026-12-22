"""Seconds to wait before the next run should start: none during the trading day, otherwise until 01:45 New York on the next weekday.
Capped at 5.5 hours because one GitHub job may last 6; the next run then waits again."""
from datetime import datetime,timedelta
from bot import STOP_AT
from engine import Z
CAP=5.5*3600
def wait(now):
    n=now.astimezone(Z)
    if n.weekday()<5 and n.hour*60+n.minute<STOP_AT:day=n.date()
    else:
        day=n.date()+timedelta(days=1)
        while day.weekday()>4:day+=timedelta(days=1)
    start=datetime(day.year,day.month,day.day,1,45,tzinfo=Z)
    return int(min(CAP,max(0,start.timestamp()-n.timestamp())))
if __name__=='__main__':print(wait(datetime.now(Z)))
