from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

import harness_racing
from harness_racing import (
    AuthenticationError,
    ConnectionError,
    HarnessRacingError,
    NotFoundError,
    QuotaExceededError,
    ServerError,
    UpgradeRequiredError,
    ValidationError,
)


def test_sends_the_key_and_a_user_agent(hr, q):
    q.page([])
    hr.reference.countries()
    r = q.requests[0]
    assert r.headers["X-API-Key"] == "test_key"
    assert "harness-racing-python-sdk/" in r.headers["User-Agent"]
    assert str(r.url) == "https://api.harnessracingapi.com/v1/countries"


def test_a_missing_key_is_refused_early(monkeypatch):
    monkeypatch.delenv("HARNESS_RACING_API_KEY", raising=False)
    with pytest.raises(HarnessRacingError):
        harness_racing.Client()


def test_the_key_can_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("HARNESS_RACING_API_KEY", "env_key")
    assert harness_racing.Client()._api_key == "env_key"


def test_parameters_are_normalised(hr, q):
    q.page([])
    hr.results.list(date=date(2026, 12, 20), country=["SE", "NO"])
    assert q.path() == "/v1/results"
    assert q.query() == {"date": "2026-12-20", "country": "SE,NO"}


def test_since_is_sent_as_utc(hr, q):
    q.page([])
    hr.changes.since(datetime(2026, 12, 21, 19, 0, tzinfo=timezone(timedelta(hours=1))), kind="scratching")
    assert q.query() == {"since": "2026-12-21T18:00:00Z", "kind": "scratching"}


def test_nothing_left_out_is_sent(hr, q):
    q.page([])
    hr.racecards.list()
    assert q.query() == {}


def test_path_parameters_are_encoded(hr, q):
    q.page({})
    hr.horses.get("a/b c")
    assert q.path() == "/v1/horses/a%2Fb%20c"


def test_from_is_sent_as_from(hr, q):
    q.page([])
    q.page([])
    hr.archive.results("2025-01-01", "2025-01-31", country="FR")
    hr.drivers.starts("hr_dr_1", "2026-01-01", "2026-01-31")
    assert q.query(0) == {"from": "2025-01-01", "to": "2025-01-31", "country": "FR"}
    assert q.path(1) == "/v1/drivers/hr_dr_1/starts"
    assert q.query(1) == {"from": "2026-01-01", "to": "2026-01-31"}


def test_a_response_behaves_like_its_data(hr, q):
    q.json(200, {"data": {"id": "hr_rc_1", "runners": [1, 2]}, "meta": {}},
           {"x-cache": "hit", "x-ratelimit-remaining": "59", "x-quota-remaining": "9990"})
    r = hr.racecards.race("hr_rc_1")
    assert r["id"] == "hr_rc_1"
    assert r.get("missing", "x") == "x"
    assert "runners" in r
    assert r.cache == "hit"
    assert r.request_id == "req_test"
    assert r.rate_limit.remaining == 59
    assert hr.last_rate_limit is not None and hr.last_rate_limit.quota_remaining == 9990
    assert r.to_dict() == {"data": {"id": "hr_rc_1", "runners": [1, 2]}, "meta": {}}


def test_items_follow_the_cursor(hr, q):
    q.page([{"id": 1}, {"id": 2}], next_cursor="c2")
    q.page([{"id": 3}], next_cursor=None)
    assert [r["id"] for r in hr.results.yesterday(country="SE").items()] == [1, 2, 3]
    assert q.query(1) == {"country": "SE", "cursor": "c2"}


def test_items_stop_at_max(hr, q):
    q.page([1, 2, 3], next_cursor="c2")
    assert list(hr.horses.list().items(max=2)) == [1, 2]
    assert len(q.requests) == 1


@pytest.mark.parametrize("status,err,cls", [
    (401, {"code": "unauthorized", "message": "Send your key"}, AuthenticationError),
    (403, {"code": "upgrade_required", "message": "Analyst only", "plan_needed": "analyst"}, UpgradeRequiredError),
    (404, {"code": "not_found", "message": "No race"}, NotFoundError),
    (422, {"code": "unknown_parameter", "message": "x is not a parameter", "allowed": ["date"]}, ValidationError),
    (429, {"code": "quota_exceeded", "message": "Spent", "plan_needed": "complete"}, QuotaExceededError),
])
def test_errors_map_to_exceptions_and_are_not_retried(hr, q, status, err, cls):
    q.json(status, {"error": {**err, "docs": "https://harnessracingapi.com/documentation/errors"}})
    with pytest.raises(cls) as ei:
        hr.results.get("hr_rc_1")
    e = ei.value
    assert e.code == err["code"] and e.status == status
    assert "req_test" in str(e)
    assert e.docs == "https://harnessracingapi.com/documentation/errors"
    if isinstance(e, UpgradeRequiredError):
        assert e.plan_needed == "analyst"
    if isinstance(e, ValidationError):
        assert e.allowed == ["date"]
    assert len(q.requests) == 1


def test_a_rate_limit_is_retried_after_retry_after(hr, q, slept):
    q.json(429, {"error": {"code": "rate_limited", "message": "Slow down"}}, {"retry-after": "3"})
    q.page({"ok": True})
    assert hr.reference.status()["ok"] is True
    assert slept == [3.0]


def test_server_errors_are_retried_then_raised(hr, q, slept):
    for s in (500, 502, 503):
        q.json(s, {"error": {"code": "server_error", "message": "x"}})
    with pytest.raises(ServerError):
        hr.reference.status()
    assert len(q.requests) == 3 and len(slept) == 2


def test_connection_errors_are_retried(hr, q):
    q.fail(httpx.ConnectError("reset"))
    q.page([])
    hr.reference.countries()
    assert len(q.requests) == 2


def test_connection_errors_become_ours(hr, q):
    for _ in range(3):
        q.fail(httpx.ConnectError("down"))
    with pytest.raises(ConnectionError):
        hr.reference.countries()


def test_a_post_is_never_retried_on_a_server_error(hr, q):
    q.json(500, {"error": {"code": "server_error", "message": "x"}})
    with pytest.raises(ServerError):
        hr.webhooks.create("https://example.com/hook")
    assert len(q.requests) == 1


def test_webhook_create_sends_json(hr, q):
    q.page({"id": "wh_1", "secret": "s"})
    hr.webhooks.create("https://example.com/hook", ["result.final", "race.abandoned"], "SE")
    r = q.requests[0]
    assert r.method == "POST" and r.headers["Content-Type"] == "application/json"
    assert q.body() == {"url": "https://example.com/hook", "events": ["result.final", "race.abandoned"], "country": "SE"}


def test_ratings_use_the_api_names(hr, q):
    q.page([])
    hr.ratings.horses(country="FR", min_figures=3)
    assert q.query() == {"country": "FR", "min_figures": "3"}


def test_archive_download_and_day_races(hr, q, tmp_path):
    import gzip
    q.raw(200, b"race_id,country\nhr_rc_1,SE\n", {"content-type": "text/csv"})
    q.raw(200, gzip.compress(b'{"id":"a"}\n{"id":"b"}\n'))
    path = hr.archive.download_day("2025-06-01", "csv", "SE", save_to=tmp_path / "d.csv")
    assert path.read_bytes().startswith(b"race_id,country")
    assert q.query(0) == {"format": "csv", "country": "SE"} and q.path(0) == "/v1/archive/days/2025-06-01"
    assert [r["id"] for r in hr.archive.day_races("2025-06-01")] == ["a", "b"]
    assert q.query(1) == {"format": "ndjson.gz"}


def test_context_manager_closes(q):
    with harness_racing.Client("k", http_client=httpx.Client(transport=httpx.MockTransport(q.handler))) as c:
        q.page([])
        c.reference.countries()


def test_every_result_goes_31_days_at_a_time(hr, q):
    q.page([{"id": "a"}], next_cursor="c1").page([{"id": "b"}]).page([{"id": "c"}])
    assert [r["id"] for r in hr.archive.every_result("2025-01-01", date(2025, 2, 10), "SE")] == ["a", "b", "c"]
    asked = [(q.query(n)["from"], q.query(n)["to"], q.query(n).get("cursor")) for n in range(3)]
    assert asked == [("2025-01-01", "2025-01-31", None), ("2025-01-01", "2025-01-31", "c1"), ("2025-02-01", "2025-02-10", None)]
    assert q.query(2)["country"] == "SE" and list(hr.archive.every_result("2025-02-01", "2025-01-01")) == []
