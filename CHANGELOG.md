# Changelog

All notable changes to the `harness-racing` package are recorded here. The project follows [Semantic Versioning](https://semver.org).

## 1.3.0

- New: `rows()` on an answer gives one flat row per runner, over every page, with the same columns on every row. `pd.DataFrame(hr.results.yesterday(country="SE").rows())` is a table of yesterday's runners, and `csv.DictWriter` takes the rows as they are. `km_seconds` is the km time as a number.
- New: `runner_rows(races)` does the same for any races, such as those of `archive.every_result()`.
- The quick start of the README now runs from start to finish on the free key.
- New example: how often the favourite won yesterday, country by country.

## 1.2.0

The client now holds every one of the API's 83 endpoints.

- New calls: `archive.changes()`, `archive.big_races()`, `racecards.entries()`, `account.faq()`, `games.payout_explained()`, `games.shares()`, `horses.offspring_starts()`, `stats.driver_distances()`, `stats.driver_same_horse()`, `stats.trainer_racecourses()`, `stats.trainer_rest()`, `stats.speed()`, `stats.next_starts()`, `stats.track_speed()`, `stats.shoes_sulky()`.
- Many calls take new choices, all by name and at the end, so nothing you wrote changes: `horse`, `driver` and `trainer` on results and changes; `from_` and `to` for several days of results and meetings; `near` and `radius_km` on racecourses; `last_starts` on racecards, days and runners; `gait`, `distance_min`, `distance_max`, `start` and `going` on the archive; and more, each in the call's own description.
- `updated_since` takes a time as `since` does, sent in UTC.

## 1.1.1

- The README is brought up to date. The code is the same.

## 1.1.0

- New: `archive.every_result()` walks results between two days however far apart. The API takes at most 31 days a call, so the longer spans the README showed for `archive.results()` were refused.

## 1.0.0 (2026-12-22)

The first release, covering all 68 endpoints of the [Harness Racing API](https://harnessracingapi.com) v1.

- `Client` (blocking) and `AsyncClient` (asyncio), with the same resources and calls: reference, account, meetings, racecards, days, changes, results, odds, pool games, archive, horses, drivers, trainers, ratings, statistics, webhooks and the live stream.
- Responses that behave like their data, with the request id, cache state and rate limits to hand.
- Pagination that follows `next_cursor` for you (`items()`, `pages()`), page by page so memory stays flat; `async for` on the async client.
- Retries with backoff on rate limits, server errors and dropped connections, honouring `Retry-After`; a day's quota is never retried, a POST never sent twice.
- One exception per kind of error, each carrying the API's error code, message, documentation link and request id.
- Webhook signature checks (`X-Signature`, HMAC-SHA256 with a replay window).
- The live stream over Server-Sent Events, reconnecting from the last event seen.
- A poller for `/v1/changes` that asks from `next_since` each time.
- Whole archive days as CSV or NDJSON files, gzipped or not, read race by race.
- Fully typed (`py.typed`, mypy strict). One dependency: httpx. Python 3.9 to 3.13.
