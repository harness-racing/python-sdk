"""The official Python SDK for the Harness Racing API (https://harnessracingapi.com).

Trotting and pacing racecards, results, odds, pool games, horse ratings and statistics from 19 countries, with webhooks,
live streaming and whole-day archive files.

>>> from harness_racing import Client
>>> hr = Client("your-key")
>>> for race in hr.results.yesterday(country="SE").items():
...     print(race["racecourse"]["name"], race["number"], race["runners"][0]["horse"]["name"])
"""

from . import webhooks
from ._client import BASE_URL, AsyncClient, Client
from ._errors import (
    APIError,
    AuthenticationError,
    ConnectionError,
    HarnessRacingError,
    NotFoundError,
    NotReadyError,
    QuotaExceededError,
    RateLimitError,
    ServerError,
    SignatureVerificationError,
    UpgradeRequiredError,
    ValidationError,
)
from ._resources import COUNTRIES
from ._response import AsyncResponse, RateLimit, Response
from ._rows import runner_rows
from ._version import __version__
from .webhooks import Event

__all__ = [
    "Client",
    "AsyncClient",
    "Response",
    "AsyncResponse",
    "RateLimit",
    "Event",
    "runner_rows",
    "webhooks",
    "COUNTRIES",
    "BASE_URL",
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
    "__version__",
]
