from __future__ import annotations

import json
from typing import Any, Callable, Optional

import httpx
import pytest

import harness_racing


class Queue:
    """Answers from a queue and records every request, so tests run with no network."""

    def __init__(self) -> None:
        self.answers: list[Any] = []
        self.requests: list[httpx.Request] = []

    def json(self, status: int, body: dict[str, Any], headers: Optional[dict[str, str]] = None) -> "Queue":
        self.answers.append(httpx.Response(status, json=body, headers={"x-request-id": "req_test", **(headers or {})}))
        return self

    def raw(self, status: int, content: bytes, headers: Optional[dict[str, str]] = None) -> "Queue":
        self.answers.append(httpx.Response(status, content=content, headers=headers or {}))
        return self

    def fail(self, exc: Exception) -> "Queue":
        self.answers.append(exc)
        return self

    def page(self, data: Any, **meta: Any) -> "Queue":
        return self.json(200, {"data": data, "meta": meta})

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if not self.answers:
            raise AssertionError(f"No answer queued for {request.method} {request.url}")
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a

    def query(self, n: int = 0) -> dict[str, str]:
        return dict(self.requests[n].url.params)

    def path(self, n: int = 0) -> str:
        return self.requests[n].url.raw_path.decode().split("?")[0]

    def body(self, n: int = 0) -> Any:
        return json.loads(self.requests[n].content)


@pytest.fixture
def q() -> Queue:
    return Queue()


@pytest.fixture
def slept() -> list[float]:
    return []


@pytest.fixture
def hr(q: Queue, slept: list[float]) -> harness_racing.Client:
    c = harness_racing.Client("test_key", http_client=httpx.Client(transport=httpx.MockTransport(q.handler)))
    c._sleep = slept.append  # type: ignore[assignment]
    return c


@pytest.fixture
def ahr(q: Queue, slept: list[float]) -> harness_racing.AsyncClient:
    c = harness_racing.AsyncClient("test_key", http_client=httpx.AsyncClient(transport=httpx.MockTransport(q.handler)))

    async def sleep(s: float) -> None:
        slept.append(s)

    c._sleep = sleep  # type: ignore[assignment]
    return c
