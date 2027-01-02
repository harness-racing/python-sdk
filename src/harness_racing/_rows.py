"""Races as a table: one flat row per runner."""

from __future__ import annotations

import re
from typing import Any, Iterable, Iterator, Optional

__all__ = ["runner_rows"]

_KM = re.compile(r"(\d+):(\d+(?:\.\d+)?)")


def _seconds(km_time: Any) -> Optional[float]:
    m = _KM.fullmatch(km_time) if isinstance(km_time, str) else None
    return round(60 * int(m.group(1)) + float(m.group(2)), 3) if m else None


def _part(row: dict[str, Any], key: str) -> dict[str, Any]:
    v = row.get(key)
    return v if isinstance(v, dict) else {}


def _races(items: Iterable[Any]) -> Iterator[dict[str, Any]]:
    for x in items:
        if isinstance(x, dict) and isinstance(x.get("runners"), list):
            yield x
        elif isinstance(x, dict) and isinstance(x.get("card"), list):  # a meeting of the race-day bundle
            yield from _races(x["card"])
        else:
            raise ValueError("There are no runners here. Rows come from races with their runners: results, racecards, a race day or the archive.")


def runner_rows(races: Iterable[Any]) -> Iterator[dict[str, Any]]:
    """One flat row per runner, from any races that carry their runners: results, racecards, the meetings of a race
    day, ``archive.every_result()`` or ``archive.day_races()``.

    Every row has the same keys, so it goes into ``pandas.DataFrame`` or ``csv.DictWriter`` as it is. What a race does
    not give is ``None``. ``km_seconds`` is the km time as a number, so it can be sorted and averaged.

    >>> for row in runner_rows(hr.archive.every_result("2026-11-01", "2026-12-15", country="SE")):
    ...     print(row["date"], row["racecourse"], row["horse"], row["km_seconds"])
    """
    for race in _races(races):
        course, purse = _part(race, "racecourse"), _part(race, "prize")
        head = {
            "race_id": race.get("id"), "country": race.get("country"), "date": race.get("date"), "off": race.get("off"),
            "racecourse_id": course.get("id"), "racecourse": course.get("name"), "race_number": race.get("number"),
            "race_name": race.get("name"), "distance_m": race.get("distance_m"), "start": race.get("start"),
            "gait": race.get("gait"), "going": race.get("going"), "race_status": race.get("status"),
        }
        for r in race["runners"]:
            horse, driver, trainer = _part(r, "horse"), _part(r, "driver"), _part(r, "trainer")
            yield {
                **head,
                "number": r.get("number"), "post": r.get("post"), "start_distance_m": r.get("start_distance_m"),
                "horse_id": horse.get("id"), "horse": horse.get("name"), "born": horse.get("born"), "sex": horse.get("sex"),
                "driver_id": driver.get("id"), "driver": driver.get("name"),
                "trainer_id": trainer.get("id"), "trainer": trainer.get("name"),
                "status": r.get("status"), "place": r.get("place"), "km_time": r.get("km_time"),
                "km_seconds": _seconds(r.get("km_time")), "odds": r.get("odds"), "prize": r.get("prize"),
                "currency": purse.get("currency"), "form_line": r.get("form_line"), "days_since": r.get("days_since"),
                "odds_now": r.get("odds_now"),
            }
