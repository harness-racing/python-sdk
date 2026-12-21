"""Every exception the SDK raises extends :class:`HarnessRacingError`, so one ``except`` covers them all."""

from __future__ import annotations

from typing import Any, Mapping, Optional

import httpx

__all__ = [
    "HarnessRacingError",
    "ConnectionError",
    "APIError",
    "AuthenticationError",
    "UpgradeRequiredError",
    "NotFoundError",
    "ValidationError",
    "RateLimitError",
    "QuotaExceededError",
    "NotReadyError",
    "ServerError",
    "SignatureVerificationError",
]


class HarnessRacingError(Exception):
    """The base of every error the SDK raises."""


class ConnectionError(HarnessRacingError):  # noqa: A001 - our own, under harness_racing
    """No answer came back: DNS, TLS, a dropped connection or the timeout. Retried before it is raised."""


class APIError(HarnessRacingError):
    """The API answered with an error.

    Every error has the same shape: a machine ``code``, a ``message`` written for people, a link to the documentation,
    and sometimes more (the plan that opens an endpoint, the parameters an endpoint takes).
    """

    def __init__(self, message: str, *, status: int, code: str, error: Mapping[str, Any],
                 request_id: Optional[str], response: Optional[httpx.Response] = None) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.error = dict(error)
        self.request_id = request_id
        self.response = response

    @property
    def docs(self) -> Optional[str]:
        """The documentation page for this error."""
        d = self.error.get("docs")
        return str(d) if d else None

    def __repr__(self) -> str:
        return f"{type(self).__name__}(status={self.status}, code={self.code!r}, request_id={self.request_id!r})"


class AuthenticationError(APIError):
    """401: no key, or a key that is not (or no longer) valid. A free key takes a minute at https://harnessracingapi.com/account."""


class UpgradeRequiredError(APIError):
    """403: the endpoint, or the day asked for, is on a bigger plan than the key's."""

    @property
    def plan_needed(self) -> Optional[str]:
        p = self.error.get("plan_needed") or self.error.get("plan")
        return str(p) if p else None


class NotFoundError(APIError):
    """404: no race, horse, meeting or person with that id, or no such path."""


class ValidationError(APIError):
    """400 or 422: a parameter is missing, malformed or not one the endpoint takes."""

    @property
    def allowed(self) -> list[str]:
        """The parameters the endpoint takes, when the API names them."""
        return [str(x) for x in (self.error.get("allowed") or [])]


class RateLimitError(APIError):
    """429 rate_limited: too many calls this minute. Retried after Retry-After; raised when the retries run out."""

    @property
    def retry_after(self) -> Optional[float]:
        v = self.response.headers.get("retry-after") if self.response is not None else None
        try:
            return float(v) if v is not None else None
        except ValueError:
            return None


class QuotaExceededError(RateLimitError):
    """429 quota_exceeded: the day's calls are spent. Never retried: it resets at midnight UTC, or at once on a bigger plan."""

    @property
    def plan_needed(self) -> Optional[str]:
        p = self.error.get("plan_needed") or self.error.get("plan")
        return str(p) if p else None


class NotReadyError(APIError):
    """503 not_ready: a figure built nightly (ratings, statistics) is not built yet. Ask again later."""


class ServerError(APIError):
    """5xx: something went wrong on the API's side. Retried before it is raised."""


class SignatureVerificationError(HarnessRacingError):
    """A webhook delivery whose X-Signature does not match its body and your secret, or is too old to trust."""


def error_from_response(r: httpx.Response) -> APIError:
    """Maps an error answer to the most specific exception."""
    try:
        body = r.json()
    except ValueError:
        body = None
    err: Mapping[str, Any] = body.get("error", {}) if isinstance(body, dict) and isinstance(body.get("error"), dict) else {}
    code = str(err.get("code") or f"http_{r.status_code}")
    message = str(err.get("message") or f"The API answered HTTP {r.status_code}.")
    request_id = r.headers.get("x-request-id")
    if request_id:
        message += f" (request {request_id})"
    s = r.status_code
    if s == 401:
        cls: type[APIError] = AuthenticationError
    elif code == "upgrade_required" or s == 403:
        cls = UpgradeRequiredError
    elif s == 404:
        cls = NotFoundError
    elif code == "quota_exceeded":
        cls = QuotaExceededError
    elif s == 429:
        cls = RateLimitError
    elif s in (400, 422):
        cls = ValidationError
    elif code == "not_ready":
        cls = NotReadyError
    elif s >= 500:
        cls = ServerError
    else:
        cls = APIError
    return cls(message, status=s, code=code, error=err, request_id=request_id, response=r)
