from __future__ import annotations

import httpx
import pytest

import harness_racing
from harness_racing import Event


def sse(*blocks: str) -> httpx.Response:
    return httpx.Response(200, content="".join(blocks).encode(), headers={"content-type": "text/event-stream"})


def test_events_are_parsed_and_pings_skipped(q):
    q.answers.append(sse(
        "id: 1\n: ping 2026-12-21T18:00:00Z\n\n",
        "id: 2\nevent: result\ndata: {\"race\":\"hr_rc_1\"}\n\n",
        "id: 3\nevent: odds\ndata: {\"race\":\"hr_rc_2\"}\n\n",
    ))
    hr = harness_racing.Client("k", http_client=httpx.Client(transport=httpx.MockTransport(q.handler)))
    seen: list[tuple] = []

    def on(e: Event):
        seen.append((e.id, e.type, (e.data or {}).get("race")))
        return len(seen) < 2

    hr.stream.listen(on, events=["result", "odds"], country="SE")
    assert seen == [("2", "result", "hr_rc_1"), ("3", "odds", "hr_rc_2")]
    assert q.requests[0].headers["Accept"] == "text/event-stream"
    assert q.query() == {"events": "result,odds", "country": "SE"}


def test_a_reconnect_carries_on_from_the_last_id(q):
    q.answers.append(sse("id: 7\nevent: result\ndata: {}\n\n", "id: 8\nevent: reconnect\ndata: {\"after_ms\":1000}\n\n"))
    q.answers.append(sse("id: 9\nevent: result\ndata: {}\n\n"))
    hr = harness_racing.Client("k", http_client=httpx.Client(transport=httpx.MockTransport(q.handler)))
    n = []
    hr.stream.listen(lambda e: (n.append(e.id), len(n) < 2)[1])
    assert n == ["7", "9"]
    assert q.requests[1].headers["Last-Event-ID"] == "8"


@pytest.mark.asyncio
async def test_async_listen(q):
    q.answers.append(sse("id: 1\nevent: result\ndata: {\"race\":\"r\"}\n\n"))
    hr = harness_racing.AsyncClient("k", http_client=httpx.AsyncClient(transport=httpx.MockTransport(q.handler)))
    got = []

    async def on(e: Event):
        got.append(e.data)
        return False

    await hr.stream.listen(on)
    assert got == [{"race": "r"}]
