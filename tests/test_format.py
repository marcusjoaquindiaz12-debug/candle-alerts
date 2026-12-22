import os,sys
from datetime import datetime
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chart
def test_format_has_no_leading_zeros():
    assert chart.fmt(datetime(2026,12,5,9,5),'%b %-d %-I:%M %p')=='Dec 5 9:05 AM'
