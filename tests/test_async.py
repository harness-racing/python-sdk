from __future__ import annotations

import pytest

from harness_racing import NotFoundError


@pytest.mark.asyncio
async def test_async_calls_and_pagination(ahr, q):
    q.page([{"id": 1}], next_cursor="c2")
    q.page([{"id": 2}])
    page = await ahr.results.yesterday(country=["SE", "FI"])
    assert [r["id"] async for r in page.items()] == [1, 2]
    assert q.query(1) == {"country": "SE,FI", "cursor": "c2"}


@pytest.mark.asyncio
async def test_async_errors_and_retries(ahr, q, slept):
    q.json(429, {"error": {"code": "rate_limited", "message": "x"}}, {"retry-after": "2"})
    q.json(404, {"error": {"code": "not_found", "message": "No race"}})
    with pytest.raises(NotFoundError):
        await ahr.results.get("hr_rc_x")
    assert slept == [2.0]


@pytest.mark.asyncio
async def test_async_stats_and_people(ahr, q):
    q.page([])
    q.page({})
    await ahr.stats.draw_bias("hr_tk_1", distance=2140, start="autostart")
    await ahr.trainers.get("hr_tr_1")
    assert q.query(0) == {"racecourse": "hr_tk_1", "distance": "2140", "start": "autostart"}
    assert q.path(1) == "/v1/trainers/hr_tr_1"


@pytest.mark.asyncio
async def test_async_every_result(ahr, q):
    q.page([{"id": "a"}]).page([{"id": "b"}])
    assert [r["id"] async for r in ahr.archive.every_result("2025-01-01", "2025-02-01")] == ["a", "b"]
