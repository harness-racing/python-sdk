"""Every endpoint, grouped as resources. Each is written once and serves both clients: on :class:`~harness_racing.Client`
a call returns a :class:`~harness_racing.Response`, on :class:`~harness_racing.AsyncClient` an awaitable
:class:`~harness_racing.AsyncResponse`."""

from __future__ import annotations

import asyncio
import gzip
import json
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Awaitable, Callable, Generic, Iterator, Optional, Sequence, TypeVar, Union

import httpx

from ._errors import ConnectionError, error_from_response
from ._response import AsyncResponse, Response
from .webhooks import Event

R = TypeVar("R")

DateLike = Union[str, date, datetime]
"""``YYYY-MM-DD``, ``today``, ``yesterday``, ``tomorrow``, or a date or datetime."""
TimeLike = Union[str, datetime]
"""An ISO 8601 time in UTC (``2026-12-21T18:00:00Z``) or a datetime (naive is read as UTC)."""
Countries = Union[str, Sequence[str], None]
"""A country code (``"SE"``) or several (``["SE", "NO"]``)."""

COUNTRIES = ("FR", "SE", "NO", "FI", "DK", "BE", "NL", "DE", "CH", "AT", "IT", "ES", "HU", "IE", "GB", "US", "CA", "AU", "NZ")


class _Resource(Generic[R]):
    def __init__(self, client: Any) -> None:
        self._c = client

    def _get(self, path: str, **params: Any) -> R:
        return self._c.request("GET", path, params)  # type: ignore[no-any-return]


# ------------------------------------------------------------------------------------------------------------ reference


class Reference(_Resource[R]):
    """Countries, racecourses, coverage and the API's status. Free on every plan."""

    def countries(self) -> R:
        """``GET /v1/countries``: every country held, the date its results start and what they carry."""
        return self._get("/v1/countries")

    def country(self, code: str) -> R:
        """``GET /v1/countries/{code}``: one country in full, with its racecourses and how fresh its results are."""
        return self._get("/v1/countries/{code}", code=code.upper())

    def racecourses(self, country: Countries = None, *, limit: Optional[int] = None, cursor: Optional[str] = None,
                    page: Optional[int] = None) -> R:
        """``GET /v1/racecourses``: every racecourse with results, one id each, whatever name it runs under."""
        return self._get("/v1/racecourses", country=country, limit=limit, cursor=cursor, page=page)

    def racecourse(self, id: str) -> R:  # noqa: A002
        """``GET /v1/racecourses/{id}``: one racecourse, its circuit and how many races are held there."""
        return self._get("/v1/racecourses/{id}", id=id)

    def coverage(self, country: Countries = None) -> R:
        """``GET /v1/coverage``: what is held against what was raced, country by country and season by season since 2015."""
        return self._get("/v1/coverage", country=country)

    def status(self) -> R:
        """``GET /v1/status``: whether results are arriving, country by country, and when each last landed."""
        return self._get("/v1/status")


class Account(_Resource[R]):
    """Your key's own figures."""

    def usage(self) -> R:
        """``GET /v1/usage``: your plan, calls today, your limits and when they reset. Never counts against them."""
        return self._get("/v1/usage")


# ------------------------------------------------------------------------------------------------------------ racecards


class Meetings(_Resource[R]):
    """Race meetings: one racecourse on one local day. Live plan and up."""

    def list(self, date: Optional[DateLike] = None, country: Countries = None, *, limit: Optional[int] = None,
             cursor: Optional[str] = None, page: Optional[int] = None) -> R:
        """``GET /v1/meetings``: the meetings of a day, with their race counts and first start."""
        return self._get("/v1/meetings", date=date, country=country, limit=limit, cursor=cursor, page=page)

    def get(self, id: str) -> R:  # noqa: A002
        """``GET /v1/meetings/{id}``: one meeting with every race on its card."""
        return self._get("/v1/meetings/{id}", id=id)


class Racecards(_Resource[R]):
    """Racecards and races: every declared runner, driver, trainer and starting position. Live plan and up."""

    def list(self, date: Optional[DateLike] = None, country: Countries = None, racecourse: Optional[str] = None, *,
             limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None) -> R:
        """``GET /v1/racecards``: races coming up with every declared runner."""
        return self._get("/v1/racecards", date=date, country=country, racecourse=racecourse, limit=limit, cursor=cursor, page=page)

    def race(self, id: str) -> R:  # noqa: A002
        """``GET /v1/races/{id}``: one race, before or after the off, with every runner."""
        return self._get("/v1/races/{id}", id=id)

    def runners(self, id: str) -> R:  # noqa: A002
        """``GET /v1/races/{id}/runners``: the runners alone, in saddle cloth order before the off, finishing order after."""
        return self._get("/v1/races/{id}/runners", id=id)


class Days(_Resource[R]):
    """The race-day bundle: every meeting of a day with its full card in one call. Live plan and up."""

    def get(self, date: Optional[DateLike] = None, country: Countries = None, racecourse: Optional[str] = None, *,
            limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None) -> R:
        """``GET /v1/days``: each meeting, race and runner, with its form line, days since its last start and, before
        the off, the latest win price. At most 10 meetings a page."""
        return self._get("/v1/days", date=date, country=country, racecourse=racecourse, limit=limit, cursor=cursor, page=page)


class Changes(_Resource[R]):
    """What changed since a time: new cards, scratchings, driver changes, off times, results in and results amended."""

    KINDS = ("card", "result", "scratching", "driver_change", "off_time", "result_amended", "runners")

    def since(self, since: Optional[TimeLike] = None, country: Countries = None, racecourse: Optional[str] = None,
              kind: Optional[str] = None, *, limit: Optional[int] = None, cursor: Optional[str] = None) -> R:
        """``GET /v1/changes``: every race that changed since a time (15 minutes ago by default, at most 24 hours
        back), oldest first. Ask from ``meta["next_since"]`` each time. Live plan and up."""
        return self._get("/v1/changes", since=since, country=country, racecourse=racecourse, kind=kind, limit=limit, cursor=cursor)


class SyncChanges(Changes[Response]):
    def watch(self, on_change: Callable[[dict[str, Any]], Optional[bool]], country: Countries = None, kind: Optional[str] = None,
              every: float = 60.0, duration: Optional[float] = None, since: Optional[TimeLike] = None) -> None:
        """Polls ``/v1/changes`` and calls ``on_change`` with each changed race, asking from ``next_since`` each time
        so nothing is seen twice or missed. Return ``False`` from ``on_change`` to stop."""
        end = None if duration is None else time.monotonic() + duration
        while True:
            page = self.since(since, country, None, kind)
            for change in page.items():
                if on_change(change) is False:
                    return
            since = page.meta.get("next_since") or datetime.now(timezone.utc)
            if end is not None and time.monotonic() + every > end:
                return
            time.sleep(every)


class AsyncChanges(Changes[Awaitable[AsyncResponse]]):
    async def watch(self, on_change: Callable[[dict[str, Any]], Any], country: Countries = None, kind: Optional[str] = None,
                    every: float = 60.0, duration: Optional[float] = None, since: Optional[TimeLike] = None) -> None:
        """As :meth:`SyncChanges.watch`; ``on_change`` may be a coroutine function."""
        end = None if duration is None else time.monotonic() + duration
        while True:
            page: AsyncResponse = await self.since(since, country, None, kind)
            async for change in page.items():
                out = on_change(change)
                if asyncio.iscoroutine(out):
                    out = await out
                if out is False:
                    return
            since = page.meta.get("next_since") or datetime.now(timezone.utc)
            if end is not None and time.monotonic() + every > end:
                return
            await asyncio.sleep(every)


# ------------------------------------------------------------------------------------------------------------ results and odds


class Results(_Resource[R]):
    """Results: every finisher with place, km time, odds and prize, every non-finisher with its reason."""

    def list(self, date: Optional[DateLike] = None, country: Countries = None, racecourse: Optional[str] = None, *,
             limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None) -> R:
        """``GET /v1/results``: every finished race on a day (Live: the last 30 days)."""
        return self._get("/v1/results", date=date, country=country, racecourse=racecourse, limit=limit, cursor=cursor, page=page)

    def yesterday(self, country: Countries = None, *, limit: Optional[int] = None, cursor: Optional[str] = None,
                  page: Optional[int] = None) -> R:
        """``GET /v1/results/yesterday``: every race from yesterday, at each racecourse's own day. Free plan."""
        return self._get("/v1/results/yesterday", country=country, limit=limit, cursor=cursor, page=page)

    def latest(self, since: Optional[TimeLike] = None, country: Countries = None, *, limit: Optional[int] = None) -> R:
        """``GET /v1/results/latest``: results that landed since a moment, newest first. Made for polling."""
        return self._get("/v1/results/latest", since=since, country=country, limit=limit)

    def get(self, race: str) -> R:
        """``GET /v1/results/{race}``: one finished race with every runner, its times and prize money."""
        return self._get("/v1/results/{race}", race=race)


class Odds(_Resource[R]):
    """Win prices, their history before the off, and the biggest movers. Live plan and up."""

    def get(self, race: str) -> R:
        """``GET /v1/odds/{race}``: every runner's win price: the latest before the off, the final once run, the move."""
        return self._get("/v1/odds/{race}", race=race)

    def history(self, race: str) -> R:
        """``GET /v1/odds/{race}/history``: every price read, every 5 minutes in the last hour, then the final."""
        return self._get("/v1/odds/{race}/history", race=race)

    def movers(self, country: Countries = None, *, limit: Optional[int] = None) -> R:
        """``GET /v1/odds/movers``: runners whose price moved most in the last hour, across races off in the next 3 hours."""
        return self._get("/v1/odds/movers", country=country, limit=limit)


class Games(_Resource[R]):
    """The Swedish tote's pool games (V75, V85, V86, V64, V65, GS75, V5, V4, V3)."""

    def list(self, date: Optional[DateLike] = None, type: Union[str, Sequence[str], None] = None,  # noqa: A002
             country: Countries = None, *, limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None) -> R:
        """``GET /v1/games``: the games of a day (yesterday by default) with legs, winning numbers and payouts.
        Free reads yesterday, Live the last 30 days, Archive any day; payouts are on Analyst."""
        return self._get("/v1/games", date=date, type=type, country=country, limit=limit, cursor=cursor, page=page)

    def get(self, id: str) -> R:  # noqa: A002
        """``GET /v1/games/{id}``: one game with its legs, winning numbers and payouts."""
        return self._get("/v1/games/{id}", id=id)

    def form(self, id: str) -> R:  # noqa: A002
        """``GET /v1/games/{id}/form``: every leg's runners with form, days off, driver and trainer form and the odds
        now; on Analyst also speed figures and pool shares. Live plan and up."""
        return self._get("/v1/games/{id}/form", id=id)


# ------------------------------------------------------------------------------------------------------------ archive


class Archive(_Resource[R]):
    """The archive: results and meetings as far back as held, whole days as files, and search. Archive plan and up."""

    FORMATS = ("json", "csv", "ndjson", "csv.gz", "ndjson.gz")

    def results(self, from_: DateLike, to: DateLike, country: Countries = None, racecourse: Optional[str] = None, *,
                limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None) -> R:
        """``GET /v1/archive/results``: every result between two days, at most 31 days a call.
        For longer, use :meth:`every_result`."""
        return self._get("/v1/archive/results", **{"from": from_}, to=to, country=country, racecourse=racecourse,
                         limit=limit, cursor=cursor, page=page)

    def meetings(self, from_: DateLike, to: DateLike, country: Countries = None, racecourse: Optional[str] = None, *,
                 limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None) -> R:
        """``GET /v1/archive/meetings``: every meeting between two days, with its race count."""
        return self._get("/v1/archive/meetings", **{"from": from_}, to=to, country=country, racecourse=racecourse,
                         limit=limit, cursor=cursor, page=page)

    def day(self, date: DateLike, country: Countries = None) -> R:
        """``GET /v1/archive/days/{date}?format=json``: a day's counts and the addresses of its files."""
        return self._get("/v1/archive/days/{date}", date=date, format="json", country=country)

    def search(self, q: str, type: Optional[str] = None, country: Countries = None, *,  # noqa: A002
               limit: Optional[int] = None) -> R:
        """``GET /v1/search``: horses, drivers, trainers and racecourses by name (at least 3 letters)."""
        return self._get("/v1/search", q=q, type=type, country=country, limit=limit)

    @staticmethod
    def _spans(from_: DateLike, to: DateLike) -> Iterator[tuple[str, str]]:
        """The days between two dates, in the pieces of 31 the API takes."""
        at, last = (d.date() if isinstance(d, datetime) else d if isinstance(d, date) else date.fromisoformat(d) for d in (from_, to))
        while at <= last:
            end = min(last, at + timedelta(days=30))
            yield at.isoformat(), end.isoformat()
            at = end + timedelta(days=1)

    def _file_params(self, date: DateLike, format: str, country: Countries) -> dict[str, Any]:  # noqa: A002
        if format not in self.FORMATS or format == "json":
            raise ValueError("format is csv, ndjson, csv.gz or ndjson.gz; for the counts use day().")
        return {"date": date, "format": format, "country": country}

    @staticmethod
    def _races(body: bytes) -> Iterator[dict[str, Any]]:
        text = gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body
        for line in text.decode("utf-8").splitlines():
            if line.strip():
                race = json.loads(line)
                if isinstance(race, dict):
                    yield race


def _file(r: httpx.Response, save_to: Union[str, Path, None]) -> Union[bytes, Path]:
    if r.status_code >= 400:
        raise error_from_response(r)
    if save_to is None:
        return r.content
    p = Path(save_to)
    p.write_bytes(r.content)
    return p


class SyncArchive(Archive[Response]):
    def download_day(self, date: DateLike, format: str = "csv", country: Countries = None,  # noqa: A002
                     save_to: Union[str, Path, None] = None) -> Union[bytes, Path]:
        """``GET /v1/archive/days/{date}``: a whole day, every country, as one file. CSV is a row per runner, NDJSON a
        race a line as ``/v1/results`` gives it; add ``.gz`` for it gzipped. Returns the bytes, or the path saved to."""
        return _file(self._c.download("/v1/archive/days/{date}", self._file_params(date, format, country)), save_to)

    def every_result(self, from_: DateLike, to: DateLike, country: Countries = None, racecourse: Optional[str] = None) -> Iterator[Any]:
        """Every result between two days, however far apart: ``results`` 31 days at a time, fetched as you go."""
        for start, end in self._spans(from_, to):
            yield from self.results(start, end, country, racecourse).items()

    def day_races(self, date: DateLike, country: Countries = None) -> Iterator[dict[str, Any]]:
        """Every race of a day from its gzipped NDJSON file, one at a time: a whole day in one call."""
        body = self.download_day(date, "ndjson.gz", country)
        assert isinstance(body, bytes)
        yield from self._races(body)


class AsyncArchive(Archive[Awaitable[AsyncResponse]]):
    async def download_day(self, date: DateLike, format: str = "csv", country: Countries = None,  # noqa: A002
                           save_to: Union[str, Path, None] = None) -> Union[bytes, Path]:
        return _file(await self._c.download("/v1/archive/days/{date}", self._file_params(date, format, country)), save_to)

    async def every_result(self, from_: DateLike, to: DateLike, country: Countries = None, racecourse: Optional[str] = None) -> AsyncIterator[Any]:
        """As :meth:`SyncArchive.every_result`, with ``async for``."""
        for start, end in self._spans(from_, to):
            page = await self.results(start, end, country, racecourse)
            async for race in page.items():
                yield race

    async def day_races(self, date: DateLike, country: Countries = None) -> AsyncIterator[dict[str, Any]]:
        body = await self.download_day(date, "ndjson.gz", country)
        assert isinstance(body, bytes)
        for race in self._races(body):
            yield race


# ------------------------------------------------------------------------------------------------------------ horses and people


class Horses(_Resource[R]):
    """Horses: one id each across every country they race in. Archive plan and up."""

    def list(self, country: Countries = None, born: Optional[int] = None, sex: Optional[str] = None, *,
             limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None) -> R:
        """``GET /v1/horses``: horses by country, sex (mare, gelding, stallion) or year of birth."""
        return self._get("/v1/horses", country=country, born=born, sex=sex, limit=limit, cursor=cursor, page=page)

    def get(self, id: str) -> R:  # noqa: A002
        """``GET /v1/horses/{id}``: a horse's profile with its record and best km time."""
        return self._get("/v1/horses/{id}", id=id)

    def starts(self, id: str, *, limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None) -> R:  # noqa: A002
        """``GET /v1/horses/{id}/starts``: every start of its career, newest first."""
        return self._get("/v1/horses/{id}/starts", id=id, limit=limit, cursor=cursor, page=page)

    def earnings(self, id: str) -> R:  # noqa: A002
        """``GET /v1/horses/{id}/earnings``: prize money year by year, with starts and wins."""
        return self._get("/v1/horses/{id}/earnings", id=id)


class People(_Resource[R]):
    """Drivers (``client.drivers``) and trainers (``client.trainers``): the same calls for both. Archive plan and up."""

    def __init__(self, client: Any, kind: str) -> None:
        super().__init__(client)
        self._kind = kind

    def list(self, country: Countries = None, *, limit: Optional[int] = None, cursor: Optional[str] = None,
             page: Optional[int] = None) -> R:
        """``GET /v1/drivers`` or ``/v1/trainers``: by country, with their starts and wins."""
        return self._get(f"/v1/{self._kind}", country=country, limit=limit, cursor=cursor, page=page)

    def get(self, id: str) -> R:  # noqa: A002
        """``GET /v1/drivers/{id}`` or ``/v1/trainers/{id}``: a profile and record."""
        return self._get(f"/v1/{self._kind}/{{id}}", id=id)

    def starts(self, id: str, from_: DateLike, to: DateLike, *, limit: Optional[int] = None,  # noqa: A002
               cursor: Optional[str] = None, page: Optional[int] = None) -> R:
        """``GET /v1/drivers/{id}/starts`` or ``/v1/trainers/{id}/starts``: every runner between two days, newest first."""
        return self._get(f"/v1/{self._kind}/{{id}}/starts", id=id, **{"from": from_}, to=to, limit=limit, cursor=cursor, page=page)


# ------------------------------------------------------------------------------------------------------------ ratings and statistics


class Ratings(_Resource[R]):
    """Horse ratings, built each night from speed figures. Analyst plan."""

    def horses(self, country: Countries = None, horse: Optional[str] = None, active: Optional[int] = None,
               min_figures: Optional[int] = None, *, limit: Optional[int] = None, cursor: Optional[str] = None,
               page: Optional[int] = None) -> R:
        """``GET /v1/ratings/horses``: one comparable rating for every horse still racing (the average of its best 3 of
        its last 6 figures in a year), highest first; by country, or one horse alone."""
        return self._get("/v1/ratings/horses", country=country, horse=horse, active=active, min_figures=min_figures,
                         limit=limit, cursor=cursor, page=page)


class Stats(_Resource[R]):
    """Statistics built nightly from the whole archive. Analyst plan."""

    # horses
    def horse_form(self, id: str, starts: Optional[int] = None) -> R:  # noqa: A002
        """``GET /v1/stats/horses/{id}/form``: the form line, a rolling km time and a consistency score (at most 20 starts)."""
        return self._get("/v1/stats/horses/{id}/form", id=id, starts=starts)

    def horse_km_curve(self, id: str) -> R:  # noqa: A002
        """``GET /v1/stats/horses/{id}/km-curve``: km time start by start over the career, with the fitted trend."""
        return self._get("/v1/stats/horses/{id}/km-curve", id=id)

    def horse_distances(self, id: str) -> R:  # noqa: A002
        """``GET /v1/stats/horses/{id}/distances``: win and place rate and km time by distance band."""
        return self._get("/v1/stats/horses/{id}/distances", id=id)

    def horse_racecourses(self, id: str) -> R:  # noqa: A002
        """``GET /v1/stats/horses/{id}/racecourses``: the same profile, racecourse by racecourse."""
        return self._get("/v1/stats/horses/{id}/racecourses", id=id)

    def horse_rest(self, id: str) -> R:  # noqa: A002
        """``GET /v1/stats/horses/{id}/rest``: how the horse runs by the days since its last start."""
        return self._get("/v1/stats/horses/{id}/rest", id=id)

    def head_to_head(self, a: str, b: str) -> R:
        """``GET /v1/stats/head-to-head``: every race two horses met in, and who finished in front."""
        return self._get("/v1/stats/head-to-head", a=a, b=b)

    # people
    def driver(self, id: str, season: Optional[int] = None) -> R:  # noqa: A002
        """``GET /v1/stats/drivers/{id}``: strike rate, place rate and profit at final odds, season and last 14 and 30 days."""
        return self._get("/v1/stats/drivers/{id}", id=id, season=season)

    def driver_racecourses(self, id: str, season: Optional[int] = None) -> R:  # noqa: A002
        """``GET /v1/stats/drivers/{id}/racecourses``: a driver's strike rate at each racecourse."""
        return self._get("/v1/stats/drivers/{id}/racecourses", id=id, season=season)

    def trainer(self, id: str, season: Optional[int] = None) -> R:  # noqa: A002
        """``GET /v1/stats/trainers/{id}``: a trainer's strike rate, place rate and profit."""
        return self._get("/v1/stats/trainers/{id}", id=id, season=season)

    def pairs(self, driver: Optional[str] = None, trainer: Optional[str] = None, country: Countries = None, *,
              limit: Optional[int] = None) -> R:
        """``GET /v1/stats/pairs``: how a driver does for a trainer, or the best pairs in a country."""
        return self._get("/v1/stats/pairs", driver=driver, trainer=trainer, country=country, limit=limit)

    # racecourses
    def draw_bias(self, racecourse: str, distance: Optional[int] = None, start: Optional[str] = None,
                  years: Optional[int] = None) -> R:
        """``GET /v1/stats/draw-bias``: win share by starting position for a distance (within 50 m) and a start
        (autostart or standing), up to 10 seasons back."""
        return self._get("/v1/stats/draw-bias", racecourse=racecourse, distance=distance, start=start, years=years)

    def start_method(self, racecourse: str, distance: Optional[int] = None) -> R:
        """``GET /v1/stats/start-method``: autostart against standing start: win shares, breaks and km times."""
        return self._get("/v1/stats/start-method", racecourse=racecourse, distance=distance)

    def par(self, racecourse: str) -> R:
        """``GET /v1/stats/racecourses/{id}/par``: the par winning km time by distance and month."""
        return self._get("/v1/stats/racecourses/{id}/par", id=racecourse)

    def records(self, racecourse: str) -> R:
        """``GET /v1/stats/racecourses/{id}/records``: the fastest winning km time at each distance and start."""
        return self._get("/v1/stats/racecourses/{id}/records", id=racecourse)

    def breaks(self, by: str, id: Optional[str] = None, country: Countries = None, *, limit: Optional[int] = None) -> R:  # noqa: A002
        """``GET /v1/stats/breaks``: how often runners break or are disqualified, by horse, driver or racecourse."""
        return self._get("/v1/stats/breaks", by=by, id=id, country=country, limit=limit)

    # races
    def race_speed(self, race: str) -> R:
        """``GET /v1/stats/races/{id}/speed``: a speed figure for every runner, against the median winner there."""
        return self._get("/v1/stats/races/{id}/speed", id=race)

    def form_guide(self, race: str) -> R:
        """``GET /v1/stats/races/{id}/form-guide``: every runner's form line, last figure, driver strike rate and draw share."""
        return self._get("/v1/stats/races/{id}/form-guide", id=race)

    # markets and trends
    def favourites(self, country: Countries = None, racecourse: Optional[str] = None, season: Optional[int] = None) -> R:
        """``GET /v1/stats/favourites``: how often the favourite wins and what backing every favourite returned."""
        return self._get("/v1/stats/favourites", country=country, racecourse=racecourse, season=season)

    def odds_bands(self, country: Countries = None, season: Optional[int] = None) -> R:
        """``GET /v1/stats/odds-bands``: runners grouped by final odds: how often each band wins against the odds."""
        return self._get("/v1/stats/odds-bands", country=country, season=season)

    def hot_form(self, type: Optional[str] = None, country: Countries = None, *, limit: Optional[int] = None) -> R:  # noqa: A002
        """``GET /v1/stats/hot-form``: drivers, trainers or horses winning most over the last 14 days."""
        return self._get("/v1/stats/hot-form", type=type, country=country, limit=limit)

    def leaders(self, type: str, by: Optional[str] = None, country: Countries = None, season: Optional[int] = None, *,  # noqa: A002
                limit: Optional[int] = None) -> R:
        """``GET /v1/stats/leaders``: leaders by wins or prize money for a country and season."""
        return self._get("/v1/stats/leaders", type=type, by=by, country=country, season=season, limit=limit)

    def age_sex(self, country: Countries = None, season: Optional[int] = None) -> R:
        """``GET /v1/stats/age-sex``: win rates and km times by age and sex."""
        return self._get("/v1/stats/age-sex", country=country, season=season)

    def trends(self, measure: str, country: Countries = None, from_: Optional[int] = None) -> R:
        """``GET /v1/stats/trends``: km_time, field_size, favourites or breaks, year by year."""
        return self._get("/v1/stats/trends", measure=measure, country=country, **{"from": from_})


# ------------------------------------------------------------------------------------------------------------ webhooks and stream


class Webhooks(_Resource[R]):
    """Results pushed to your https address the moment they are final, signed. Live plan and up; up to 10.
    Check each delivery with :func:`harness_racing.webhooks.verify`."""

    EVENTS = ("result.final", "race.abandoned", "odds.final")

    def list(self) -> R:
        """``GET /v1/hooks``: your webhooks and their state."""
        return self._get("/v1/hooks")

    def create(self, url: str, events: Union[str, Sequence[str], None] = None, country: Countries = None) -> R:
        """``POST /v1/hooks``: start sending to an address. The answer carries the secret that signs every delivery."""
        body = {"url": url, "events": list(events) if isinstance(events, (list, tuple)) else events,
                "country": list(country) if isinstance(country, (list, tuple)) else country}
        return self._c.request("POST", "/v1/hooks", None, body)  # type: ignore[no-any-return]

    def delete(self, id: str) -> R:  # noqa: A002
        """``DELETE /v1/hooks/{id}``: stop sending to an address."""
        return self._c.request("DELETE", "/v1/hooks/{id}", {"id": id})  # type: ignore[no-any-return]

    def test(self, id: str) -> R:  # noqa: A002
        """``POST /v1/hooks/{id}/test``: send a real recent result to the address now, signed as usual."""
        return self._c.request("POST", "/v1/hooks/{id}/test", {"id": id}, {})  # type: ignore[no-any-return]

    def deliveries(self, id: str, *, limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None) -> R:  # noqa: A002
        """``GET /v1/hooks/{id}/deliveries``: each delivery to an address, with its answer and tries."""
        return self._get("/v1/hooks/{id}/deliveries", id=id, limit=limit, cursor=cursor, page=page)


class Stream(_Resource[R]):
    """``GET /v1/stream``: results, abandoned races and price moves as they land. Live plan and up."""

    EVENTS = ("result", "odds", "abandoned")

    def poll(self, events: Union[str, Sequence[str], None] = None, country: Countries = None,
             cursor: Optional[str] = None) -> R:
        """Up to 50 events as plain JSON. Pass the last answer's ``next_cursor`` to carry on; without it, the last 15 minutes."""
        return self._get("/v1/stream", events=events, country=country, cursor=cursor)


class _Sse:
    """Reads an event stream line by line and keeps the position for a reconnect."""

    def __init__(self) -> None:
        self.last_id: Optional[str] = None
        self._lines: list[str] = []

    def feed(self, line: str) -> Optional[Event]:
        if line != "":
            self._lines.append(line)
            return None
        block, self._lines = "\n".join(self._lines), []
        ev = Event.from_sse(block)
        if ev is not None and ev.id is not None:
            self.last_id = ev.id
        return ev


_SSE_TIMEOUT = httpx.Timeout(connect=10.0, read=120.0, write=10.0, pool=10.0)


class SyncStream(Stream[Response]):
    def listen(self, on_event: Callable[[Event], Optional[bool]], events: Union[str, Sequence[str], None] = None,
               country: Countries = None, since: Optional[TimeLike] = None, duration: Optional[float] = None,
               max_reconnects: int = 10) -> None:
        """Holds one connection open (Server-Sent Events) and calls ``on_event`` with each :class:`Event`, reconnecting
        by itself from the last event seen. Return ``False`` from ``on_event`` to stop."""
        end = None if duration is None else time.monotonic() + duration
        sse = _Sse()
        failures = 0
        while True:
            got = False
            params = {"events": events, "country": country, "since": since if sse.last_id is None else None}
            url, query = self._c.build_url("/v1/stream", params)
            headers = self._c._headers("text/event-stream")
            if sse.last_id is not None:
                headers["Last-Event-ID"] = sse.last_id
            try:
                with self._c._http.stream("GET", url, params=query, headers=headers, timeout=_SSE_TIMEOUT) as r:
                    if r.status_code >= 400:
                        r.read()
                        raise error_from_response(r)
                    for line in r.iter_lines():
                        ev = sse.feed(line)
                        if ev is not None:
                            got = True
                            if ev.type == "reconnect":
                                break
                            if not ev.is_heartbeat and on_event(ev) is False:
                                return
                        if end is not None and time.monotonic() >= end:
                            return
            except httpx.TransportError:
                pass
            if end is not None and time.monotonic() >= end:
                return
            failures = 0 if got else failures + 1
            if failures > max_reconnects:
                raise ConnectionError(f"The stream closed {failures} times in a row without an event.")
            time.sleep(min(3.0, 0.1 * 2 ** min(failures, 5)))


class AsyncStream(Stream[Awaitable[AsyncResponse]]):
    async def listen(self, on_event: Callable[[Event], Any], events: Union[str, Sequence[str], None] = None,
                     country: Countries = None, since: Optional[TimeLike] = None, duration: Optional[float] = None,
                     max_reconnects: int = 10) -> None:
        """As :meth:`SyncStream.listen`; ``on_event`` may be a coroutine function."""
        end = None if duration is None else time.monotonic() + duration
        sse = _Sse()
        failures = 0
        while True:
            got = False
            params = {"events": events, "country": country, "since": since if sse.last_id is None else None}
            url, query = self._c.build_url("/v1/stream", params)
            headers = self._c._headers("text/event-stream")
            if sse.last_id is not None:
                headers["Last-Event-ID"] = sse.last_id
            try:
                async with self._c._http.stream("GET", url, params=query, headers=headers, timeout=_SSE_TIMEOUT) as r:
                    if r.status_code >= 400:
                        await r.aread()
                        raise error_from_response(r)
                    async for line in r.aiter_lines():
                        ev = sse.feed(line)
                        if ev is not None:
                            got = True
                            if ev.type == "reconnect":
                                break
                            if not ev.is_heartbeat:
                                out = on_event(ev)
                                if asyncio.iscoroutine(out):
                                    out = await out
                                if out is False:
                                    return
                        if end is not None and time.monotonic() >= end:
                            return
            except httpx.TransportError:
                pass
            if end is not None and time.monotonic() >= end:
                return
            failures = 0 if got else failures + 1
            if failures > max_reconnects:
                raise ConnectionError(f"The stream closed {failures} times in a row without an event.")
            await asyncio.sleep(min(3.0, 0.1 * 2 ** min(failures, 5)))
