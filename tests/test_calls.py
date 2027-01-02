"""The calls of 1.2.0, each asked with everything it takes."""
from __future__ import annotations

import pytest

CALLS = [
    ("archive.changes", [], {"updated_since": "2026-12-05T00:00:00Z", "country": ["SE", "NO"], "racecourse": "word", "kind": "word", "cursor": "word", "limit": 3},
     "/v1/archive/changes", {"updated_since": "2026-12-05T00:00:00Z", "country": "SE,NO", "racecourse": "word", "kind": "word", "cursor": "word", "limit": "3"}),
    ("archive.big_races", [], {"race": ["a_1", "a_2"], "year": 3, "horse": "word", "page": 3, "cursor": "word", "limit": 3},
     "/v1/big-races", {"race": "a_1,a_2", "year": "3", "horse": "word", "page": "3", "cursor": "word", "limit": "3"}),
    ("racecards.entries", [], {"horse": ["a_1", "a_2"], "driver": ["a_1", "a_2"], "trainer": ["a_1", "a_2"], "from_": "2026-12-05", "to": "2026-12-05", "country": ["SE", "NO"], "page": 3, "cursor": "word", "limit": 3},
     "/v1/entries", {"horse": "a_1,a_2", "driver": "a_1,a_2", "trainer": "a_1,a_2", "from": "2026-12-05", "to": "2026-12-05", "country": "SE,NO", "page": "3", "cursor": "word", "limit": "3"}),
    ("account.faq", [], {"q": "word", "group": "word", "page": 3, "per_page": 3},
     "/v1/faq", {"q": "word", "group": "word", "page": "3", "per_page": "3"}),
    ("games.payout_explained", ["x_1"], {},
     "/v1/games/x_1/payout-explained", {}),
    ("games.shares", ["x_1"], {"before": 3},
     "/v1/games/x_1/shares", {"before": "3"}),
    ("horses.offspring_starts", ["x_1"], {"age": ["a_1", "a_2"], "born": 3, "from_": "2026-12-05", "to": "2026-12-05", "country": ["SE", "NO"], "distance_min": 3, "distance_max": 3, "page": 3, "cursor": "word", "limit": 3},
     "/v1/horses/x_1/offspring/starts", {"age": "a_1,a_2", "born": "3", "from": "2026-12-05", "to": "2026-12-05", "country": "SE,NO", "distance_min": "3", "distance_max": "3", "page": "3", "cursor": "word", "limit": "3"}),
    ("stats.driver_distances", ["x_1"], {"season": 3, "racecourse": "word"},
     "/v1/stats/drivers/x_1/distances", {"season": "3", "racecourse": "word"}),
    ("stats.driver_same_horse", ["x_1"], {"season": 3},
     "/v1/stats/drivers/x_1/same-horse", {"season": "3"}),
    ("stats.trainer_racecourses", ["x_1"], {"season": 3, "country": ["SE", "NO"], "page": 3, "limit": 3},
     "/v1/stats/trainers/x_1/racecourses", {"season": "3", "country": "SE,NO", "page": "3", "limit": "3"}),
    ("stats.trainer_rest", ["x_1"], {"season": 3, "country": ["SE", "NO"]},
     "/v1/stats/trainers/x_1/rest", {"season": "3", "country": "SE,NO"}),
    ("stats.speed", ["2026-12-01", "2026-12-31"], {"country": ["SE", "NO"], "racecourse": "word", "page": 3, "cursor": "word", "limit": 3},
     "/v1/stats/speed", {"from": "2026-12-01", "to": "2026-12-31", "country": "SE,NO", "racecourse": "word", "page": "3", "cursor": "word", "limit": "3"}),
    ("stats.next_starts", ["x_1"], {"as_of": "2026-12-05"},
     "/v1/stats/races/x_1/next-starts", {"as_of": "2026-12-05"}),
    ("stats.track_speed", ["x_1"], {},
     "/v1/stats/meetings/x_1/track-speed", {}),
    ("stats.shoes_sulky", ["shoes"], {"country": ["SE", "NO"], "season": 3},
     "/v1/stats/shoes-sulky", {"by": "shoes", "country": "SE,NO", "season": "3"}),
]


@pytest.mark.parametrize("call,args,choices,path,query", CALLS, ids=[c[0] for c in CALLS])
def test_asks_what_it_should(hr, q, call, args, choices, path, query):
    q.page([])
    group, name = call.split(".")
    getattr(getattr(hr, group), name)(*args, **choices)
    assert q.path() == path
    assert q.query() == {k: "true" if v == "True" else v for k, v in query.items()}


def test_several_horses_over_several_days(hr, q):
    q.page([])
    hr.results.list(from_="2026-12-01", to="2026-12-05", horse=["hr_hs_1", "hr_hs_2"])
    assert q.query() == {"from": "2026-12-01", "to": "2026-12-05", "horse": "hr_hs_1,hr_hs_2"}
