<h1 align="center">Harness Racing API: Python SDK</h1>

<p align="center">
  <strong>The official Python client for the <a href="https://harnessracingapi.com">Harness Racing API</a>.</strong><br>
  Trotting and pacing racecards, results, odds, pool games, horse ratings and statistics from 19 countries,<br>
  over a million races back to the 1980s, with webhooks, live streaming, asyncio and whole-day archive files for pandas.
</p>

<p align="center">

  <img src="https://img.shields.io/badge/typed-mypy%20strict-blue.svg" alt="Typed">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-blue.svg" alt="MIT licence"></a>
</p>

<p align="center">
  <a href="https://harnessracingapi.com">Website</a> ·
  <a href="https://harnessracingapi.com/documentation">Documentation</a> ·
  <a href="https://harnessracingapi.com/pricing">Plans</a> ·
  <a href="https://harnessracingapi.com/account">Get a free key</a> ·
  <a href="https://harnessracingapi.com/status">Status</a> ·
  <a href="https://github.com/harness-racing/php-sdk">PHP SDK</a>
</p>

---

```python
from harness_racing import Client

hr = Client("your-key")

for race in hr.results.yesterday(country="SE").items():
    print(race["racecourse"]["name"], race["number"], race["runners"][0]["horse"]["name"])
```

## Contents

- [Why this SDK](#why-this-sdk)
- [What the API covers](#what-the-api-covers)
- [Install](#install)
- [Quick start](#quick-start)
- [Async](#async)
- [Plans and what each opens](#plans-and-what-each-opens)
- [Guide](#guide): [racecards](#racecards-and-the-race-day-bundle) · [results](#results) · [a table of runners](#a-table-of-runners-for-pandas-or-csv) · [what changed](#what-changed-since-a-time) · [odds](#odds) · [pool games](#pool-games-v75-v85-v86) · [archive and pandas](#the-archive-pandas-and-backtesting) · [horses and people](#horses-drivers-and-trainers) · [ratings and statistics](#ratings-and-statistics) · [webhooks](#webhooks) · [live stream](#the-live-stream)
- [Every endpoint](#every-endpoint)
- [Pagination](#pagination)
- [Errors](#errors)
- [Retries, timeouts and rate limits](#retries-timeouts-and-rate-limits)
- [Configuration](#configuration)
- [Django, FastAPI and Jupyter](#django-fastapi-and-jupyter)
- [Testing your own code](#testing-your-own-code)
- [AI assistants and MCP](#ai-assistants-and-mcp)
- [FAQ](#faq)

## Why this SDK

- **Every endpoint, typed.** All 83 endpoints of API v1, grouped the way you think about racing (`hr.racecards`, `hr.results`, `hr.odds`, `hr.stats`), with keyword arguments, docstrings and full type hints (`py.typed`, mypy strict).
- **Sync and async, one API.** `Client` for scripts, notebooks and Django; `AsyncClient` for FastAPI, bots and anything on asyncio. The same resources and calls, awaited.
- **Pagination done for you.** `.items()` walks every page by `next_cursor`, one page at a time, so a season of results never fills memory.
- **Built for production.** Retries with backoff on rate limits, server errors and dropped connections, honouring `Retry-After`. A spent daily quota is never retried, and a POST is never sent twice. Every exception carries the API's error code, a message written for people, the documentation link and the request id support needs.
- **Real time, three ways.** Signed [webhooks](#webhooks) with a one-line check, a [Server-Sent Events stream](#the-live-stream) that reconnects from the last event, and a [changes poller](#what-changed-since-a-time) for scratchings, driver changes and amended results.
- **Tables, not nests.** `.rows()` gives [one flat row per runner](#a-table-of-runners-for-pandas-or-csv), ready for pandas or a CSV file.
- **Backtests in minutes.** A whole day from every country as one [CSV or NDJSON file](#the-archive-pandas-and-backtesting), straight into pandas.
- **One dependency.** [httpx](https://www.python-httpx.org), with HTTP keep-alive between calls. Python 3.9 to 3.13.

## What the API covers

| | |
|---|---|
| **Countries** | Sweden, France, Norway, Finland, Denmark, Belgium, the Netherlands, Germany, Switzerland, Austria, Italy, Spain, Hungary, Ireland, Britain, the United States, Canada, Australia and New Zealand |
| **Depth** | Over a million races at more than 900 racecourses, every runner, history back to the 1980s in the deepest countries ([coverage by country and season](https://harnessracingapi.com/documentation/countries), free to read) |
| **Before the off** | Racecards with every declared runner, post, driver and trainer, and equipment where the card gives it; scratchings and driver changes as they happen; win prices read every 5 minutes in the last hour |
| **After the off** | Place, km time, final odds and prize for every finisher, the reason for every non-finisher, amended results flagged |
| **Pool games** | V75, V85, V86, V64, V65, GS75, V5, V4 and V3: legs, winning numbers and payouts |
| **Horses and people** | One id per horse, driver and trainer across every country they race in, with careers, earnings and starts |
| **Statistics** | Speed figures, nightly horse ratings, form guides, draw bias, start method, par times, track records, breaks, head to head, driver and trainer strike rates and profit, favourites, odds bands, trends |
| **Context** | Weather at the race hour, public holidays, going and temperature where they are recorded |
| **Delivery** | REST, webhooks, Server-Sent Events, whole-day CSV and NDJSON files, an [MCP server](#ai-assistants-and-mcp) for AI assistants |

## Install

```bash
pip install harness-racing
```

Then get a key. The free key takes a minute at **[harnessracingapi.com/account](https://harnessracingapi.com/account)** and reads yesterday's results for every country, every runner.

## Quick start

```python
from harness_racing import Client

with Client("your-key") as hr:          # or Client() and set HARNESS_RACING_API_KEY
    # yesterday's results in Sweden and Norway, every runner (free key)
    for race in hr.results.yesterday(country=["SE", "NO"]).items():
        print(race["racecourse"]["name"], race["number"], race.get("name"))
        for r in race["runners"]:
            print(f"  {r.get('place') or '-':<3} {r['horse']['name']:<24} km {r.get('km_time')}, odds {r.get('odds')}")

    # the same as a table: one flat row per runner
    for row in hr.results.yesterday(country="FI").rows():
        print(row["racecourse"], row["race_number"], row["horse"], row["place"], row["km_seconds"], row["odds"])
```

Both run on the free key. [`rows()`](#a-table-of-runners-for-pandas-or-csv) goes straight into pandas or a CSV file.

A response behaves like its data (`for`, `len()`, and `race["name"]` or `race.get(...)` when it is one record), and also tells you about the call:

```python
race = hr.results.get(race_id)   # one race, by an id from the results (Live plan)
race.request_id             # quote it to support
race.cache                  # "hit" or "build"
race.meta                   # paging and notes
race.rate_limit.remaining   # calls left this minute
race.data                   # the plain dict or list
race.to_dict()              # {"data": ..., "meta": ...}
```

More in [`examples/`](examples): how often the favourite won yesterday, the race day, a changes watcher, an asyncio stream, a FastAPI webhook receiver, a pandas backtest, a form guide and the pool games.

## Async

`AsyncClient` has every resource and call of `Client`; await the call, and iterate pages with `async for`:

```python
import asyncio
from harness_racing import AsyncClient

async def main():
    async with AsyncClient("your-key") as hr:
        cards, results = await asyncio.gather(
            hr.racecards.list("today", country="SE"),
            hr.results.yesterday(country="FR"),
        )
        async for race in results.items():
            print(race["id"])

asyncio.run(main())
```

## Plans and what each opens

| Plan | Opens |
|---|---|
| **Free** | Yesterday's results, every country and runner; countries, racecourses, coverage, status; pool games for yesterday |
| **Live** | Today and the cards ahead, the last 30 days of results, the race-day bundle, changes, odds and price history, game form, webhooks and the live stream |
| **Archive** | The whole history: results and meetings as far back as held, whole-day files, search, horses, drivers and trainers |
| **Complete** | Live and Archive together |
| **Analyst** | Everything, plus ratings and every statistics endpoint, pool shares and payouts |

Prices and daily limits are at **[harnessracingapi.com/pricing](https://harnessracingapi.com/pricing)**. A call to an endpoint on a bigger plan raises [`UpgradeRequiredError`](#errors), whose `plan_needed` names the plan that opens it.

## Guide

Every method maps to one endpoint; the [full list](#every-endpoint) gives each one's plan and what it returns. Countries are two-letter codes (`"SE"`, `"FR"`, `"US"`), one or a list. Dates take `"YYYY-MM-DD"`, `"today"`, `"yesterday"`, `"tomorrow"` or a `date`/`datetime`. Keyword names follow the API's, with `from_` for `from`.

### Racecards and the race-day bundle

```python
meetings = hr.meetings.list("today", country="FR")
cards    = hr.racecards.list("tomorrow", country="SE", racecourse="hr_tk_8s2m4xa")
race     = hr.racecards.race("hr_rc_7kq2wm9fx")      # card or result, every runner
runners  = hr.racecards.runners("hr_rc_7kq2wm9fx")   # saddle cloth order before the off, finishing order after

# or the whole day in one call: every meeting, race and runner, with each horse's
# form line, days since its last start and, before the off, the latest win price
for meeting in hr.days.get("today", country=["SE", "NO"]).items():
    for race in meeting["card"]:
        for r in race["runners"]:
            print(r["number"], r["horse"]["name"], r.get("form_line"), r.get("odds_now"))
```

### Results

```python
from datetime import datetime, timedelta, timezone

hr.results.yesterday(country="SE")                  # free key
hr.results.list("2026-12-20", country="FR")         # a day (Live: the last 30 days)
hr.results.get("hr_rc_7kq2wm9fx")                   # one race
hr.results.latest(since=datetime.now(timezone.utc) - timedelta(minutes=10), country="SE")
```

Each result carries every finisher's place, km time, final odds and prize, every non-finisher's reason, the race's going, weather at the race hour and `field_quality`, which counts the runners carrying each field so you know what you have before you use it.

### A table of runners, for pandas or CSV

`rows()` turns races into one flat row per runner, over every page. It works on results, racecards, one race and the race-day bundle:

```python
import pandas as pd

df = pd.DataFrame(hr.results.yesterday(country="SE").rows())     # free key
print(df[df.place == 1].groupby("racecourse").km_seconds.mean())  # the winners' average km time, in seconds
```

Without pandas, as a CSV file:

```python
import csv

rows = list(hr.results.yesterday(country="SE").rows())
if rows:
    with open("yesterday.csv", "w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, rows[0].keys())
        out.writeheader()
        out.writerows(rows)
```

Every row has the same columns, and what a race does not give is `None`:

- **The race:** `race_id`, `country`, `date`, `off`, `racecourse_id`, `racecourse`, `race_number`, `race_name`, `distance_m`, `start`, `gait`, `going`, `race_status`
- **The runner:** `number`, `post`, `start_distance_m`, `horse_id`, `horse`, `born`, `sex`, `driver_id`, `driver`, `trainer_id`, `trainer`
- **How it ended:** `status`, `place`, `km_time`, `km_seconds`, `odds`, `prize`, `currency`
- **Before the off,** from the race-day bundle: `form_line`, `days_since`, `odds_now`

For races from anywhere else, such as `archive.every_result()`, there is `runner_rows(races)`, from `harness_racing`.

### What changed since a time

New cards, scratchings, driver changes, moved off times, results in and results amended, oldest first. Ask from `next_since` each time and nothing is seen twice or missed:

```python
def on_change(c):
    print(",".join(c["kinds"]), c["racecourse"]["name"], c["number"])
    # c["scratched"], c["driver_changed"], c["amended"], c["off_was"]: the saddle numbers and times concerned

hr.changes.watch(on_change, country="SE", every=60)

# or one call at a time
page = hr.changes.since("2026-12-21T18:00:00Z", kind="scratching")
next_since = page.meta["next_since"]
```

### Odds

```python
hr.odds.get(race_id)        # every runner's win price: latest before the off, final once run, and the move
hr.odds.history(race_id)    # every price read, every 5 minutes in the last hour
hr.odds.movers("SE")        # the biggest movers across races off in the next 3 hours
```

### Pool games (V75, V85, V86)

```python
for game in hr.games.list(type=["V75", "V86"]):
    print(game["type"], game["date"], len(game["legs"]), "legs")
hr.games.get(game_id)    # legs, winning numbers, payouts by number correct (payouts on Analyst)
hr.games.form(game_id)   # every leg's runners with form, days off, driver and trainer form and the odds now
```

### The archive, pandas and backtesting

```python
# every result between two days, as far back as held (Archive plan)
for race in hr.archive.every_result("2024-01-01", "2024-12-31", country="SE"):
    ...
# the same call as the API has it: at most 31 days at a time
for race in hr.archive.results("2025-01-01", "2025-01-31", country="SE").items():
    ...
hr.archive.meetings("2025-01-01", "2025-01-31", country="FR")

# a whole day, every country, as one file: one call a day for a backtest
hr.archive.download_day("2025-06-01", "csv.gz", save_to="2025-06-01.csv.gz")   # csv, ndjson, csv.gz, ndjson.gz
for race in hr.archive.day_races("2025-06-01", country="SE"):                    # every race, as /v1/results gives it
    ...

# straight into pandas: a row per runner
import io, pandas as pd
df = pd.read_csv(io.BytesIO(hr.archive.download_day("2025-06-01", "csv", country="FR")))

hr.archive.search("Pommeau", type="horse")   # anyone by name
```

### Horses, drivers and trainers

```python
hr.horses.list("SE", born=2021, sex="mare")
hr.horses.get(horse_id)        # profile, record, best km time
hr.horses.starts(horse_id)     # every start, newest first
hr.horses.earnings(horse_id)   # prize money year by year

hr.drivers.list("NO")
hr.drivers.starts(driver_id, "2026-01-01", "2026-06-30")
hr.trainers.get(trainer_id)
```

### Ratings and statistics

Built each night from the whole archive (Analyst plan).

```python
for h in hr.ratings.horses("SE", min_figures=3).items(max=20):   # one comparable rating per horse, highest first
    print(h["rank"], h["horse"]["name"], h["rating"])

hr.stats.form_guide(race_id)       # every runner: form, last figure, driver strike rate, draw share
hr.stats.race_speed(race_id)       # a speed figure per runner
hr.stats.horse_form(horse_id, starts=10)
hr.stats.horse_km_curve(horse_id)
hr.stats.head_to_head(horse_a, horse_b)
hr.stats.draw_bias(racecourse_id, distance=2140, start="autostart")
hr.stats.start_method(racecourse_id)
hr.stats.par(racecourse_id)
hr.stats.records(racecourse_id)
hr.stats.driver(driver_id, season=2026)        # strike rate, place rate, profit at final odds
hr.stats.pairs(driver=driver_id)               # a driver for each trainer
hr.stats.favourites("FR", season=2026)
hr.stats.odds_bands("SE")
hr.stats.hot_form("trainer", country="NO")
hr.stats.leaders("driver", by="prize", country="SE", season=2026)
hr.stats.trends("km_time", "SE", from_=2016)
```

### Following horses, and what came next

```python
# when the horses you follow run next
for e in hr.racecards.entries(horse=[horse_a, horse_b]).items():
    print(e["off"], e["racecourse"]["name"], e["horse"]["name"])

# who won one of Sweden's biggest races, newest first
for w in hr.archive.big_races(race="elitloppet", limit=5):
    print(w["year"], w["horse"]["name"], w["km_time"])

# what the runners of a race did next, beside what is normal
after = hr.stats.next_starts(race_id)
print(after["won"], "of", after["run_again"], "won next time, where", after["won_normally"], "is normal")

# do horses do better with a driver than the same horses do with others?
print(hr.stats.driver_same_horse(driver_id)["figure"])
```

### Webhooks

Results pushed to your https address the moment they are final, each delivery signed.

```python
hook = hr.webhooks.create("https://example.com/hooks/racing", events=["result.final", "race.abandoned"], country="SE")
# keep hook["secret"]: it signs every delivery

hr.webhooks.list()
hr.webhooks.test(hook["id"])         # a real recent result, signed as usual
hr.webhooks.deliveries(hook["id"])   # each delivery, its answer and tries
hr.webhooks.delete(hook["id"])
```

On your side, check every delivery before you trust it (Flask here; FastAPI in [`examples/`](examples)):

```python
from flask import Flask, abort, request
from harness_racing import SignatureVerificationError, webhooks

app = Flask(__name__)

@app.post("/hooks/racing")
def racing():
    try:
        event = webhooks.verify(request.get_data(), request.headers.get("X-Signature", ""), SECRET)
    except SignatureVerificationError:
        abort(400)
    print(event.type, event.data)
    return "", 204
```

`X-Signature` is `t=<unix time>,v1=<HMAC-SHA256 of "<t>.<raw body>" with your secret>`. A delivery older than 5 minutes is refused as a possible replay; change the window with `tolerance=`.

### The live stream

Results, abandoned races and price moves over one open connection (Server-Sent Events). The SDK reconnects by itself from the last event seen:

```python
from harness_racing import Event

def on_event(e: Event):
    print(e.type, e.data)
    # return False to stop

hr.stream.listen(on_event, events=["result", "odds"], country=["SE", "FR"])

# in a cron job instead: up to 50 at a time, carried on from the last cursor
batch = hr.stream.poll(events="result", cursor=last_cursor)
last_cursor = batch.next_cursor
```

On `AsyncClient`, `await hr.stream.listen(...)` takes a coroutine function too.

## Every endpoint

All 83 endpoints of API v1. The full reference, with every field and a real example answer for each, is at **[harnessracingapi.com/documentation](https://harnessracingapi.com/documentation)**, and as [OpenAPI](https://harnessracingapi.com/openapi.json).

### Reference

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.reference.countries()` | `GET /v1/countries` | Free | Every country we hold, with the date its results start, how far back it is still being read, and what its results carry. |
| `hr.reference.country("SE")` | `GET /v1/countries/{code}` | Free | One country in full, with its racecourses and how fresh its results are. |
| `hr.reference.racecourses("FR")` | `GET /v1/racecourses` | Free | Every racecourse with results, by country. |
| `hr.reference.racecourse(id)` | `GET /v1/racecourses/{id}` | Free | One racecourse, its circuit and how many races we hold there. |
| `hr.account.usage()` | `GET /v1/usage` | Any | Your plan, calls today, your limits and when they reset. It never counts against your allowance. |
| `hr.reference.status()` | `GET /v1/status` | Free | Whether results are arriving, country by country, and when each last landed. |
| `hr.reference.coverage("NZ")` | `GET /v1/coverage` | Free | What we hold against what was raced, country by country and season by season since 2015: meetings and races expected and held, seasons with nothing held, results without every runner, and starters without a km time. Rebuilt nightly. Worst covered first. |
| `hr.account.faq("how do I get a key")` | `GET /v1/faq` | Free | Answers about keys, plans, limits, errors and the data, found by a question in plain words. It does not count as a call. |

### Meetings and racecards

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.meetings.list("today", "SE")` | `GET /v1/meetings` | Live | Race meetings by day and country, with their race counts and first start. |
| `hr.meetings.get(id)` | `GET /v1/meetings/{id}` | Live | One meeting with every race on its card. |
| `hr.racecards.list("tomorrow", "FR")` | `GET /v1/racecards` | Live | Races coming up with every declared runner, driver, trainer and starting position. |
| `hr.racecards.race(id)` | `GET /v1/races/{id}` | Live | One race, before or after the off, with every runner. |
| `hr.racecards.runners(id)` | `GET /v1/races/{id}/runners` | Live | Just the runners of one race, in saddle cloth order before the off, finishing order after. |
| `hr.days.get("today", "SE")` | `GET /v1/days` | Live | Every meeting on a day with its full card: each race and every runner, with its form line, days since its last start and, before the off, the latest win price. The one call for a day, in place of meetings, racecards, results and horses one by one. |
| `hr.changes.since(t, kind="scratching")` | `GET /v1/changes` | Live | Every race that changed since a time: new cards, scratchings, driver changes, off times, results in and results amended, oldest first. Ask from next_since each time instead of fetching whole days again. |
| `hr.racecards.entries(horse=[a, b])` | `GET /v1/entries` | Live | When the horses, drivers or trainers you follow run next, soonest first. Name at least one of them. `meta.no_entry` lists those on no card yet. |

### Results

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.results.list("2026-12-20", "SE")` | `GET /v1/results` | Live | Every finished race on a day, with every runner, place, km time and odds. |
| `hr.results.yesterday("SE")` | `GET /v1/results/yesterday` | Free | Every race from yesterday, at each racecourse's own day. The free key's home. |
| `hr.results.latest(since)` | `GET /v1/results/latest` | Live | Results that landed since a moment you give, newest first. Made for polling. |
| `hr.results.get(race_id)` | `GET /v1/results/{race}` | Live | One finished race with every runner, its times and prize money. |

### Odds

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.odds.get(race_id)` | `GET /v1/odds/{race}` | Live | The win price of every runner: the latest read before the off, the final price once run, and how far it has moved. |
| `hr.odds.history(race_id)` | `GET /v1/odds/{race}/history` | Live | Every win price we read for a race, runner by runner: every 5 minutes in its last hour, kept when it moves, then the final price. From 10 Nov 2026 for races priced by the Swedish, Nordic and French totes. |
| `hr.odds.movers("SE")` | `GET /v1/odds/movers` | Live | Runners whose win price moved most in the last hour, across the races off in the next 3 hours, biggest first. |

### Pool games

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.games.list(type="V75")` | `GET /v1/games` | Free | The Swedish tote's pool games on a day (V75, V85, V86, V64, V65, GS75, V5, V4, V3): each leg's race and winning numbers, and the payouts for each number of correct legs. Payouts, turnover and winning systems are on the Analyst plan; on other plans they come back null with a note. |
| `hr.games.get(id)` | `GET /v1/games/{id}` | Free | One pool game with its legs, winning numbers and payouts. |
| `hr.games.form(id)` | `GET /v1/games/{id}/form` | Live | Every leg of one pool game with its runners in one call: each horse's form line and days off, its driver's last 30 days and trainer's season, the odds now, and how favourites do at that racecourse. On the Analyst plan also speed figures and each runner's share of the pool. |
| `hr.games.payout_explained(id)` | `GET /v1/games/{id}/payout-explained` | Analyst | Why a finished pool game paid what it did: each leg's winner with its share of the pool, and how rare the full row was. |
| `hr.games.shares(id)` | `GET /v1/games/{id}/shares` | Analyst | Every runner's share of a pool game at up to nine set times before the first leg, and at the end. |

### Archive

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.archive.results("2025-01-01", "2025-01-31")` | `GET /v1/archive/results` | Archive | Every result between two days, by country or racecourse, as far back as we hold, at most 31 days a call. `hr.archive.every_result()` walks a longer span for you. For a backtest over months or years, /v1/archive/days/{date} gives a whole day as one file, one call a day. |
| `hr.archive.download_day("2025-06-01", "csv.gz")` | `GET /v1/archive/days/{date}` | Archive | One day from every country in one download: CSV (a row per runner) or NDJSON (a race a line), each also gzipped. |
| `hr.archive.meetings("2025-01-01", "2025-01-31")` | `GET /v1/archive/meetings` | Archive | Every meeting between two days, with its race count. |
| `hr.archive.search("Pommeau", "horse")` | `GET /v1/search` | Archive | Find horses, drivers, trainers and racecourses by name. |
| `hr.archive.changes(updated_since=t)` | `GET /v1/archive/changes` | Archive | Races of any year that were added, filled in, corrected or removed since a time, oldest first. For keeping a copy of your own up to date. |
| `hr.archive.big_races(race="elitloppet")` | `GET /v1/big-races` | Archive | Who won the Elitloppet and four more of Sweden's biggest trotting races, year by year since 1927. |

### Horses

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.horses.list("SE", born=2021)` | `GET /v1/horses` | Archive | Horses by country, sex or year of birth. |
| `hr.horses.get(id)` | `GET /v1/horses/{id}` | Archive | A horse's profile with its record and best km time. |
| `hr.horses.starts(id)` | `GET /v1/horses/{id}/starts` | Archive | Every start of a horse's career, newest first, with its place, driver and km time. |
| `hr.horses.earnings(id)` | `GET /v1/horses/{id}/earnings` | Archive | Prize money year by year, with starts and wins. |
| `hr.horses.offspring_starts(id, age=2)` | `GET /v1/horses/{id}/offspring/starts` | Archive | Every start of a stallion's or a mare's offspring, newest first, with each horse's age, place, km time and prize money. |

### Drivers and trainers

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.drivers.list("NO")` | `GET /v1/drivers` | Archive | Drivers by country, with their starts and wins. |
| `hr.drivers.get(id)` | `GET /v1/drivers/{id}` | Archive | A driver's profile and record. |
| `hr.drivers.starts(id, "2026-01-01", "2026-06-30")` | `GET /v1/drivers/{id}/starts` | Archive | Every runner a driver drove, newest first. |
| `hr.trainers.list("FI")` | `GET /v1/trainers` | Archive | Trainers by country, with their runners and wins. |
| `hr.trainers.get(id)` | `GET /v1/trainers/{id}` | Archive | A trainer's profile and record. |
| `hr.trainers.starts(id, from_, to)` | `GET /v1/trainers/{id}/starts` | Archive | Every runner a trainer sent out, newest first. |

### Webhooks

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.webhooks.list()` | `GET /v1/hooks` | Live | Your webhooks and their state. |
| `hr.webhooks.create(url, ["result.final"])` | `POST /v1/hooks` | Live | Send results to your https address, for every country or the ones you choose. Up to 10. Each delivery is signed: X-Signature: t=<unix time>,v1=<HMAC-SHA256 of "t.body" with the secret>. |
| `hr.webhooks.delete(id)` | `DELETE /v1/hooks/{id}` | Live | Stop sending to an address. |
| `hr.webhooks.test(id)` | `POST /v1/hooks/{id}/test` | Live | Send a real recent result to your address now, signed as usual. |
| `hr.stream.listen(fn) / poll()` | `GET /v1/stream` | Live | Results, abandoned races and price moves as they land: pushed over one open connection (Server-Sent Events, with Accept: text/event-stream), or up to 50 at a time as plain JSON. |
| `hr.webhooks.deliveries(id)` | `GET /v1/hooks/{id}/deliveries` | Live | Each delivery to an address, with its answer and tries. |

### Statistics: horses

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.stats.horse_form(id)` | `GET /v1/stats/horses/{id}/form` | Analyst | The form line, a rolling km time and a consistency score over the last starts. |
| `hr.stats.horse_km_curve(id)` | `GET /v1/stats/horses/{id}/km-curve` | Analyst | Km time start by start over the career, with the fitted trend. |
| `hr.stats.horse_distances(id)` | `GET /v1/stats/horses/{id}/distances` | Analyst | Win and place rate and km time by distance band. |
| `hr.stats.horse_racecourses(id)` | `GET /v1/stats/horses/{id}/racecourses` | Analyst | The same profile, racecourse by racecourse. |
| `hr.stats.horse_rest(id)` | `GET /v1/stats/horses/{id}/rest` | Analyst | How the horse runs by the days since its last start. |
| `hr.ratings.horses("SE")` | `GET /v1/ratings/horses` | Analyst | One comparable rating for every horse still racing, built each night from its speed figures: the average of its best 3 of its last 6 in the last year. Highest first, by country, or for one horse. |

### Statistics: people

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.stats.driver(id, season=2026)` | `GET /v1/stats/drivers/{id}` | Analyst | Strike rate, place rate and profit at final odds, for the season and the last 14 and 30 days. |
| `hr.stats.driver_racecourses(id)` | `GET /v1/stats/drivers/{id}/racecourses` | Analyst | A driver's strike rate at each racecourse. |
| `hr.stats.trainer(id)` | `GET /v1/stats/trainers/{id}` | Analyst | A trainer's strike rate, place rate and profit, for the season and the last 14 and 30 days. |
| `hr.stats.pairs(country="SE")` | `GET /v1/stats/pairs` | Analyst | How a driver does for a trainer, or the best pairs in a country. |
| `hr.stats.head_to_head(a, b)` | `GET /v1/stats/head-to-head` | Analyst | Every race two horses met in, and who finished in front. |
| `hr.stats.driver_distances(id)` | `GET /v1/stats/drivers/{id}/distances` | Analyst | A driver's strike rate, place rate and average km time for each distance band. |
| `hr.stats.driver_same_horse(id)` | `GET /v1/stats/drivers/{id}/same-horse` | Analyst | Whether horses do better with a driver than the same horses do with others, in speed figures, places and breaks. |
| `hr.stats.trainer_racecourses(id)` | `GET /v1/stats/trainers/{id}/racecourses` | Analyst | How a trainer's runners do at each racecourse. |
| `hr.stats.trainer_rest(id)` | `GET /v1/stats/trainers/{id}/rest` | Analyst | How a trainer's horses run after a break, by the days since their last start. |

The rates of `driver_distances()` count only races held with every runner, so the starts beside them can be fewer than a driver's career shows.

### Statistics: racecourses

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.stats.draw_bias(course, 2140, "autostart")` | `GET /v1/stats/draw-bias` | Analyst | Win share by starting position at a racecourse, for a distance and a start method. |
| `hr.stats.start_method(course)` | `GET /v1/stats/start-method` | Analyst | Autostart against standing start: win shares, breaks and km times at a racecourse. |
| `hr.stats.par(course)` | `GET /v1/stats/racecourses/{id}/par` | Analyst | The par winning km time by distance and month at a racecourse. |
| `hr.stats.records(course)` | `GET /v1/stats/racecourses/{id}/records` | Analyst | The fastest winning km time at each distance and start, with the horse that set it. |
| `hr.stats.breaks("driver", country="SE")` | `GET /v1/stats/breaks` | Analyst | How often runners break into a gallop or are disqualified, by horse, driver or racecourse. |

### Statistics: races

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.stats.race_speed(race_id)` | `GET /v1/stats/races/{id}/speed` | Analyst | A speed figure for every runner, set against the median winner at that racecourse, distance and start. |
| `hr.stats.form_guide(race_id)` | `GET /v1/stats/races/{id}/form-guide` | Analyst | Every declared runner with its form line, last figure, driver strike rate and draw share, in one call. |
| `hr.stats.speed("2026-12-01", "2026-12-31")` | `GET /v1/stats/speed` | Analyst | Speed figures of every runner between two days, at most 31, each beside the horse's best and latest figure before that race. |
| `hr.stats.next_starts(race_id)` | `GET /v1/stats/races/{id}/next-starts` | Analyst | What the runners of a race did next: each one's next start within 90 days, and how many won or were placed beside what is normal. |
| `hr.stats.track_speed(meeting_id)` | `GET /v1/stats/meetings/{id}/track-speed` | Analyst | Whether the track ran fast or slow at a meeting, in seconds a kilometre, with a likely range. |

### Statistics: markets and trends

| SDK call | Endpoint | Plan | What it gives |
|---|---|---|---|
| `hr.stats.favourites("FR")` | `GET /v1/stats/favourites` | Analyst | How often the favourite wins and what backing every favourite returned. |
| `hr.stats.odds_bands("SE")` | `GET /v1/stats/odds-bands` | Analyst | Runners grouped by final odds: how often each band wins against what the odds said. |
| `hr.stats.hot_form("driver")` | `GET /v1/stats/hot-form` | Analyst | Drivers, trainers and horses winning most over the last 14 days. |
| `hr.stats.leaders("trainer", by="prize")` | `GET /v1/stats/leaders` | Analyst | Leaders by wins or prize money for a country and season. |
| `hr.stats.age_sex()` | `GET /v1/stats/age-sex` | Analyst | Win rates and km times by age and sex. |
| `hr.stats.trends("km_time", "SE")` | `GET /v1/stats/trends` | Analyst | A measure year by year for a country: winning km time, field size, favourites or breaks. |
| `hr.stats.shoes_sulky("shoes", country="SE")` | `GET /v1/stats/shoes-sulky` | Analyst | Win and break rates by shoes, by a change of shoes, or by sulky, beside the wins the final odds expected. |

Anything else, or a parameter added after this release, is one call away:

```python
hr.get("/v1/races/{id}", {"id": "hr_rc_7kq2wm9fx"})
hr.request("GET", "/v1/results", {"date": "yesterday", "country": "SE"})
```

## Pagination

Lists come a page at a time (at most 50 items; the race-day bundle 10 meetings) with `meta["next_cursor"]`. Let the SDK follow it:

```python
# every item of every page, fetched as you go
for race in hr.archive.results("2025-01-01", "2025-01-31", country="FR").items():
    ...

# stop after 200
for horse in hr.horses.list("SE").items(max=200):
    ...

# page by page
for page in hr.racecards.list(country="SE").pages():
    print(len(page), "races on this page")

# or by hand
page = hr.results.list("yesterday", limit=50)
while page is not None:
    ...
    page = page.next_page()
```

On `AsyncClient`: `async for race in page.items()`, `async for p in page.pages()`, `await page.next_page()`.

## Errors

Every error the API sends becomes its own exception, all under `harness_racing.HarnessRacingError`:

| Exception | When | Useful extras |
|---|---|---|
| `AuthenticationError` | 401: no key, or a key that is not valid | |
| `UpgradeRequiredError` | 403: the endpoint or day is on a bigger plan | `plan_needed` |
| `NotFoundError` | 404: no race, horse or person with that id | |
| `ValidationError` | 400 or 422: a parameter missing, malformed or unknown | `allowed`: the parameters the endpoint takes |
| `RateLimitError` | 429: too many calls this minute (retried first) | `retry_after` |
| `QuotaExceededError` | 429: the day's calls are spent (never retried) | `plan_needed` |
| `NotReadyError` | 503: a nightly figure is not built yet | |
| `ServerError` | 5xx (retried first) | |
| `ConnectionError` | no answer: DNS, TLS, timeout (retried first) | |
| `SignatureVerificationError` | a webhook delivery that does not check out | |

Every `APIError` carries `status`, `code`, `message` (written for people, with the request id), `docs` and `request_id`.

```python
from harness_racing import APIError, NotFoundError, UpgradeRequiredError

try:
    hr.stats.race_speed(race_id)
except UpgradeRequiredError as e:
    print("Opens on the", e.plan_needed, "plan")
except NotFoundError:
    print("No such race")
except APIError as e:
    log.warning("%s: %s", e.code, e)
```

## Retries, timeouts and rate limits

- A **minute's rate limit** (429 `rate_limited`) is retried after the `Retry-After` the API sends.
- **Server errors** and **dropped connections** are retried with exponential backoff and jitter, for calls that are safe to repeat (GET and DELETE). A POST is never sent twice.
- A **day's quota** (429 `quota_exceeded`), a bad request, a missing key or plan: never retried, raised at once.
- Every answer reports your limits: `response.rate_limit` or `hr.last_rate_limit` gives `limit`, `remaining`, `resets_at` and `quota_remaining`. Your usage for the day: `hr.account.usage()`, which never counts against it.

## Configuration

```python
import httpx
from harness_racing import Client

hr = Client(
    "your-key",
    timeout=30.0,            # seconds per call
    max_retries=2,           # after the first try
    retry_base_delay=0.5,    # seconds, doubled each retry
    max_retry_delay=30.0,    # the longest wait, Retry-After included
    user_agent="my-app/2.1", # put in front of the SDK's own
    http_client=httpx.Client(proxy="http://proxy:3128", timeout=30),   # your own httpx client: proxies, TLS, limits
)
```

The key can also come from the environment: `HARNESS_RACING_API_KEY`. It is sent in the `X-API-Key` header, never in the address, so it stays out of logs.

## Django, FastAPI and Jupyter

**Django**: make one client and share it (it keeps the connection alive):

```python
# racing/client.py
from django.conf import settings
from harness_racing import Client

hr = Client(settings.HARNESS_RACING_API_KEY)
```

**FastAPI**: one `AsyncClient` for the app's life:

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from harness_racing import AsyncClient

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.hr = AsyncClient()
    yield
    await app.state.hr.aclose()

app = FastAPI(lifespan=lifespan)

@app.get("/tonight")
async def tonight():
    page = await app.state.hr.days.get("today", country="SE")
    return page.data
```

**Jupyter and pandas**: [`rows()`](#a-table-of-runners-for-pandas-or-csv) turns results into a frame in one line, and `json_normalize` any other list:

```python
import pandas as pd
runners = pd.DataFrame(hr.results.yesterday(country="SE").rows())
courses = pd.json_normalize(hr.reference.racecourses("FR").data)
```

## Testing your own code

Give the client an httpx `MockTransport` and your tests answer from fixtures, with no network:

```python
import httpx
from harness_racing import Client

def handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"data": [{"id": "hr_rc_1", "runners": []}], "meta": {}})

hr = Client("test", http_client=httpx.Client(transport=httpx.MockTransport(handler)))
```

Every endpoint's real example answer is in the [OpenAPI document](https://harnessracingapi.com/openapi.json), ready to save as a fixture. Testing your webhook endpoint? `webhooks.signature_header(body, secret)` makes a valid header.

The SDK's own tests: `pip install -e '.[dev]' && pytest && mypy`.

## AI assistants and MCP

The API is also an **MCP server** at `https://harnessracingapi.com/mcp`: add it to Claude, ChatGPT, Cursor or Claude Code with your key and ask about any race, horse or driver in plain words. The same plans apply. See [MCP tools](https://harnessracingapi.com/documentation/mcp-tools).

For coding assistants, the documentation is also published as [`llms.txt`](https://harnessracingapi.com/llms.txt) and an agent [`skill.md`](https://harnessracingapi.com/skill.md).

## FAQ

**Which countries and how far back?**
Nineteen countries, from Sweden and France to the United States, Australia and New Zealand. How far back depends on the country; `hr.reference.countries()` gives each one's first day, and `hr.reference.coverage()` what is held season by season since 2015, both free.

**How fresh are results?**
Results are read as each country publishes them, and `hr.reference.status()` shows when each country last landed. For the fastest delivery use [webhooks](#webhooks) or the [live stream](#the-live-stream).

**Trotting and pacing?**
Both, and monté too: every race carries its `gait` and its `start` (autostart or standing).

**Are ids stable?**
Yes. A horse, driver, trainer or racecourse keeps one id in every country it appears in, and a race keeps its id from card to result.


**Is there a PHP SDK?**
Yes: [harness-racing/php-sdk](https://github.com/harness-racing/php-sdk), `composer require harness-racing/php-sdk`.

**Where do I get help?**
Use the support page at [harnessracingapi.com/support](https://harnessracingapi.com/support). Quote the request id (`response.request_id` or `e.request_id`) and it is found in seconds.

## Contributing

Issues and pull requests are welcome. Run `pytest` and `mypy` before you send one; the suite needs no network and no key.

## Licence

The SDK is MIT licensed, see [LICENSE](LICENSE).

---

<p align="center">
  <a href="https://harnessracingapi.com"><strong>Harness Racing API</strong></a>: the trotting and pacing data API for 19 countries.
</p>
