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
                    page: Optional[int] = None, near: Optional[str] = None, radius_km: Optional[float] = None) -> R:
        """``GET /v1/racecourses``: every racecourse with results, one id each, whatever name it runs under. ``near``:
        a position as latitude and longitude, such as ``59.37,18.00``. The nearest racecourse comes first.
        ``radius_km``: with ``near``: only racecourses within this many kilometres."""
        return self._get("/v1/racecourses", country=country, limit=limit, cursor=cursor, page=page, near=near,
                         radius_km=radius_km)

    def racecourse(self, id: str) -> R:  # noqa: A002
        """``GET /v1/racecourses/{id}``: one racecourse, its circuit and how many races are held there."""
        return self._get("/v1/racecourses/{id}", id=id)

    def coverage(self, country: Countries = None) -> R:
        """``GET /v1/coverage``: what is held against what was raced, country by country and season by season since 2015."""
        return self._get("/v1/coverage", country=country)

    def status(self, *, country: Countries = None, days: Optional[int] = None) -> R:
        """``GET /v1/status``: whether results are arriving, country by country, and when each last landed.
        ``country``: one or more two-letter country codes. ``days``: how many days back the delay of results is
        measured over, 1 to 30. 14 when left out."""
        return self._get("/v1/status", country=country, days=days)


class Account(_Resource[R]):
    """Your key's own figures."""

    def usage(self) -> R:
        """``GET /v1/usage``: your plan, calls today, your limits and when they reset. Never counts against them."""
        return self._get("/v1/usage")

    def faq(self, q: Optional[str] = None, *, group: Optional[str] = None, page: Optional[int] = None,
            per_page: Optional[int] = None) -> R:
        """``GET /v1/faq``: answers about keys, plans, limits, errors and the data, found by a question in plain
        words. It does not count as a call. ``q``: a question, or a few words. ``group``: one group of answers.
        ``per_page``: answers a page, up to 50. No plan needed."""
        return self._get("/v1/faq", q=q, group=group, page=page, per_page=per_page)


# ------------------------------------------------------------------------------------------------------------ racecards


class Meetings(_Resource[R]):
    """Race meetings: one racecourse on one local day. Live plan and up."""

    def list(self, date: Optional[DateLike] = None, country: Countries = None, *, limit: Optional[int] = None,
             cursor: Optional[str] = None, page: Optional[int] = None, from_: Optional[DateLike] = None,
             to: Optional[DateLike] = None, status: Union[str, Sequence[str], None] = None,
             racecourse: Optional[str] = None) -> R:
        """``GET /v1/meetings``: the meetings of a day, with their race counts and first start. ``from_``: the first
        of several days, in place of ``date``. ``to``: the last of several days. ``status``: one or more of
        ``declared``, ``racing`` and ``finished``. ``racecourse``: a racecourse id, such as ``hr_tk_rgvaf8vv``."""
        return self._get("/v1/meetings", date=date, country=country, limit=limit, cursor=cursor, page=page,
                         **{"from": from_}, to=to, status=status, racecourse=racecourse)

    def get(self, id: str) -> R:  # noqa: A002
        """``GET /v1/meetings/{id}``: one meeting with every race on its card."""
        return self._get("/v1/meetings/{id}", id=id)


class Racecards(_Resource[R]):
    """Racecards and races: every declared runner, driver, trainer and starting position. Live plan and up."""

    def list(self, date: Optional[DateLike] = None, country: Countries = None, racecourse: Optional[str] = None, *,
             limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None,
             last_starts: Optional[int] = None) -> R:
        """``GET /v1/racecards``: races coming up with every declared runner. ``last_starts``: how many of its last
        starts to add to every runner, 0 to 10. None when left out."""
        return self._get("/v1/racecards", date=date, country=country, racecourse=racecourse, limit=limit, cursor=cursor,
                         page=page, last_starts=last_starts)

    def race(self, id: str) -> R:  # noqa: A002
        """``GET /v1/races/{id}``: one race, before or after the off, with every runner."""
        return self._get("/v1/races/{id}", id=id)

    def runners(self, id: str, *, last_starts: Optional[int] = None) -> R:  # noqa: A002
        """``GET /v1/races/{id}/runners``: the runners alone, in saddle cloth order before the off, finishing order
        after. ``last_starts``: how many of its last starts to add to every runner, 0 to 10. None when left out."""
        return self._get("/v1/races/{id}/runners", id=id, last_starts=last_starts)

    def entries(self, *, horse: Union[str, Sequence[str], None] = None, driver: Union[str, Sequence[str], None] = None,
                trainer: Union[str, Sequence[str], None] = None, from_: Optional[DateLike] = None,
                to: Optional[DateLike] = None, country: Countries = None, page: Optional[int] = None,
                cursor: Optional[str] = None, limit: Optional[int] = None) -> R:
        """``GET /v1/entries``: when the horses, drivers or trainers you follow run next, soonest first. Name at
        least one of them. ``meta["no_entry"]`` lists those on no card yet. ``horse``: one or more horse ids, up to
        50. ``driver``: one or more driver ids, up to 50. ``trainer``: one or more trainer ids, up to 50. ``from_``:
        the first day. From now on when left out. ``to``: the last day. Every card held when left out. Live plan."""
        return self._get("/v1/entries", horse=horse, driver=driver, trainer=trainer, **{"from": from_}, to=to,
                         country=country, page=page, cursor=cursor, limit=limit)


class Days(_Resource[R]):
    """The race-day bundle: every meeting of a day with its full card in one call. Live plan and up."""

    def get(self, date: Optional[DateLike] = None, country: Countries = None, racecourse: Optional[str] = None, *,
            limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None,
            last_starts: Optional[int] = None) -> R:
        """``GET /v1/days``: each meeting, race and runner, with its form line, days since its last start and, before
        the off, the latest win price. At most 10 meetings a page. ``last_starts``: how many of its last starts to add
        to every runner, 0 to 10. With it a page holds at most 5 meetings."""
        return self._get("/v1/days", date=date, country=country, racecourse=racecourse, limit=limit, cursor=cursor,
                         page=page, last_starts=last_starts)


class Changes(_Resource[R]):
    """What changed since a time: new cards, scratchings, driver changes, off times, results in and results amended."""

    KINDS = ("card", "result", "scratching", "driver_change", "off_time", "result_amended", "runners")

    def since(self, since: Optional[TimeLike] = None, country: Countries = None, racecourse: Optional[str] = None,
              kind: Optional[str] = None, *, limit: Optional[int] = None, cursor: Optional[str] = None,
              race: Optional[str] = None, page: Optional[int] = None, horse: Union[str, Sequence[str], None] = None,
              driver: Union[str, Sequence[str], None] = None, trainer: Union[str, Sequence[str], None] = None) -> R:
        """``GET /v1/changes``: every race that changed since a time (15 minutes ago by default, at most 24 hours
        back), oldest first. Ask from ``meta["next_since"]`` each time. Live plan and up. ``race``: one race id, for
        every change to it, however long ago. ``horse``: one or more horse ids, up to 50. ``driver``: one or more
        driver ids, up to 50. ``trainer``: one or more trainer ids, up to 50."""
        return self._get("/v1/changes", since=since, country=country, racecourse=racecourse, kind=kind, limit=limit,
                         cursor=cursor, race=race, page=page, horse=horse, driver=driver, trainer=trainer)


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
             limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None,
             from_: Optional[DateLike] = None, to: Optional[DateLike] = None,
             horse: Union[str, Sequence[str], None] = None, driver: Union[str, Sequence[str], None] = None,
             trainer: Union[str, Sequence[str], None] = None) -> R:
        """``GET /v1/results``: every finished race on a day (Live: the last 30 days). ``from_``: the first of several
        days, in place of ``date``. ``to``: the last of several days. ``horse``: one or more horse ids, up to 50.
        ``driver``: one or more driver ids, up to 50. ``trainer``: one or more trainer ids, up to 50."""
        return self._get("/v1/results", date=date, country=country, racecourse=racecourse, limit=limit, cursor=cursor,
                         page=page, **{"from": from_}, to=to, horse=horse, driver=driver, trainer=trainer)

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

    def movers(self, country: Countries = None, *, limit: Optional[int] = None, race: Optional[str] = None,
               window_minutes: Optional[int] = None, off_within_minutes: Optional[int] = None,
               direction: Optional[str] = None, min_move_pct: Optional[float] = None) -> R:
        """``GET /v1/odds/movers``: runners whose price moved most in the last hour, across races off in the next 3
        hours. ``race``: a race id, such as ``hr_rc_3v98srd8``. ``window_minutes``: how many minutes back to compare
        with, 10 to 60. ``off_within_minutes``: only races off within this many minutes, up to 180. ``direction``:
        ``in`` for prices that shortened, ``out`` for those that drifted. ``min_move_pct``: only moves of at least
        this many percent."""
        return self._get("/v1/odds/movers", country=country, limit=limit, race=race, window_minutes=window_minutes,
                         off_within_minutes=off_within_minutes, direction=direction, min_move_pct=min_move_pct)


class Games(_Resource[R]):
    """The Swedish tote's pool games (V75, V85, V86, V64, V65, GS75, V5, V4, V3)."""

    def list(self, date: Optional[DateLike] = None, type: Union[str, Sequence[str], None] = None,  # noqa: A002
             country: Countries = None, *, limit: Optional[int] = None, cursor: Optional[str] = None,
             page: Optional[int] = None, from_: Optional[DateLike] = None, to: Optional[DateLike] = None,
             status: Union[str, Sequence[str], None] = None) -> R:
        """``GET /v1/games``: the games of a day (yesterday by default) with legs, winning numbers and payouts. Free
        reads yesterday, Live the last 30 days, Archive any day; payouts are on Analyst. ``from_``: the first of
        several days, in place of ``date``. ``to``: the last of several days. ``status``: one or more of ``upcoming``,
        ``racing``, ``result`` and ``no_result``."""
        return self._get("/v1/games", date=date, type=type, country=country, limit=limit, cursor=cursor, page=page,
                         **{"from": from_}, to=to, status=status)

    def get(self, id: str) -> R:  # noqa: A002
        """``GET /v1/games/{id}``: one game with its legs, winning numbers and payouts."""
        return self._get("/v1/games/{id}", id=id)

    def form(self, id: str) -> R:  # noqa: A002
        """``GET /v1/games/{id}/form``: every leg's runners with form, days off, driver and trainer form and the odds
        now; on Analyst also speed figures and pool shares. Live plan and up."""
        return self._get("/v1/games/{id}/form", id=id)

    def payout_explained(self, id: str) -> R:  # noqa: A002
        """``GET /v1/games/{id}/payout-explained``: why a finished pool game paid what it did: each leg's winner
        with its share of the pool, and how rare the full row was. Analyst plan."""
        return self._get("/v1/games/{id}/payout-explained", id=id)

    def shares(self, id: str, *, before: Optional[int] = None) -> R:  # noqa: A002
        """``GET /v1/games/{id}/shares``: every runner's share of a pool game at up to nine set times before the
        first leg, and at the end. ``before``: one reading only: 240, 120, 60, 40, 30, 20, 10, 5 or 1 minutes before
        the first leg. Analyst plan."""
        return self._get("/v1/games/{id}/shares", id=id, before=before)


# ------------------------------------------------------------------------------------------------------------ archive


class Archive(_Resource[R]):
    """The archive: results and meetings as far back as held, whole days as files, and search. Archive plan and up."""

    FORMATS = ("json", "csv", "ndjson", "csv.gz", "ndjson.gz")

    def results(self, from_: DateLike, to: DateLike, country: Countries = None, racecourse: Optional[str] = None, *,
                limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None,
                gait: Optional[str] = None, distance_min: Optional[int] = None, distance_max: Optional[int] = None,
                start: Optional[str] = None, going: Union[str, Sequence[str], None] = None) -> R:
        """``GET /v1/archive/results``: every result between two days, at most 31 days a call. For longer, use
        :meth:`every_result`. ``going``: only races run on this going, one or more words, such as ``fast``, ``good``,
        ``heavy`` or ``winter``."""
        return self._get("/v1/archive/results", **{"from": from_}, to=to, country=country, racecourse=racecourse,
                         limit=limit, cursor=cursor, page=page, gait=gait, distance_min=distance_min,
                         distance_max=distance_max, start=start, going=going)

    def meetings(self, from_: DateLike, to: DateLike, country: Countries = None, racecourse: Optional[str] = None, *,
                 limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None) -> R:
        """``GET /v1/archive/meetings``: every meeting between two days, with its race count."""
        return self._get("/v1/archive/meetings", **{"from": from_}, to=to, country=country, racecourse=racecourse,
                         limit=limit, cursor=cursor, page=page)

    def day(self, date: DateLike, country: Countries = None) -> R:
        """``GET /v1/archive/days/{date}?format=json``: a day's counts and the addresses of its files."""
        return self._get("/v1/archive/days/{date}", date=date, format="json", country=country)

    def search(self, q: str, type: Optional[str] = None, country: Countries = None, *, limit: Optional[int] = None,  # noqa: A002
               fuzzy: Optional[bool] = None, born: Optional[int] = None, page: Optional[int] = None,
               cursor: Optional[str] = None) -> R:
        """``GET /v1/search``: horses, drivers, trainers and racecourses by name (at least 3 letters). ``fuzzy``:
        ``true`` adds close spellings after the exact matches. ``born``: a year of birth."""
        return self._get("/v1/search", q=q, type=type, country=country, limit=limit, fuzzy=fuzzy, born=born, page=page,
                         cursor=cursor)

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

    def changes(self, *, updated_since: Optional[TimeLike] = None, country: Countries = None,
                racecourse: Optional[str] = None, kind: Optional[str] = None, cursor: Optional[str] = None,
                limit: Optional[int] = None) -> R:
        """``GET /v1/archive/changes``: races of any year that were added, filled in, corrected or removed since a
        time, oldest first. For keeping a copy of your own up to date. ``updated_since``: a time in UTC, as
        ``YYYY-MM-DDTHH:MM:SSZ``. The last 7 days when left out. ``racecourse``: a racecourse id, such as
        ``hr_tk_rgvaf8vv``. ``kind``: one kind of change: ``added``, ``result``, ``runners``, ``corrected``,
        ``filled`` or ``removed``. Archive plan."""
        return self._get("/v1/archive/changes", updated_since=updated_since, country=country, racecourse=racecourse,
                         kind=kind, cursor=cursor, limit=limit)

    def big_races(self, *, race: Union[str, Sequence[str], None] = None, year: Optional[int] = None,
                  horse: Optional[str] = None, page: Optional[int] = None, cursor: Optional[str] = None,
                  limit: Optional[int] = None) -> R:
        """``GET /v1/big-races``: who won the Elitloppet and four more of Sweden's biggest trotting races, year by
        year since 1927. ``race``: one or more of ``elitloppet``, ``trav-kriterium``, ``trav-oaks``,
        ``wallenius-kleberg`` and ``european-championship-mares``. All five when left out. ``year``: one year.
        ``horse``: a horse id: the big races it won. Archive plan."""
        return self._get("/v1/big-races", race=race, year=year, horse=horse, page=page, cursor=cursor, limit=limit)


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
             limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None,
             sire_id: Optional[str] = None, dam_id: Optional[str] = None, dam_sire_id: Optional[str] = None) -> R:
        """``GET /v1/horses``: horses by country, sex (mare, gelding, stallion) or year of birth. ``sire_id``: only
        the horses this stallion sired. ``dam_id``: only the foals of this mare. ``dam_sire_id``: only horses out of
        this stallion's daughters."""
        return self._get("/v1/horses", country=country, born=born, sex=sex, limit=limit, cursor=cursor, page=page,
                         sire_id=sire_id, dam_id=dam_id, dam_sire_id=dam_sire_id)

    def get(self, id: str) -> R:  # noqa: A002
        """``GET /v1/horses/{id}``: a horse's profile with its record and best km time."""
        return self._get("/v1/horses/{id}", id=id)

    def starts(self, id: str, *, limit: Optional[int] = None, cursor: Optional[str] = None, page: Optional[int] = None,  # noqa: A002
               from_: Optional[DateLike] = None, to: Optional[DateLike] = None, racecourse: Optional[str] = None,
               country: Countries = None, distance_min: Optional[int] = None, distance_max: Optional[int] = None,
               start: Optional[str] = None, gait: Optional[str] = None, going: Union[str, Sequence[str], None] = None) -> R:
        """``GET /v1/horses/{id}/starts``: every start of its career, newest first. ``from_``: the first day. The
        whole career when left out. ``to``: the last day. Up to now when left out. ``racecourse``: a racecourse id,
        such as ``hr_tk_rgvaf8vv``. ``country``: one or more two-letter country codes. ``going``: only races run on
        this going, one or more words, such as ``fast``, ``good``, ``heavy`` or ``winter``."""
        return self._get("/v1/horses/{id}/starts", id=id, limit=limit, cursor=cursor, page=page, **{"from": from_}, to=to,
                         racecourse=racecourse, country=country, distance_min=distance_min, distance_max=distance_max,
                         start=start, gait=gait, going=going)

    def earnings(self, id: str) -> R:  # noqa: A002
        """``GET /v1/horses/{id}/earnings``: prize money year by year, with starts and wins."""
        return self._get("/v1/horses/{id}/earnings", id=id)

    def offspring_starts(self, id: str, *, age: Union[str, Sequence[str], None] = None, born: Optional[int] = None,  # noqa: A002
                         from_: Optional[DateLike] = None, to: Optional[DateLike] = None, country: Countries = None,
                         distance_min: Optional[int] = None, distance_max: Optional[int] = None,
                         page: Optional[int] = None, cursor: Optional[str] = None, limit: Optional[int] = None) -> R:
        """``GET /v1/horses/{id}/offspring/starts``: every start of a stallion's or a mare's offspring, newest
        first, with each horse's age, place, km time and prize money. ``age``: the age in the year of the race, one
        or more. ``born``: a year of birth. ``from_``: the first day. As far back as held when left out. ``to``: the
        last day. Up to now when left out. Archive plan."""
        return self._get("/v1/horses/{id}/offspring/starts", id=id, age=age, born=born, **{"from": from_}, to=to,
                         country=country, distance_min=distance_min, distance_max=distance_max, page=page, cursor=cursor,
                         limit=limit)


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

    def form_guide(self, race: str, *, as_of: Optional[DateLike] = None) -> R:
        """``GET /v1/stats/races/{id}/form-guide``: every runner's form line, last figure, driver strike rate and draw
        share. ``as_of``: count only results from before this day, as ``YYYY-MM-DD``. The race's own day when left
        out."""
        return self._get("/v1/stats/races/{id}/form-guide", id=race, as_of=as_of)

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

    def driver_distances(self, id: str, *, season: Optional[int] = None, racecourse: Optional[str] = None) -> R:  # noqa: A002
        """``GET /v1/stats/drivers/{id}/distances``: a driver's strike rate, place rate and average km time for each
        distance band. ``season``: a year, such as 2026. ``racecourse``: a racecourse id, such as
        ``hr_tk_rgvaf8vv``. Analyst plan."""
        return self._get("/v1/stats/drivers/{id}/distances", id=id, season=season, racecourse=racecourse)

    def driver_same_horse(self, id: str, *, season: Optional[int] = None) -> R:  # noqa: A002
        """``GET /v1/stats/drivers/{id}/same-horse``: whether horses do better with a driver than the same horses do
        with others, in speed figures, places and breaks. ``season``: a year, such as 2026. Analyst plan."""
        return self._get("/v1/stats/drivers/{id}/same-horse", id=id, season=season)

    def trainer_racecourses(self, id: str, *, season: Optional[int] = None, country: Countries = None,  # noqa: A002
                            page: Optional[int] = None, limit: Optional[int] = None) -> R:
        """``GET /v1/stats/trainers/{id}/racecourses``: how a trainer's runners do at each racecourse. ``season``: a
        year, such as 2026. Analyst plan."""
        return self._get("/v1/stats/trainers/{id}/racecourses", id=id, season=season, country=country, page=page, limit=limit)

    def trainer_rest(self, id: str, *, season: Optional[int] = None, country: Countries = None) -> R:  # noqa: A002
        """``GET /v1/stats/trainers/{id}/rest``: how a trainer's horses run after a break, by the days since their
        last start. ``season``: a year, such as 2026. Analyst plan."""
        return self._get("/v1/stats/trainers/{id}/rest", id=id, season=season, country=country)

    def speed(self, from_: DateLike, to: DateLike, *, country: Countries = None, racecourse: Optional[str] = None,
              page: Optional[int] = None, cursor: Optional[str] = None, limit: Optional[int] = None) -> R:
        """``GET /v1/stats/speed``: speed figures of every runner between two days, at most 31, each beside the
        horse's best and latest figure before that race. ``from_``: the first day, as ``YYYY-MM-DD``. ``to``: the
        last day, at most 31 days in all. ``racecourse``: a racecourse id, such as ``hr_tk_rgvaf8vv``. Analyst plan."""
        return self._get("/v1/stats/speed", **{"from": from_}, to=to, country=country, racecourse=racecourse, page=page,
                         cursor=cursor, limit=limit)

    def next_starts(self, id: str, *, as_of: Optional[DateLike] = None) -> R:  # noqa: A002
        """``GET /v1/stats/races/{id}/next-starts``: what the runners of a race did next: each one's next start
        within 90 days, and how many won or were placed beside what is normal. ``as_of``: count later starts up to
        this day, as ``YYYY-MM-DD``. Everything held when left out. Analyst plan."""
        return self._get("/v1/stats/races/{id}/next-starts", id=id, as_of=as_of)

    def track_speed(self, id: str) -> R:  # noqa: A002
        """``GET /v1/stats/meetings/{id}/track-speed``: whether the track ran fast or slow at a meeting, in seconds
        a kilometre, with a likely range. Analyst plan."""
        return self._get("/v1/stats/meetings/{id}/track-speed", id=id)

    def shoes_sulky(self, by: str, *, country: Countries = None, season: Optional[int] = None) -> R:
        """``GET /v1/stats/shoes-sulky``: win and break rates by shoes, by a change of shoes, or by sulky, beside
        the wins the final odds expected. ``by``: ``shoes``, ``change`` or ``sulky``. ``season``: a year, such as
        2026. Analyst plan."""
        return self._get("/v1/stats/shoes-sulky", by=by, country=country, season=season)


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
