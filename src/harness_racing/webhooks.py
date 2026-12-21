"""Webhook deliveries and stream events, and the check every delivery should pass.

Every delivery carries ``X-Signature: t=<unix time>,v1=<HMAC-SHA256 of "<t>.<raw body>" with your webhook's secret>``,
so a delivery that was not sent by the API, was changed on the way, or is being replayed later, is refused.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Any, Optional, Union

from ._errors import SignatureVerificationError

__all__ = ["Event", "verify", "is_valid", "sign", "signature_header", "SIGNATURE_HEADER"]

SIGNATURE_HEADER = "X-Signature"


@dataclass(frozen=True)
class Event:
    """One event, from the live stream or from a webhook delivery."""

    id: Optional[str]
    type: str
    data: Optional[dict[str, Any]]
    raw: str

    @property
    def is_heartbeat(self) -> bool:
        """A stream ping: it only moves the position on."""
        return self.type == "message" and self.raw == ""

    @classmethod
    def from_sse(cls, block: str) -> Optional["Event"]:
        """Reads one block of an event stream (the lines between two blank lines). ``None`` for a bare comment."""
        ev_id: Optional[str] = None
        ev_type = "message"
        data: list[str] = []
        for line in block.split("\n"):
            if not line or line.startswith(":"):
                continue
            field, _, value = line.partition(":")
            value = value[1:] if value.startswith(" ") else value
            if field == "id":
                ev_id = value
            elif field == "event":
                ev_type = value
            elif field == "data":
                data.append(value)
        if not data and ev_id is None:
            return None
        raw = "\n".join(data)
        try:
            parsed = json.loads(raw) if raw else None
        except ValueError:
            parsed = None
        return cls(ev_id, ev_type, parsed if isinstance(parsed, dict) else None, raw)

    @classmethod
    def from_webhook(cls, body: Union[str, bytes]) -> "Event":
        text = body.decode("utf-8") if isinstance(body, bytes) else body
        try:
            parsed = json.loads(text)
        except ValueError:
            parsed = None
        d = parsed if isinstance(parsed, dict) else None
        return cls(
            str(d["id"]) if d and d.get("id") is not None else None,
            str((d or {}).get("event") or (d or {}).get("type") or "message"),
            d,
            text,
        )


def sign(payload: Union[str, bytes], secret: str, timestamp: int) -> str:
    """The v1 signature of a body at a time: for tests of your own endpoint."""
    body = payload if isinstance(payload, bytes) else payload.encode("utf-8")
    return hmac.new(secret.encode("utf-8"), str(timestamp).encode("ascii") + b"." + body, hashlib.sha256).hexdigest()


def signature_header(payload: Union[str, bytes], secret: str, timestamp: Optional[int] = None) -> str:
    """A whole X-Signature header for a body: for tests of your own endpoint."""
    t = int(time.time()) if timestamp is None else timestamp
    return f"t={t},v1={sign(payload, secret, t)}"


def verify(payload: Union[str, bytes], header: str, secret: str, tolerance: int = 300, now: Optional[int] = None) -> Event:
    """Checks a delivery and returns it as an :class:`Event`.

    :param payload: the raw request body, exactly as received (``await request.body()``, ``request.get_data()``)
    :param header: the X-Signature header
    :param secret: the secret given when the webhook was made
    :param tolerance: seconds a delivery stays valid; 0 skips the time check
    :raises SignatureVerificationError: when it does not check out
    """
    t: Optional[int] = None
    sigs: list[str] = []
    for part in (header or "").split(","):
        k, _, v = part.strip().partition("=")
        if k == "t" and v.isdigit():
            t = int(v)
        elif k == "v1" and v:
            sigs.append(v.lower())
    if t is None or not sigs:
        raise SignatureVerificationError("The X-Signature header is missing its t= or v1= part.")
    expected = sign(payload, secret, t)
    if not any(hmac.compare_digest(expected, s) for s in sigs):
        raise SignatureVerificationError("The signature does not match this body and secret.")
    if tolerance > 0 and abs((int(time.time()) if now is None else now) - t) > tolerance:
        raise SignatureVerificationError(f"The delivery is older than {tolerance} seconds: refused as a possible replay.")
    return Event.from_webhook(payload)


def is_valid(payload: Union[str, bytes], header: str, secret: str, tolerance: int = 300) -> bool:
    """``True`` or ``False`` instead of an exception."""
    try:
        verify(payload, header, secret, tolerance)
        return True
    except SignatureVerificationError:
        return False
