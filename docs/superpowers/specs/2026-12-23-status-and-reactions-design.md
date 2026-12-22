# Status message and alert reactions: design

Status: approved by the owner on 2026-12-23. Built on branch `status-and-reactions`.

## Why

The owner checks the market before taking an alert, so some alerts are taken and some are skipped. Nothing records which. The goal is to improve the bot and its win rate by learning whether that judgment adds something, and why.

## Goals

- See open setups, recent alerts, live results against the backtest, and each market's stage in one Discord message.
- Record taken, skipped or missed for each alert with one tap.
- Turn repeated skip reasons into rule ideas that can be tested on old candles.

## Not included

- No change to entry, stop, target or filter rules.
- No automatic rule changes from live results.
- No tracking of actual entries and exits. Results are the alert's own result.
- No app, hosting or new secret.

## Must not happen

- A problem with reactions or the status message delays, repeats or stops an alert.
- Owner choices or results appear in the repo or in the public run log.
- A higher win rate is bought with lower total R, for example by moving targets closer.

## Approaches

1. Status message only. Simplest, but cannot tell what was taken.
2. **Status message plus reactions. Picked by the owner:** one tap, and it fits the current routine.
3. Private app with a trade log. Records real entries and exits, but needs hosting, login, a new secret and typing for every trade.

## Reactions

| Tap | Meaning |
|---|---|
| ✅ | Took it |
| ❌ | Looked at it and skipped it |
| ⏰ | Missed it (asleep, busy, too late) |

Optional second tap after ❌, for the reason: 📰 news, 📉 market looked wrong, 🤏 stop or target looked bad.

- Missed is separate from skipped, because missing an alert is not a judgment about it.
- No tap means unanswered. It is never counted as skipped.
- A choice counts only if the bot saw it before the trade's result. This stops hindsight from changing the numbers.
- A changed tap is accepted until the result. Conflicting main taps count as unanswered.
- Cancelled orders are left out of the comparison.
- The channel is private, so every reaction is treated as the owner's.

## Status message

- One silent message, edited in place. The owner pins it once.
- Updated after each candle check, and only if its content changed, apart from the time.
- Shows open setups, the last 5 alerts, live results per market, stage per market, and taken / skipped / missed totals.
- Shows both win rate and R.
- Expected NAS100 sweep result, before spread: 84 trades, 50% wins, +0.5R per trade. This matches how live results are counted.
- The tested daily buy result is after spread (359 trades, about +0.11R per trade). It is labelled that way until a before-spread figure is taken from the research files.
- Below 30 filled trades, a market's live result is marked "too early to judge".

## Using it to improve the bot

1. A skip reason that keeps coming up becomes a rule idea.
2. The pass mark is written down first.
3. Settings are chosen on 2016-22, checked on 2023-26 and compared with random entries.
4. It goes live only if it raises R after spread, not only win rate.

NAS100 sweeps averaged about 8 trades a year in testing, so live taps alone will not prove a rule. They supply ideas; old candles test them.

## Left to the builder

- New alerts must return their message id. If the id cannot be read, the alert still counts as sent.
- Message ids and choices live in `state/`, with the existing state files.
- Reactions are read only for alerts without a result.
- Failures are caught and printed without message content, as previews do now.
- Alerts sent before this change have no saved id, so they stay unanswered.

## Checks

- First step: post one test message, tap it, and confirm that the webhook can read the reaction. If it cannot, stop and return to the owner, because a bot token would be needed.
- Tests: each tap, changed and conflicting taps, a tap after the result, a deleted message, and a Discord failure during an alert.
- All existing tests pass. Rules are untouched, so the engine gives the same trades.
- Going live needs a restart, which the owner approves separately.
