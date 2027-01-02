"""Answers from the API, and the limits they report."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Awaitable, Callable, Iterator, Optional

import httpx

from ._rows import runner_rows

__all__ = ["RateLimit", "Response", "AsyncResponse"]


@dataclass(frozen=True)
class RateLimit:
    """The key's limits as the last answer reported them. A house or unlimited key reads ``None``."""

    limit: Optional[int]
    remaining: Optional[int]
    resets_at: Optional[datetime]
    quota_remaining: Optional[int]

    @classmethod
    def from_headers(cls, headers: httpx.Headers) -> "RateLimit":
        def num(name: str) -> Optional[int]:
            v = headers.get(name)
            return int(v) if v is not None and v.isdigit() else None

        reset = num("x-ratelimit-reset")
        return cls(
            limit=num("x-ratelimit-limit"),
            remaining=num("x-ratelimit-remaining"),
            resets_at=datetime.fromtimestamp(reset, tz=timezone.utc) if reset is not None else None,
            quota_remaining=num("x-quota-remaining"),
        )


class _Base:
    """What every answer carries: its data and meta, and what the headers say."""

    __slots__ = ("data", "meta", "http")

    def __init__(self, data: Any, meta: dict[str, Any], http: httpx.Response) -> None:
        self.data = data
        self.meta = meta
        self.http = http

    @property
    def request_id(self) -> Optional[str]:
        """The id of this request: quote it to support and it is found in seconds."""
        v = self.http.headers.get("x-request-id")
        return str(v) if v is not None else None

    @property
    def cache(self) -> Optional[str]:
        """``"hit"`` when the answer came from the API's shared cache, ``"build"`` when it was made for this call."""
        v = self.http.headers.get("x-cache")
        return str(v) if v is not None else None

    @property
    def rate_limit(self) -> RateLimit:
        return RateLimit.from_headers(self.http.headers)

    @property
    def next_cursor(self) -> Optional[str]:
        c = self.meta.get("next_cursor")
        return c if isinstance(c, str) and c else None

    def to_dict(self) -> dict[str, Any]:
        return {"data": self.data, "meta": self.meta}

    # the answer behaves like its data
    def __getitem__(self, key: Any) -> Any:
        return self.data[key]

    def get(self, key: Any, default: Any = None) -> Any:
        if isinstance(self.data, dict):
            return self.data.get(key, default)
        if isinstance(self.data, list) and isinstance(key, int) and -len(self.data) <= key < len(self.data):
            return self.data[key]
        return default

    def __iter__(self) -> Iterator[Any]:
        return iter(self.data if isinstance(self.data, (list, dict)) else [])

    def __len__(self) -> int:
        return len(self.data) if isinstance(self.data, (list, dict)) else 0

    def __contains__(self, key: Any) -> bool:
        return isinstance(self.data, (list, dict)) and key in self.data

    def __bool__(self) -> bool:
        return True

    def __repr__(self) -> str:
        n = f"{len(self)} items" if isinstance(self.data, list) else type(self.data).__name__
        return f"<{type(self).__name__} {n} request_id={self.request_id!r}>"


class Response(_Base):
    """One answer. For lists, :meth:`items` walks every page for you, following ``next_cursor``."""

    __slots__ = ("_next",)

    def __init__(self, data: Any, meta: dict[str, Any], http: httpx.Response,
                 next_page: Optional[Callable[[str], "Response"]] = None) -> None:
        super().__init__(data, meta, http)
        self._next = next_page

    @property
    def has_more(self) -> bool:
        return self.next_cursor is not None and self._next is not None

    def next_page(self) -> Optional["Response"]:
        """The next page, or ``None`` on the last one."""
        c = self.next_cursor
        return self._next(c) if c is not None and self._next is not None else None

    def pages(self) -> Iterator["Response"]:
        """Every page, this one first."""
        page: Optional[Response] = self
        while page is not None:
            yield page
            page = page.next_page()

    def items(self, max: Optional[int] = None) -> Iterator[Any]:  # noqa: A002 - reads naturally at the call
        """Every item of every page, fetched as you go: memory stays flat however long the list."""
        n = 0
        for page in self.pages():
            for item in (page.data if isinstance(page.data, list) else []):
                if max is not None and n >= max:
                    return
                yield item
                n += 1

    def rows(self) -> Iterator[dict[str, Any]]:
        """One flat row per runner, over every page: see :func:`~harness_racing.runner_rows`. For answers that hold
        races with their runners, such as results, racecards, one race or a race day.

        >>> pandas.DataFrame(hr.results.yesterday(country="SE").rows())
        """
        yield from runner_rows([self.data] if isinstance(self.data, dict) else self.items())


class AsyncResponse(_Base):
    """One answer from :class:`~harness_racing.AsyncClient`. :meth:`items` is an async iterator over every page."""

    __slots__ = ("_next",)

    def __init__(self, data: Any, meta: dict[str, Any], http: httpx.Response,
                 next_page: Optional[Callable[[str], Awaitable["AsyncResponse"]]] = None) -> None:
        super().__init__(data, meta, http)
        self._next = next_page

    @property
    def has_more(self) -> bool:
        return self.next_cursor is not None and self._next is not None

    async def next_page(self) -> Optional["AsyncResponse"]:
        c = self.next_cursor
        return await self._next(c) if c is not None and self._next is not None else None

    async def pages(self) -> AsyncIterator["AsyncResponse"]:
        page: Optional[AsyncResponse] = self
        while page is not None:
            yield page
            page = await page.next_page()

    async def items(self, max: Optional[int] = None) -> AsyncIterator[Any]:  # noqa: A002
        n = 0
        async for page in self.pages():
            for item in (page.data if isinstance(page.data, list) else []):
                if max is not None and n >= max:
                    return
                yield item
                n += 1

    async def rows(self) -> AsyncIterator[dict[str, Any]]:
        """As :meth:`Response.rows`, with ``async for``."""
        if isinstance(self.data, dict):
            for row in runner_rows([self.data]):
                yield row
            return
        async for race in self.items():
            for row in runner_rows([race]):
                yield row
