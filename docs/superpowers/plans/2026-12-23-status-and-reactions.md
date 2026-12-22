# Status Message and Alert Reactions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Record taken, skipped or missed for each alert from Discord taps, and show open setups, recent alerts and live results in one silent, self-updating Discord message.

**Architecture:** Alerts keep their Discord message id in the existing scorecard record. After each candle check has sent its alerts, the bot locks finished trades, reads reactions on unfinished ones, and edits the status message. Two new pure modules hold the logic: `taps.py` (choices) and `status.py` (text). `bot.py` does the Discord calls.

**Tech Stack:** Python 3.13 on GitHub Actions, standard library, matplotlib (existing), pytest.

**Spec:** `docs/superpowers/specs/2026-12-23-status-and-reactions-design.md`

## Global Constraints

- No change to `engine.py`, `daily.py` or `RULES`.
- No new secret, hosting or runtime dependency.
- A problem with reactions or status never delays, repeats or stops an alert.
- Choices, results, message ids and the webhook never go in the repo or the run log.
- The status message never pings: `silent=True`, no `@everyone`.
- Discord messages stay under 2,000 characters.
- Work on branch `status-and-reactions`. `DISCORD_WEBHOOK` stays unset on this computer.
- Ask the owner before each push, each Discord test, and going live. Pushing to `main` counts as going live, because the next run in the chain picks it up within 5.6 hours.

## Review Focus

1. A tap made after the trade ended but before the bot noticed, including US30's 10-minute delay: not counted. (Task 3)
2. A daily trade that hits its stop, where the event time is the session open: an earlier tap still counts. (Task 3)
3. Discord is slow or down while taps are read: one short try, then give up until the next candle. (Task 4)
4. Scorecard records from before this change, with no id or taps: shown as unanswered, no crash. (Tasks 3 and 5)
5. The owner deletes the status message, or the state cache is lost: a new one is posted. (Task 5)

## Files

| File | Change |
|---|---|
| `chart.py`, `score.py` | Time formats that also work on Windows |
| `taps.py` | New: turns reactions into choices and applies the no-hindsight rule |
| `status.py` | New: builds the status text |
| `bot.py` | Message ids, reading taps, status step, live reaction check |
| `.github/workflows/signals.yml` | `reactions` input for the live check |
| `tests/test_format.py`, `test_reactions.py`, `test_taps.py`, `test_status.py` | New |
| `CLAUDE.md`, `README.md` | Notes |

---

### Task 1: Make the tests run on this computer

**Files:** Modify `chart.py`, `score.py`. Create `tests/test_format.py`.

**Interfaces:** Produces `chart.fmt(when: datetime, f: str) -> str`, which accepts `%-I` and `%-d` on every system.

- [ ] **Step 1:** Create the branch and environment:

```powershell
git switch -c status-and-reactions
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt pytest tzdata
```

- [ ] **Step 2:** Run `.venv\Scripts\python -m pytest -q tests` and note which tests fail and why. Expected: only time format errors. Stop and investigate any other cause.
- [ ] **Step 3:** Write the failing test:

```python
def test_format_has_no_leading_zeros():
    assert chart.fmt(datetime(2026,12,5,9,5),'%b %-d %-I:%M %p')=='Dec 5 9:05 AM'
```

- [ ] **Step 4:** Implement `fmt`: on Windows (`os.name=='nt'`) replace `%-` with `%#` before `strftime`. Use it in `ph`, in `draw_daily`'s axis labels, and in the header line of `score.weekly`.
- [ ] **Step 5:** Run all tests. Expected: all pass.
- [ ] **Step 6:** Commit the code and the two docs: `Make time formats work on Windows`.

### Task 2: Prove the bot can read a tap (stop point)

**Files:** Modify `bot.py`, `.github/workflows/signals.yml`. Create `tests/test_reactions.py`.

**Interfaces:** Produces:
- `bot.discord(method, url, data=None, headers={}, tries=4, timeout=30)`. Defaults keep today's behaviour.
- `bot.reactions(mid: str) -> list`: GETs `{webhook}/messages/{mid}` with `tries=1, timeout=10` and returns the message's `reactions`, or `[]`. Raises `Gone` on 404.
- `python bot.py --test-reactions`

- [ ] **Step 1:** Write failing tests, with `bot.discord` replaced and a dummy webhook variable:

```python
def test_reads_reactions(fake):   # reply: {"id":"1","reactions":[{"count":1,"emoji":{"name":"✅"}}]}
    assert bot.reactions('1')[0]['emoji']['name']=='✅' and fake.calls[0][0]=='GET'
def test_message_without_reactions(fake):   # reply: {"id":"1"}
    assert bot.reactions('1')==[]
```

- [ ] **Step 2:** Run them. Expected: FAIL, no attribute `reactions`.
- [ ] **Step 3:** Implement. `--test-reactions` silently posts `TEST. Tap ✅ on this message within 10 minutes.`, checks every 15 seconds, prints only `Tap seen` or `No tap seen`, deletes the message, and exits with code 1 if none was seen.
- [ ] **Step 4:** Add a boolean workflow input `reactions` (default false) that runs `--test-reactions` in place of `--test`. It is always started with `test=true`, so it never touches the live run or its saved state.
- [ ] **Step 5:** Run all tests, then commit: `Add a live check that the bot can read reactions`.
- [ ] **Step 6:** Ask the owner to approve pushing the branch and sending one test message. Then:

```powershell
git push -u origin status-and-reactions
gh workflow run signals.yml --ref status-and-reactions -f test=true -f reactions=true
```

`gh` is not signed in here, so the owner runs `gh auth login` first, or uses the Actions tab and picks the branch.
- [ ] **Step 7:** The owner taps ✅. Expected log line: `Tap seen`. If it says `No tap seen` although the owner tapped, **stop**: a bot token would be needed, and that is the owner's decision.

### Task 3: Turn taps into choices

**Files:** Create `taps.py`, `tests/test_taps.py`.

**Interfaces:** Works on alert records `a` from `score.json`. New optional keys: `mid` (message id), `taps` (list of `[seen_ms, main, why]`), `cut` (ms). Produces:
- `parse(reactions: list) -> tuple[str | None, list[str]]`: main is `'took'` ✅, `'skip'` ❌ or `'miss'` ⏰. It is None if there are none or more than one. `why` holds any of `'news'` 📰, `'market'` 📉, `'levels'` 🤏, in that order, and only when main is `'skip'`. Skin tones and `\ufe0f` are ignored.
- `see(a: dict, reactions: list, now: int) -> None`: appends an entry only if the choice changed.
- `lock(log: dict, now: int) -> None`: for each alert with a result and no `cut`, sets `cut`. Sweeps: `min(now, a['end'] + 300_000)`. Markets ending in ` daily`: `now`, because their event time is the session open.
- `choice(a: dict) -> tuple[str | None, list[str]]`: the last entry seen at or before `cut`, or the last entry if there is no `cut`. `(None, [])` if there is none.

- [ ] **Step 1:** Write failing tests. `r('✅')` builds a reaction list; `a(**k)` builds an alert record.

```python
def test_each_tap():
    assert parse(r('✅'))==('took',[]) and parse(r('⏰'))==('miss',[]) and parse(r('❌','🤏🏽','📰'))==('skip',['news','levels'])
def test_conflict_none_and_unknown():
    assert parse(r('✅','❌'))==(None,[]) and parse([])==(None,[]) and parse(r('🔥'))==(None,[])
def test_reason_without_skip_is_ignored():
    assert parse(r('✅','📰'))==('took',[])
def test_change_before_result_counts():
    x=a();see(x,r('❌'),1);see(x,r('❌'),2);see(x,r('✅'),3)
    assert len(x['taps'])==2 and choice(x)==('took',[])
def test_tap_after_result_does_not_count():
    x=a(market='US30',result='win',end=1_000_000,taps=[[1_200_000,'skip',[]],[1_500_000,'took',[]]])
    lock({'alerts':{'k':x}},1_900_000);assert x['cut']==1_300_000 and choice(x)==('skip',[])
def test_daily_stop_uses_time_noticed():
    x=a(market='NAS100 daily',result='loss',end=0,taps=[[5_000_000,'took',[]]])
    lock({'alerts':{'k':x}},9_000_000);assert choice(x)==('took',[])
def test_lock_happens_once():
    x=a(market='NAS100 daily',result='loss',end=0);L={'alerts':{'k':x}};lock(L,5);lock(L,9);assert x['cut']==5
def test_old_record():
    assert choice(a())==(None,[])
```

- [ ] **Step 2:** Run them. Expected: FAIL, no module `taps`.
- [ ] **Step 3:** Implement `taps.py`.
- [ ] **Step 4:** Run all tests. Expected: PASS.
- [ ] **Step 5:** Commit: `Turn Discord taps into choices`.

### Task 4: Save message ids and read taps in the loop

**Files:** Modify `bot.py`. Test in `tests/test_reactions.py`.

**Interfaces:** Consumes `bot.reactions`, `taps.see`, `taps.lock`. Produces:
- `bot.post(...)` also returns the message id for normal alerts, by always posting with `?wait=true`. If the reply to a normal alert cannot be read, it returns None and does not raise.
- `check` and `daily_step` save a returned id as `log['alerts'][k]['mid']` after `score.record`.
- `bot.taps_step(log, get=reactions, now=None) -> None`: runs `lock`, then reads alerts that have a `mid`, no result, and `t` within the last 14 days. `Gone` clears that alert's `mid` and continues. Any other error stops reading until the next candle. It also stops after 45 seconds in total. Errors print only the exception type.

- [ ] **Step 1:** Write failing tests with these names and assertions:

| Test | Asserts |
|---|---|
| `test_alert_returns_its_id` | `post('x')=='7'` for reply `{"id":"7"}`, and the url ends `?wait=true` |
| `test_unreadable_reply_still_counts_as_sent` | reply `b''` gives None, no exception, one call |
| `test_check_saves_id` | after `check` with `send` returning `'7'`, the record has `mid=='7'` |
| `test_tap_is_saved` | `taps_step` with ✅ gives `choice(...)==('took',[])` |
| `test_finished_alert_is_not_read` | `get` is never called, and `cut` is set |
| `test_deleted_alert_is_skipped` | first `get` raises `Gone`: its `mid` is None and the second alert is still read |
| `test_discord_down_stops_quietly` | `get` raises `RuntimeError`: called once for two alerts, no exception |
| `test_alerts_go_out_before_taps_are_read` | in `once`, the order of calls is every market's `check`, then `taps_step` |

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement. In `once`, call `taps_step(log)` after the market loop and before `score.save(log)`, only if `log` is not None. Wrap it so nothing it raises can escape.
- [ ] **Step 4:** Run all tests. Expected: PASS, including the older daily, preview and score tests.
- [ ] **Step 5:** Commit: `Record taps on alerts`.

### Task 5: Status message

**Files:** Create `status.py`, `tests/test_status.py`. Modify `bot.py`.

**Interfaces:** Consumes `taps.choice`, `score.tally`, `chart.ph`. Produces:
- `status.text(log: dict, sent: dict, paused: tuple, now: int) -> str`, without the update time.
- `bot.STATUS='state/status.json'`, holding `{"id": str, "body": str}`.
- `bot.status_step(log, sent, send=post, now=None) -> None`

Layout (example numbers):

```
📋 **BOT STATUS**
**Open**
NAS100 BUY 25,140.0, waiting for entry
**Last 5 alerts**
✅ +2.0R  NAS100 BUY, Tue Dec 22 9:35 PM, took
**Results before spread**
NAS100 sweeps (live): **+2.0R**, 1 won, 0 lost (100%). Too early to judge (1 of 30 trades)
 Tested: 50% wins, +0.5R per trade
NAS100 daily (live): no trades filled
 Tested: 71% wins, +0.11R per trade after spread
US30 sweeps (unproven, delayed feed): no trades filled
GOLD sweeps (paused): no trades filled
**Your choices**
✅ Took: **+2.0R**, 1 won, 0 lost (100%)
❌ Skipped: no trades filled
⏰ Missed: no trades filled
No answer: 0
Skip reasons: 📰 0  📉 0  🤏 0
Updated 9:40 PM PH
```

Rules:
- Open means no result and `t` within 14 days, newest first, at most 5, then `...and N more`. Show `None` if empty.
- An open alert is `in trade` if `'fill'` is in `sent[key]` or its market ends in ` daily`. Otherwise it is `waiting for entry`.
- Recent results use ✅, ❌, `⚠️ cancelled` or `⏳ open`, as the weekly scorecard does. The choice is shown as `took`, `skipped`, `missed` or `no answer`.
- "Too early to judge" shows below 30 wins plus losses.
- Your choices and `No answer` count only wins and losses. Skip reasons count every finished skip that was not cancelled.

- [ ] **Step 1:** Write failing tests:

| Test | Asserts |
|---|---|
| `test_empty_log` | contains `**Open**\nNone` and `GOLD sweeps (paused)` |
| `test_waiting_and_in_trade` | one of each, using `sent` with and without `'fill'`; a daily buy is `in trade` |
| `test_choices_leave_out_cancelled` | one win took, one loss skipped with 📰, one cancelled skip: `✅ Took: **+2.0R**`, `❌ Skipped: **-1.0R**, 0 won, 1 lost (0%)`, `📰 1` |
| `test_too_early_until_30` | present at 29 finished trades, absent at 30 |
| `test_old_records_are_no_answer` | a finished record without `taps` gives `No answer: 1` |
| `test_length` | 200 alerts, 20 of them open: under 1,900 characters |
| `test_posts_once_then_edits_only_on_change` | three steps, with a change before the third: calls are new, edit; all silent, no `@everyone` |
| `test_deleted_status_is_posted_again` | the edit raises `Gone`: a new message is sent and its id saved |
| `test_status_failure_is_quiet` | `send` raises `RuntimeError`: no exception, and the old id is kept |

- [ ] **Step 2:** Run them. Expected: FAIL, no module `status`.
- [ ] **Step 3:** Implement. `status_step` adds the `Updated` line, compares only the body, merges `sent` with the daily state file, and prints only the exception type on failure. Its Discord calls use `tries=1, timeout=10`, passed through new optional `post` arguments with today's defaults.
- [ ] **Step 4:** Call `status_step` in `once` after `taps_step` and `score.save`. In the evening branch of `main`, call `taps_step`, `score.save` and `status_step` once, after `daily_all` succeeds.
- [ ] **Step 5:** Run all tests. Expected: PASS.
- [ ] **Step 6:** Commit: `Add a silent status message`.

### Task 6: Notes, final checks and going live

**Files:** Modify `CLAUDE.md`, `README.md`.

- [ ] **Step 1:** In `CLAUDE.md`, add the new files, the taps and what they mean, the no-hindsight rule, the status message, `--test-reactions`, and that tests now run on Windows. In `README.md`, add the taps for the reader.
- [ ] **Step 2:** Run all tests, and `git diff main --stat -- engine.py daily.py`. Expected: all pass, and no output from the diff.
- [ ] **Step 3:** With the webhook unset, run `.venv\Scripts\python bot.py --test`. Expected: alerts are printed and charts saved in `out/`.
- [ ] **Step 4:** Commit: `Describe taps and the status message`.
- [ ] **Step 5:** Ask the owner to approve going live. Then merge to `main`, push, and follow "Safe deploy" in `CLAUDE.md`.
- [ ] **Step 6:** Confirm one run on the new commit is `in_progress`, its log shows candle checks, and the status message is in Discord. The owner pins it.
- [ ] **Step 7:** On the next real alert, the owner taps it. Confirm the choice appears in the status message after the next candle.
