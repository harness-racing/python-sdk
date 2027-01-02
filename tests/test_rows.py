from __future__ import annotations

import pytest

from harness_racing import runner_rows

RACE = {
    "id": "hr_rc_1", "country": "SE", "racecourse": {"id": "hr_tk_1", "name": "Solvalla"}, "date": "2026-12-20", "number": 4,
    "distance_m": 2140, "start": "autostart", "prize": {"amount": 100000, "currency": "SEK"}, "status": "result",
    "runners": [
        {"place": 1, "number": 3, "horse": {"id": "hr_hs_1", "name": "Aurora"}, "driver": {"id": "hr_dr_1", "name": "A Driver"},
         "trainer": None, "km_time": "1:12.6", "odds": 2.4, "prize": 50000, "status": "finished"},
        {"place": None, "number": 5, "horse": {"id": "hr_hs_2", "name": "Boreas"}, "driver": None, "km_time": None, "status": "disqualified"},
    ],
}


def test_a_row_for_each_runner_on_every_page(hr, q):
    q.page([RACE], next_cursor="c2")
    q.page([{**RACE, "id": "hr_rc_2"}])
    rows = list(hr.results.yesterday(country="SE").rows())
    assert [(r["race_id"], r["horse"], r["place"]) for r in rows] == [
        ("hr_rc_1", "Aurora", 1), ("hr_rc_1", "Boreas", None), ("hr_rc_2", "Aurora", 1), ("hr_rc_2", "Boreas", None)]
    assert q.query(1) == {"country": "SE", "cursor": "c2"}
    first = rows[0]
    assert (first["racecourse"], first["race_number"], first["number"], first["currency"]) == ("Solvalla", 4, 3, "SEK")
    assert first["km_seconds"] == 72.6 and rows[1]["km_seconds"] is None and rows[1]["driver"] is None
    assert len({tuple(r) for r in rows}) == 1  # the same columns on every row, in the same order


def test_one_race_and_a_race_day(hr, q):
    q.page(RACE)
    assert len(list(hr.results.get("hr_rc_1").rows())) == 2
    card = {**RACE, "runners": [{**RACE["runners"][0], "form_line": "1-3-2", "days_since": 9, "odds_now": 2.2}]}
    q.page([{"id": "hr_mt_1", "card": [card, card]}])
    rows = list(hr.days.get("today").rows())
    assert len(rows) == 2 and (rows[0]["form_line"], rows[0]["days_since"], rows[0]["odds_now"]) == ("1-3-2", 9, 2.2)


def test_rows_of_anything_else_are_refused(hr, q):
    q.page([{"id": "hr_hs_1", "name": "Aurora"}])
    with pytest.raises(ValueError, match="no runners"):
        list(hr.horses.list("SE").rows())
    q.page([])
    assert list(hr.results.yesterday().rows()) == []


def test_rows_of_any_races():
    assert [r["horse_id"] for r in runner_rows(iter([RACE]))] == ["hr_hs_1", "hr_hs_2"]


@pytest.mark.asyncio
async def test_rows_with_async_for(ahr, q):
    q.page([RACE], next_cursor="c2")
    q.page([RACE])
    page = await ahr.results.yesterday()
    assert len([r async for r in page.rows()]) == 4
