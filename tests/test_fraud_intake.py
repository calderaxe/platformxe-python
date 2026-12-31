# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-12-19  v1.20.0  Initial: tokens (the shared vectors) and the two event intake routes, on a connected client. The
#                      license check is test_fraud_license.py's.
# 2026-12-27  v1.25.0  The shared vectors refuse placeholder BVNs and NINs; every 11-digit placeholder is refused, and the
#                      values one digit off are taken.

"""Fraud event intake: tokenise, token_key_id, fraud.ingest_events and fraud.event_catalog."""

import base64
import enum
import hashlib
import json
import traceback
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest

from platformxe import PlatformXeAPIError, PlatformXeClient, PlatformXeError
from platformxe._unicode_13 import ASSIGNED
from platformxe.tokens import TOKEN_TYPES, token_key_id, tokenise

VECTORS_FILE = Path(__file__).parent / "token-vectors.json"
# The same file, byte for byte, is in the PlatformXe server and in the TypeScript and Go SDKs. A token can never change
# once a customer has sent one, so neither can this file.
VECTORS_SHA256 = "de78338f6bf196fcb69c17da28ddbc5713593f2d746719f4297587ac32dce4d7"
VECTORS = json.loads(VECTORS_FILE.read_text(encoding="utf-8"))
KEY = bytes.fromhex(VECTORS["key"]["bytesHex"])


# ── Tokens ───────────────────────────────────────────────────────────────────


def test_the_vectors_file_is_the_shared_one():
    assert hashlib.sha256(VECTORS_FILE.read_bytes()).hexdigest() == VECTORS_SHA256
    assert (len(VECTORS["vectors"]), len(VECTORS["refused"])) == (203, 302)
    assert {v["type"] for v in VECTORS["vectors"]} == set(TOKEN_TYPES)


def test_every_vector_gives_its_token():
    for v in VECTORS["vectors"]:
        assert tokenise(v["type"], v["raw"], KEY) == v["token"], v
        assert tokenise(v["type"], v["normalised"], KEY) == v["token"], v
    assert token_key_id(KEY) == VECTORS["key"]["id"]


def test_every_refusal_is_refused():
    for v in VECTORS["refused"]:
        with pytest.raises(ValueError) as err:
            tokenise(v["type"], v["raw"], KEY)
        assert str(err.value) == f"this value cannot be tokenised as {v['type']}", v


@pytest.mark.parametrize("token_type", ["bvn", "nin"])
def test_every_placeholder_bvn_and_nin_is_refused(token_type):
    # One repeated digit, a run up with 0 after 9, a run down with 9 after 0: from every first digit.
    for start in range(10):
        for step in (0, 1, 9):
            digits = "".join(str((start + i * step) % 10) for i in range(11))
            with pytest.raises(ValueError):
                tokenise(token_type, digits, KEY)
            off = digits[:10] + str((int(digits[10]) + 5) % 10)
            assert tokenise(token_type, off, KEY).startswith("pxt1_"), off


@pytest.mark.parametrize("token_type", TOKEN_TYPES)
def test_text_that_is_not_unicode_is_refused(token_type):
    good = next(v["normalised"] for v in VECTORS["vectors"] if v["type"] == token_type)
    # Half of a surrogate pair, a pair written as two halves, and a byte that is not UTF-8 read with surrogateescape.
    for bad in ("\ud800", "\udfff", "\ud83d\ude00", b"\xff".decode("utf-8", "surrogateescape")):
        with pytest.raises(ValueError):
            tokenise(token_type, good[:1] + bad + good[1:], KEY)


def test_the_table_of_assigned_code_points_is_the_shared_one():
    # The server's helper and the TypeScript and Go SDKs hold their own copy of the table to the same digest.
    text = ",".join(f"{c:x}" for c in ASSIGNED)
    assert hashlib.sha256(text.encode()).hexdigest() == "fe4e6af99ff8a8d206003d38aa2678fda6ac8e31013b297bf0db36877c7d8dd7"


# New in Unicode 14, 15, 16 and 17, a letter with a lower case from 14, and one no version has assigned.
NOT_IN_13 = "\u1ac1\U00010efd\u0897\u1acf\ua7c0\u0378"


@pytest.mark.parametrize("token_type", TOKEN_TYPES)
def test_a_code_point_not_in_unicode_13_is_refused(token_type):
    good = next(v["normalised"] for v in VECTORS["vectors"] if v["type"] == token_type)
    for c in NOT_IN_13:
        with pytest.raises(ValueError, match=token_type):
            tokenise(token_type, good[:1] + c + good[1:], KEY)


# Cases the comparison of the three SDKs on generated values looked at, where the languages differ.
def test_where_languages_differ():
    # More than 30 combining marks in a row are put in order, and nothing is put between them.
    marks = "\u0301\u0323" * 40
    assert tokenise("person", "a" + marks, KEY) == tokenise("person", "a" + "\u0323" * 40 + "\u0301" * 40, KEY)
    # A mark after a letter that only composes stays after it.
    assert tokenise("person", "a\u09be\u0301\u0334", KEY) == tokenise("person", "a\u09be\u0334\u0301", KEY)
    assert tokenise("person", "a\u09be\u0301\u0334", KEY) != tokenise("person", "\u00e1\u09be\u0334", KEY)
    # U+10041 is not the letter A.
    assert tokenise("person", "\U00010041\u0301", KEY) != tokenise("person", "\u00c1", KEY)
    # The Kelvin sign is K to NFC, so this is the placeholder "unknown".
    with pytest.raises(ValueError):
        tokenise("person", "un\u212anown", KEY)
    # A capital I with a dot keeps its dot and its case.
    assert tokenise("email", "\u0130A@x.ng", KEY) == tokenise("email", "\u0130a@x.ng", KEY)
    assert tokenise("email", "\u0130a@x.ng", KEY) != tokenise("email", "ia@x.ng", KEY)
    # U+001C to U+001F and U+0085 are white space to Python, and control characters here.
    for c in "\x1c\x1d\x1e\x1f\x85":
        with pytest.raises(ValueError):
            tokenise("person", c + "Ada", KEY)
    # Only 0 to 9 are digits, and a line feed at the end is white space, not part of the number.
    with pytest.raises(ValueError):
        tokenise("bvn", "\uff12\uff12\uff11\uff12\uff13\uff14\uff15\uff16\uff17\uff18\uff19", KEY)
    assert tokenise("ip", "10.0.0.1\n", KEY) == tokenise("ip", "10.0.0.1", KEY)


def test_the_ipv6_grammar_is_our_own():
    # Parsers differ: Go 1.22 takes a group of five digits, and early releases of Python 3.9 take 010 in a dotted end.
    for a, b in (
        ("1:2:3:4:5:6:1.2.3.4", "1:2:3:4:5:6:102:304"),
        ("::2:3:4:5:6:7:8", "0:2:3:4:5:6:7:8"),
        ("1:2:3:4:5:6:7::", "1:2:3:4:5:6:7:0"),
        ("1::", "1:0:0:0:0:0:0:0"),
        ("AbCd::", "abcd:0000::"),
        ("::ffff:1.2.3.4", "1.2.3.4"),
    ):
        assert tokenise("ip", a, KEY) == tokenise("ip", b, KEY), (a, b)
    for bad in (
        "1:2:3:4::5:6:7:8", "1:2:3:4:5:6:7:8:9", "1:2:3:4:5:6:7", ":1:2:3:4:5:6:7", "1:2:3:4:5:6:7:", "1::2::3", ":::", "1.2.3.4::",
        "1:1.2.3.4:2::", "::1.2.3", "::1.2.3.04", "::1.2.3.256", "::00001", "00000::1", "12345::", "::g",
        "1:2:3:4:5:6:7:1.2.3.4", "1:2:3:4:5:6::1.2.3.4", "::1%0", "::+1", "::0x1", "::\uff11",
    ):
        with pytest.raises(ValueError):
            tokenise("ip", bad, KEY)


class _Type(str, enum.Enum):
    PHONE = "phone"


class _Text(str):
    """A str that says something else of itself."""

    def __str__(self):
        return "other"

    def __format__(self, spec):
        return "other"

    def strip(self, *args):
        return "other"


class _Unhashable(str):
    def __eq__(self, other):
        return str.__eq__(self, other)


def test_a_type_that_cannot_be_hashed_is_taken_or_refused_like_any_other_text():
    assert tokenise(_Unhashable("phone"), "08031234567", KEY) == tokenise("phone", "08031234567", KEY)
    with pytest.raises(ValueError, match="^unknown token type: use one of "):
        tokenise(_Unhashable("08031234567"), "phone", KEY)


def test_what_is_signed_is_the_text_itself_never_the_object():
    token = tokenise("phone", "08031234567", KEY)
    assert tokenise(_Type.PHONE, "08031234567", KEY) == token
    assert tokenise(_Text("phone"), _Text("08031234567"), KEY) == token
    assert tokenise("person", _Text("Ada"), KEY) == tokenise("person", "Ada", KEY)
    with pytest.raises(ValueError, match="^this value cannot be tokenised as phone$"):
        tokenise(_Type.PHONE, "1", KEY)
    with pytest.raises(TypeError, match="tokenise as phone must"):
        tokenise(_Type.PHONE, 1, KEY)


def test_a_key_is_bytes_of_at_least_32():
    for f in (token_key_id, lambda key: tokenise("person", "x1", key)):
        f(bytes([1]) * 32)
        f(bytearray([1]) * 32)
        with pytest.raises(ValueError, match="at least 32 bytes"):
            f(bytes([1]) * 31)
        for text in ("ab" * 32, None, [1] * 32):
            with pytest.raises(TypeError, match="bytes"):
                f(text)


def test_a_key_that_is_text_is_refused():
    # Any text is: decoded elsewhere, the same key would give other tokens.
    raw = bytes(range(200, 255)) + bytes(11)
    texts = [base64.b64encode(raw[:n]) for n in (32, 33, 36, 48, 66)]
    texts += [base64.urlsafe_b64encode(raw[:n]).rstrip(b"=") for n in (32, 64)]
    texts += [b"ab" * 32, b"AB" * 16, b"ab" * 32 + b"\n", b"0x" + b"ab" * 32, b"ab:" * 31 + b"ab", b"ab " * 32, b"correct horse battery staple and more", b" ~\t\r\n" * 7]
    for text in texts:
        for use in (token_key_id, lambda key: tokenise("person", "x1", key)):
            with pytest.raises(ValueError, match="is text"):
                use(text)
            with pytest.raises(ValueError, match="is text"):
                use(bytearray(text))
    # One byte that is not text makes it a key.
    for byte in (0x00, 0x08, 0x0B, 0x0C, 0x1F, 0x7F, 0x80, 0xFF):
        token_key_id(b"a" * 31 + bytes([byte]))


def test_no_error_holds_the_value_or_the_key():
    secret = "08031234567890123"
    key_text = "c0ffee" * 12
    calls = [
        lambda: tokenise("phone", secret, KEY),
        lambda: tokenise("ip", "1:2:" + secret, KEY),
        lambda: tokenise("person", secret + "\ud800", KEY),
        # The two arguments the wrong way round.
        lambda: tokenise(secret, "phone", KEY),
        lambda: tokenise("phone", int(secret), KEY),
        lambda: tokenise("phone", secret, secret.encode()),
        lambda: tokenise("phone", "08031234567", key_text),
        lambda: token_key_id(key_text.encode()),
    ]
    for call in calls:
        with pytest.raises((ValueError, TypeError)) as err:
            call()
        e = err.value
        assert e.__cause__ is None and e.__context__ is None and not vars(e)
        said = repr(e) + str(e.args) + "".join(traceback.format_exception_only(type(e), e))
        assert secret not in said and key_text not in said


def test_an_unknown_type_is_refused():
    for token_type in ("bank_account", "Phone", "", "__class__", None, ["phone"]):
        with pytest.raises(ValueError, match="unknown token type"):
            tokenise(token_type, "x1", KEY)


# ── The routes ───────────────────────────────────────────────────────────────


def _response(body, status=200):
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status
    resp.is_success = status < 400
    resp.headers = {"content-type": "application/json"}
    resp.json.return_value = body
    resp.text = json.dumps(body)
    resp.reason_phrase = ""
    return resp


BODY = {
    "sourceId": "fds_1",
    "tokenKeyId": VECTORS["key"]["id"],
    "events": [{
        "eventType": "bank.transfer", "sourceEventId": "TRX-1", "occurredAt": "2026-12-18T09:14:03Z", "amountMinor": 4500000, "currency": "NGN",
        "entityRefs": [{"role": "debtor", "entityType": "bank.account", "externalRef": VECTORS["vectors"][0]["token"]}],
    }],
}
ANSWER = {
    "accepted": 0, "duplicates": 0, "rejected": 1, "dryRun": False,
    "issues": [{"list": "events", "index": 0, "code": "OCCURRED_IN_FUTURE", "field": "occurredAt"}],
}


def _connected():
    client = PlatformXeClient(api_key="test", fraud_licensee="org_1")
    position = {"licensee": {"organizationId": "org_1", "name": "x"}, "packs": [], "ready": True, "problems": []}
    with patch.object(client._client, "request", return_value=_response({"success": True, "data": position})):
        client.fraud.connect()
    return client


def test_ingest_events_posts_the_body_as_given():
    with _connected() as client:
        with patch.object(client._client, "request", return_value=_response({"success": True, "data": ANSWER})) as req:
            result = client.fraud.ingest_events(BODY)
    assert req.call_args.args == ("POST", "/api/v1/fraud/events")
    assert req.call_args.kwargs["json"] == BODY
    assert req.call_args.kwargs["timeout"] == 65.0
    assert result == ANSWER
    assert result["issues"][0]["code"] == "OCCURRED_IN_FUTURE"


def test_ingest_events_raises_the_refusal_of_a_whole_call():
    refusal = {"success": False, "error": {"code": "TOKEN_KEY_MISMATCH", "message": "tokenKeyId is not the token key"}}
    with _connected() as client:
        with patch.object(client._client, "request", return_value=_response(refusal, 409)) as req:
            with pytest.raises(PlatformXeAPIError) as err:
                client.fraud.ingest_events(BODY)
    assert (err.value.code, err.value.status_code, req.call_count) == ("TOKEN_KEY_MISMATCH", 409, 1)


def test_a_lost_call_is_never_answered_as_a_result():
    # The client fails open by default: events that were never stored would look sent.
    with _connected() as client, patch("platformxe.client.time.sleep"):
        with patch.object(client._client, "request", side_effect=httpx.ConnectError("down")) as req:
            with pytest.raises(PlatformXeError):
                client.fraud.ingest_events(BODY)
            assert req.call_count == 3
            with pytest.raises(PlatformXeError):
                client.fraud.event_catalog()


def test_event_catalog_gets_the_catalogue():
    catalog = {"packs": ["banking"], "addons": [], "entities": [{"type": "bank.account", "ref": "account", "fields": []}], "events": []}
    with _connected() as client:
        with patch.object(client._client, "request", return_value=_response({"success": True, "data": catalog})) as req:
            assert client.fraud.event_catalog() == catalog
    assert req.call_args.args == ("GET", "/api/v1/fraud/event-catalog")
