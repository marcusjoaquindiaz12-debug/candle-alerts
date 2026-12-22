# candle-alerts

Checks 5-minute candles and posts chart alerts to a private Discord channel. It never places trades.

After Friday's New York session it posts a scorecard: every alert's result and the running total (`score.py`).

A setup that only misses its MSS close gets a silent preview, which is updated each candle and deleted when the setup confirms or dies.

NAS100 also has a daily buy (`daily.py`), checked just after the session opens at 18:00 New York.
