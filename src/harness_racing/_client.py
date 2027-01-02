"""The clients: :class:`Client` (blocking) and :class:`AsyncClient` (asyncio). Both reach every endpoint the same way."""

from __future__ import annotations

import asyncio
import json
import os
import platform
import random
import re
import time
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Awaitable, Mapping, Optional
from urllib.parse import quote

import httpx

from . import _resources as res
from ._errors import (
    APIError,
    ConnectionError,
    HarnessRacingError,
    NotReadyError,
    QuotaExceededError,
    RateLimitError,
    ServerError,
    error_from_response,
)
from ._response import AsyncResponse, RateLimit, Response
from ._version import __version__

__all__ = ["Client", "AsyncClient", "BASE_URL"]

BASE_URL = "https://api.harnessracingapi.com"
_PATH_PARAM = re.compile(r"\{(\w+)\}")
_IDEMPOTENT = {"GET", "HEAD", "DELETE"}


def _scalar(name: str, v: Any) -> str:
    """One value as the API reads it: lists comma separated, booleans as true or false, dates as YYYY-MM-DD and
    times (``since`` and ``updated_since``) as ISO 8601 in UTC."""
    if isinstance(v, datetime):
        if name in ("since", "updated_since"):
            v = v if v.tzinfo else v.replace(tzinfo=timezone.utc)
            return str(v.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Enum):
        return str(v.value)
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (list, tuple, set, frozenset)):
        return ",".join(_scalar(name, x) for x in v)
    return str(v)


def _clean(d: Mapping[str, Any]) -> dict[str, Any]:
    """Drops what was left out, so it is never sent."""
    return {k: v for k, v in d.items() if v is not None and v != "" and v != [] and v != ()}


class _Base:
    """What both clients share: the key, the address, the parameters and the retry rules."""

    def __init__(self, api_key: Optional[str], *, base_url: str, timeout: float, max_retries: int,
                 retry_base_delay: float, max_retry_delay: float, user_agent: Optional[str]) -> None:
        key = api_key if api_key is not None else os.environ.get("HARNESS_RACING_API_KEY")
        if not key or not key.strip():
            raise HarnessRacingError(
                "No API key: pass it to Client(api_key=...), or set HARNESS_RACING_API_KEY. "
                "A free key takes a minute at https://harnessracingapi.com/account"
            )
        self._api_key = key.strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self.retry_base_delay = retry_base_delay
        self.max_retry_delay = max_retry_delay
        ua = f"harness-racing-python-sdk/{__version__} python/{platform.python_version()}"
        self._user_agent = f"{user_agent} {ua}" if user_agent else ua
        self._last_rate_limit: Optional[RateLimit] = None

    @property
    def last_rate_limit(self) -> Optional[RateLimit]:
        """The limits the last answer reported, or ``None`` before the first call."""
        return self._last_rate_limit

    def _headers(self, accept: str = "application/json") -> dict[str, str]:
        return {"X-API-Key": self._api_key, "Accept": accept, "User-Agent": self._user_agent}

    def build_url(self, path: str, params: Optional[Mapping[str, Any]] = None) -> tuple[str, dict[str, str]]:
        """The address and query for a path. Path parameters in braces are filled from ``params``."""
        params = dict(params or {})
        if not path.startswith("/"):
            path = "/" + path

        def fill(m: "re.Match[str]") -> str:
            name = m.group(1)
            v = params.pop(name, None)
            if v is None or v == "":
                raise ValueError(f"{name} is required for this call.")
            return quote(_scalar(name, v), safe="")

        path = _PATH_PARAM.sub(fill, path)
        query = {k: _scalar(k, v) for k, v in _clean(params).items()}
        return self.base_url + path, query

    def _backoff(self, attempt: int, retry_after: Optional[str]) -> float:
        if retry_after is not None:
            try:
                return min(self.max_retry_delay, max(0.0, float(retry_after)))
            except ValueError:
                pass
        return float(min(self.max_retry_delay, self.retry_base_delay * (2 ** attempt) * (1 + random.random() / 4)))

    @staticmethod
    def _should_retry(e: APIError, idempotent: bool) -> bool:
        # retried: a minute's rate limit (any method: the call was refused before it ran) and, for calls safe to
        # repeat, server errors. Never: a day's quota, a bad request, a missing key or plan
        if isinstance(e, RateLimitError) and not isinstance(e, QuotaExceededError):
            return True
        return idempotent and isinstance(e, ServerError) and not isinstance(e, NotReadyError)

    @staticmethod
    def _body(http: httpx.Response) -> tuple[Any, dict[str, Any]]:
        try:
            body = http.json()
        except ValueError:
            body = None
        if not isinstance(body, dict) or "data" not in body:
            raise APIError(f"The API sent an answer the SDK could not read (HTTP {http.status_code}).", status=http.status_code,
                           code="bad_response", error={}, request_id=http.headers.get("x-request-id"), response=http)
        meta = body.get("meta")
        return body["data"], meta if isinstance(meta, dict) else {}


class Client(_Base):
    """The Harness Racing API client.

    >>> hr = Client("your-key")                       # or set HARNESS_RACING_API_KEY
    >>> for race in hr.results.yesterday(country="SE").items():
    ...     print(race["racecourse"]["name"], race["number"])

    Every endpoint hangs off one of the resources below; :meth:`get` reaches any path directly. Use it as a context
    manager, or call :meth:`close`, to free the connection.
    """

    def __init__(self, api_key: Optional[str] = None, *, base_url: str = BASE_URL, timeout: float = 30.0,
                 max_retries: int = 2, retry_base_delay: float = 0.5, max_retry_delay: float = 30.0,
                 user_agent: Optional[str] = None, http_client: Optional[httpx.Client] = None) -> None:
        super().__init__(api_key, base_url=base_url, timeout=timeout, max_retries=max_retries,
                         retry_base_delay=retry_base_delay, max_retry_delay=max_retry_delay, user_agent=user_agent)
        self._http = http_client or httpx.Client(timeout=timeout, follow_redirects=True)
        self._own_http = http_client is None
        self._sleep = time.sleep

        self.reference = res.Reference[Response](self)
        self.account = res.Account[Response](self)
        self.meetings = res.Meetings[Response](self)
        self.racecards = res.Racecards[Response](self)
        self.days = res.Days[Response](self)
        self.changes = res.SyncChanges(self)
        self.results = res.Results[Response](self)
        self.odds = res.Odds[Response](self)
        self.games = res.Games[Response](self)
        self.archive = res.SyncArchive(self)
        self.horses = res.Horses[Response](self)
        self.drivers = res.People[Response](self, "drivers")
        self.trainers = res.People[Response](self, "trainers")
        self.ratings = res.Ratings[Response](self)
        self.stats = res.Stats[Response](self)
        self.webhooks = res.Webhooks[Response](self)
        self.stream = res.SyncStream(self)

    def __enter__(self) -> "Client":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        if self._own_http:
            self._http.close()

    def get(self, path: str, params: Optional[Mapping[str, Any]] = None) -> Response:
        """Any GET path, with its query: ``hr.get("/v1/races/{id}", {"id": "hr_rc_1px"})``."""
        return self.request("GET", path, params)

    def request(self, method: str, path: str, params: Optional[Mapping[str, Any]] = None,
                json_body: Optional[Mapping[str, Any]] = None) -> Response:
        """One call: builds the address, sends the key, retries what is safe to retry, raises on an error answer."""
        url, query = self.build_url(path, params)
        http = self._send(method, url, query, json_body)
        data, meta = self._body(http)
        nxt = None
        if method == "GET":
            base = {k: v for k, v in (params or {}).items() if k != "page"}

            def nxt(cursor: str) -> Response:
                return self.request("GET", path, {**base, "cursor": cursor})
        return Response(data, meta, http, nxt)

    def download(self, path: str, params: Optional[Mapping[str, Any]] = None) -> httpx.Response:
        """A GET whose answer is a file, not JSON (the archive day files)."""
        url, query = self.build_url(path, params)
        return self._send("GET", url, query, None, accept="text/csv, application/x-ndjson, application/gzip, */*")

    def _send(self, method: str, url: str, query: Mapping[str, str], json_body: Optional[Mapping[str, Any]],
              accept: str = "application/json") -> httpx.Response:
        headers = self._headers(accept)
        content = None
        if json_body is not None:
            headers["Content-Type"] = "application/json"
            content = json.dumps(_clean(json_body))
        idempotent = method in _IDEMPOTENT
        attempt = 0
        while True:
            try:
                r = self._http.request(method, url, params=query, headers=headers, content=content, timeout=self.timeout)
            except httpx.TransportError as e:
                if not idempotent or attempt >= self.max_retries:
                    raise ConnectionError(f"Could not reach the Harness Racing API: {e}") from e
                self._sleep(self._backoff(attempt, None))
                attempt += 1
                continue
            self._last_rate_limit = RateLimit.from_headers(r.headers)
            if r.status_code < 400:
                return r
            err = error_from_response(r)
            if not self._should_retry(err, idempotent) or attempt >= self.max_retries:
                raise err
            self._sleep(self._backoff(attempt, r.headers.get("retry-after")))
            attempt += 1


class AsyncClient(_Base):
    """The Harness Racing API client for asyncio: the same resources and calls as :class:`Client`, awaited.

    >>> async with AsyncClient("your-key") as hr:
    ...     page = await hr.results.yesterday(country="SE")
    ...     async for race in page.items():
    ...         print(race["id"])
    """

    def __init__(self, api_key: Optional[str] = None, *, base_url: str = BASE_URL, timeout: float = 30.0,
                 max_retries: int = 2, retry_base_delay: float = 0.5, max_retry_delay: float = 30.0,
                 user_agent: Optional[str] = None, http_client: Optional[httpx.AsyncClient] = None) -> None:
        super().__init__(api_key, base_url=base_url, timeout=timeout, max_retries=max_retries,
                         retry_base_delay=retry_base_delay, max_retry_delay=max_retry_delay, user_agent=user_agent)
        self._http = http_client or httpx.AsyncClient(timeout=timeout, follow_redirects=True)
        self._own_http = http_client is None
        self._sleep = asyncio.sleep

        A = Awaitable[AsyncResponse]
        self.reference = res.Reference[A](self)
        self.account = res.Account[A](self)
        self.meetings = res.Meetings[A](self)
        self.racecards = res.Racecards[A](self)
        self.days = res.Days[A](self)
        self.changes = res.AsyncChanges(self)
        self.results = res.Results[A](self)
        self.odds = res.Odds[A](self)
        self.games = res.Games[A](self)
        self.archive = res.AsyncArchive(self)
        self.horses = res.Horses[A](self)
        self.drivers = res.People[A](self, "drivers")
        self.trainers = res.People[A](self, "trainers")
        self.ratings = res.Ratings[A](self)
        self.stats = res.Stats[A](self)
        self.webhooks = res.Webhooks[A](self)
        self.stream = res.AsyncStream(self)

    async def __aenter__(self) -> "AsyncClient":
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._own_http:
            await self._http.aclose()

    async def get(self, path: str, params: Optional[Mapping[str, Any]] = None) -> AsyncResponse:
        return await self.request("GET", path, params)

    async def request(self, method: str, path: str, params: Optional[Mapping[str, Any]] = None,
                      json_body: Optional[Mapping[str, Any]] = None) -> AsyncResponse:
        url, query = self.build_url(path, params)
        http = await self._send(method, url, query, json_body)
        data, meta = self._body(http)
        nxt = None
        if method == "GET":
            base = {k: v for k, v in (params or {}).items() if k != "page"}

            async def nxt(cursor: str) -> AsyncResponse:
                return await self.request("GET", path, {**base, "cursor": cursor})
        return AsyncResponse(data, meta, http, nxt)

    async def download(self, path: str, params: Optional[Mapping[str, Any]] = None) -> httpx.Response:
        url, query = self.build_url(path, params)
        return await self._send("GET", url, query, None, accept="text/csv, application/x-ndjson, application/gzip, */*")

    async def _send(self, method: str, url: str, query: Mapping[str, str], json_body: Optional[Mapping[str, Any]],
                    accept: str = "application/json") -> httpx.Response:
        headers = self._headers(accept)
        content = None
        if json_body is not None:
            headers["Content-Type"] = "application/json"
            content = json.dumps(_clean(json_body))
        idempotent = method in _IDEMPOTENT
        attempt = 0
        while True:
            try:
                r = await self._http.request(method, url, params=query, headers=headers, content=content, timeout=self.timeout)
            except httpx.TransportError as e:
                if not idempotent or attempt >= self.max_retries:
                    raise ConnectionError(f"Could not reach the Harness Racing API: {e}") from e
                await self._sleep(self._backoff(attempt, None))
                attempt += 1
                continue
            self._last_rate_limit = RateLimit.from_headers(r.headers)
            if r.status_code < 400:
                return r
            err = error_from_response(r)
            if not self._should_retry(err, idempotent) or attempt >= self.max_retries:
                raise err
            await self._sleep(self._backoff(attempt, r.headers.get("retry-after")))
            attempt += 1

