# candle-alerts: notes for Claude Code

A signal bot. It checks 5-minute candles, finds setups and posts alerts with a chart image to a private Discord channel. It never places trades; the owner enters by hand. It runs on GitHub Actions, not on this computer.

This repo is public. Never commit names, account details, results tied to a person, or secrets. The Discord webhook exists only as the repo secret `DISCORD_WEBHOOK`. Never print it, ask for it in chat, or put it in a file.

## Files

| File | What it does |
|---|---|
| `engine.py` | Setup rules: sweep, displacement, MSS, FVG, order, fill, result. Also the NAS100/gold filter `day_gate`. Defaults here are the US30 rules. |
| `daily.py` | NAS100 daily buy rule and market holidays. |
| `feeds.py` | Free candles: Hyperliquid (NAS100, gold), Yahoo (US30, about 10 minutes late). |
| `bot.py` | Main loop, settings per market (`MARKETS`, `PAUSED`, `RULES`, `DAILY_ON`), messages, Discord. |
| `chart.py` | Draws the alert image. |
| `score.py` | Records each alert's result and builds the weekly scorecard. |
| `taps.py` | Turns reactions on alerts into took, skipped or missed, and the reason. |
| `status.py` | Text of the one status message. |
| `restart.py` | How many seconds to wait before the next run starts. |
| `.github/workflows/signals.yml` | Runs the bot and starts the next run. |
| `tests/` | See "Tests". |

`state/` (sent alerts, scorecard with taps, open previews, daily buys, status message) is not in git. It lives in the GitHub Actions cache, which is lost if nothing runs for 7 days.

## Current rules

Times are New York unless marked. Alerts show Philippine time. R is the distance from entry to stop.

**Sweep setups, all markets.** Price sweeps a level (10-bar swing, Asia, London or previous day) and closes back within 2 bars. Then, within 20 bars, it leaves an FVG made by a strong candle and closes beyond the last 3-bar swing (MSS). The alert is a limit order at the FVG edge, or deeper if needed for 1R. The stop is 0.1 ATR beyond the sweep. The nearest opposite level must be at least 1R away. Orders are only made 02:00-05:00 and 08:00-12:00. An unfilled order is cancelled after 30 bars, or when price reaches the opposite level first.

| Market | Status | On top of the above |
|---|---|---|
| NAS100 | Live, the owner picks (`PICK` in `bot.py`) | Every setup of the owner's model: any level, 06:00-17:00 instead of the hours above, with or against the trend, strong candle from 0.7 ATR, up to 60 bars from sweep to MSS, no setups on market holidays. Target is exactly 2R (1:2). The alert names the swept level and the 1H trend. About 4 alerts and 2.4 filled trades a week. Taking them all is about break-even at best, so the value is in his picks: taps matter here. |
| US30 | Paused (`PAUSED` in `bot.py`) | Lost after spread on OANDA prices, 2023-26: 131 trades, 37% wins, -26.7R. Engine defaults: with the 1H trend, buys below and sells above the midnight open, target is the opposite level. |
| GOLD | Paused (`PAUSED` in `bot.py`) | NAS100 rules with a 1R target. Paused because it lost on real gold prices. |

**NAS100 daily buy.** A day is 18:00-17:00. If it closes in the bottom 20% of its range, buy the next open. The stop is 2 daily ATR(14) below. Sell at the next open after a close in the top half of the range (`daily.HIGH`). Buys only.

**Backup buy.** If the last daily buy was 7 or more calendar days ago (`daily.QUIET`), buy the next open whatever the close was, with the same stop and exit. The owner wants 1-2 trades a week, and regular trades keep the account active. It is part of the daily rule and its scorecard, and its alert says BACKUP BUY. Only daily buys reset the count, not sweeps.

**Previews.** A setup that only misses its MSS close gets a silent message that is edited each candle and deleted when the setup confirms or dies. Previews never ping and never count in the scorecard.

**Learning from picks.** `score.record` keeps the swept level and 1H trend of each sweep alert (`why`). After 30 finished sweep alerts he took, compare took with skipped before changing any rule.

**Scorecard.** Posted after Friday 17:01, before spread.

**Taps.** The owner reacts to an alert: ✅ took it, ❌ skipped it, ⏰ missed it. After ❌ an optional reason: 📰 news, 📉 market looked wrong, 🤏 bad stop or target. No tap, or two different main taps, is no answer. A tap counts only if the bot saw it before the trade ended (`taps.lock`), so do not loosen that rule. Taps are read after each candle check, only for open alerts. Skip reasons are ideas to test on old candles, not proof.

**Status message.** One silent message, edited after a candle check when its text changes, and at least hourly. It shows open setups, the last 5 alerts, results against the backtest, and results by tap. If it is deleted, the bot posts a new one within an hour of running, which the owner has to pin again. Taps and status run after the alerts, with one short try each, so a Discord problem cannot hold up an alert.

## How it runs

- One run loops for up to 5.6 hours, checking just after every 5-minute close. Its `next` job then starts the next run. At night and on weekends that job only waits.
- Trading day: 01:45 to 17:01, Monday to Friday. A check at 18:02, Sunday to Thursday, handles the daily buy, and goes on only while a sweep alert is still open (`watching`). An order still open on Friday evening is followed up after the weekend.
- The hourly schedule in the workflow is only a backup. Its runs queue behind the live one.
- A run keeps the code it started with. Pushing to `main` does not change the live bot until a new run starts.
- Cancelling the live run breaks the restart chain, so a new run must be started.

## Tests

Needs Python 3.11 or newer (GitHub uses 3.13). On Windows use `.venv\Scripts\python` below, install `tzdata` too, and set `PYTHONUTF8=1` for `bot.py`. Format times with `chart.fmt` or `chart.ph`: a plain `%-I` fails on Windows.

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest pandas pyarrow
python -m pytest -q tests
python bot.py --test
```

`python bot.py --test-reactions` checks that the bot can read a tap. It needs the webhook, so run it on GitHub with both `test` and `reactions` ticked, and ask the owner first.

`python bot.py --test` uses live prices. Without `DISCORD_WEBHOOK` set it prints the alerts and saves the charts in `out/`, so nothing is sent. Keep the variable unset on this computer.

**Reproduce the tested trades.** Do this after any change to `engine.py`, `daily.py` or `RULES`. First get the 2016 to Nov 2026 candles:

```
mkdir -p research
git clone --depth 1 --filter=blob:none --sparse https://github.com/Darthh/Nasdaq-QQQ-Options-Data research/nq
git -C research/nq sparse-checkout set nasdaq100
python - <<'PY'
import glob,pandas as pd
m=pd.concat(pd.read_parquet(f) for f in glob.glob('research/nq/nasdaq100/nas100-m1/*/*.parquet')).sort_index()
m=m[~m.index.duplicated()]
m.index=m.index.tz_localize('America/New_York',ambiguous=True,nonexistent='shift_forward').tz_convert('UTC')
m.resample('5min').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna().to_pickle('research/n5.pkl')
PY
```

Then run these. The `.csv` files come from the research zip (next section).

```
python tests/match_daily.py research/n5.pkl research/signal-bot/more-algos-2026-12-22/ibs-nas100-trades-2atr.csv
python tests/replay_score.py research/n5.pkl
```

- `match_daily.py` sets the original rule (no backup, sell after a top 20% close). It should say 359 tested trades, 359 from the bot code, 0 differences.
- `replay_score.py` should show the same number of results and the same R for the engine and the scorecards, and end its first line with `True`.
- NAS100 sweeps: `bot.scan('NAS100', rows, 1, hourly_rows)` on these candles should give 1401 closed trades and +78.0R before spread. Until 30 Dec 2026 NAS100 used stricter rules (`STRICT` with `goal=2.0` and `engine.day_gate`): 84 closed trades and +42.0R, listed in `research/signal-bot/deep-test-2026-12-22/trades-NAS100.csv` (`t` = `armT`).

## Research and results

The research is not in this repo. It comes as `bot-research.zip`; unzip it in this folder and it becomes `research/`, which git ignores. If it is missing, ask the owner for it. Start with the `RESULTS.md` in each folder. Scripts there have paths from another machine, so fix those before rerunning.

Results after spread:

| Rule | 2016-22 | 2023-26 |
|---|---|---|
| NAS100 owner's setups, all taken, OANDA (live) | 897 trades, 33% wins, -56.3R | 503 trades, 35% wins, -2.8R |
| NAS100 sweeps, strict rules, 2R (until 30 Dec 2026) | 60 trades, 47% wins, +19.1R | 24 trades, 58% wins, +17.4R |
| NAS100 daily buy | 234 trades, 71% wins, +25.7R | 125 trades, 70% wins, +13.4R |
| Same, OANDA prices, no backup | 238 trades, 72% wins, +31.0R | 136 trades, 73% wins, +16.3R |
| Same, OANDA prices, backup after 14 days | 295 trades, 74% wins, +34.8R | 161 trades, 73% wins, +21.0R |
| Backup after 7 days, sell after a top-half close, OANDA (live) | 428 trades, 66% wins, +34.2R | 240 trades, 68% wins, +19.2R |

- Gold sweeps, 2011-26 on real broker prices: 136 trades, 47% wins, -24.7R. Older good gold results used a gold token (PAXG) that did not follow real gold before mid-2025. Do not trust them.
- The NAS100 sweep rules were picked from many combinations and 2023-26 has been looked at many times, so expect less than tested. Only new live trades are a clean test.
- Already tested, no gain: extra indicators, machine learning, volatility regimes, trend following, opening breakout, pairs, momentum, SMT, order blocks and breakers, 4H and weekly filters, sweeps on EUR/USD and AUD/USD. Read the matching folder before trying one again.
- For a new idea, write the pass mark first, choose settings on 2016-22, check on 2023-26, and compare with random entries.

## Safe deploy

Restarting the bot affects live alerts, so ask the owner before doing it. Changes to notes or tests need no restart.

1. Run `python -m pytest -q tests`, plus the trade checks above if the rules changed.
2. Push to `main`.
3. Start the new run first. It queues, and replaces any older waiting run that would still use the old code:
   `gh workflow run signals.yml --ref main -f test=false`
4. Find the run that is `in_progress` and cancel it. The queued one then starts:
   `gh run list --workflow signals.yml --limit 5`, then `gh run cancel <id>`
5. List the runs again. One run on the new commit must be `in_progress`. Its log should show candle checks during trading hours.

Without `gh`, use the Actions tab: signals, Run workflow, untick the test box. `test` is ticked by default and posts old setups to Discord marked TEST.

To stop the bot, disable the workflow and cancel the live run.
