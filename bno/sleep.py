"""Bir sonraki tarama zamanına kadar bekle: TR 06:00-02:00 her 10 dk (:00,:10..), 02:00-06:00 saat başı."""
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
now = datetime.now(ZoneInfo("Europe/Istanbul"))
if 2 <= now.hour < 6:
    nxt = (now + timedelta(hours=1)).replace(minute=0, second=5, microsecond=0)
else:
    nxt = (now + timedelta(minutes=10 - now.minute % 10)).replace(second=5, microsecond=0)
time.sleep(max(30, (nxt - now).total_seconds()))
