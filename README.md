# candle-alerts

Checks 5-minute candles and posts chart alerts to a private Discord channel. It never places trades.

After Friday's New York session it posts a scorecard: every alert's result and the running total (`score.py`).

React to an alert to record what you did: ✅ took it, ❌ skipped it, ⏰ missed it. After ❌ you can add why: 📰 news, 📉 market looked wrong, 🤏 bad stop or target. React before the trade ends, or it does not count.

One silent status message shows open setups, recent alerts, results so far and how your choices did (`status.py`, `taps.py`).

A setup that only misses its MSS close gets a silent preview, which is updated each candle and deleted when the setup confirms or dies.

NAS100 also has a daily buy (`daily.py`), checked just after the session opens at 18:00 New York.
