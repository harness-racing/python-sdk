from __future__ import annotations

import hashlib
import hmac

import pytest

from harness_racing import SignatureVerificationError, webhooks

SECRET = "whsec_test"
BODY = b'{"event":"result.final","id":"ev_1","data":{"race":"hr_rc_1"}}'


def test_a_good_delivery_verifies():
    t = 1_766_300_000
    ev = webhooks.verify(BODY, webhooks.signature_header(BODY, SECRET, t), SECRET, now=t + 10)
    assert ev.type == "result.final" and ev.id == "ev_1"
    assert ev.data and ev.data["data"]["race"] == "hr_rc_1"


def test_the_signature_matches_the_documented_recipe():
    assert webhooks.sign(BODY, SECRET, 100) == hmac.new(SECRET.encode(), b"100." + BODY, hashlib.sha256).hexdigest()


def test_a_changed_body_is_refused():
    h = webhooks.signature_header(BODY, SECRET)
    with pytest.raises(SignatureVerificationError):
        webhooks.verify(BODY.replace(b"hr_rc_1", b"hr_rc_2"), h, SECRET)


def test_an_old_delivery_is_refused():
    with pytest.raises(SignatureVerificationError):
        webhooks.verify(BODY, webhooks.signature_header(BODY, SECRET, 1000), SECRET, now=5000)


def test_a_malformed_header_is_refused():
    assert webhooks.is_valid(BODY, "nonsense", SECRET) is False
