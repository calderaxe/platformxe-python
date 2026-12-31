# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-12-28  v1.32.0 (pending)  Created. The license check itself is test_fraud_license.py's, and that the async client
#                                sends the same is test_async_fraud.py's.
# =============================================================================

"""Staff access records: fraud.send_access."""

import json
from unittest.mock import MagicMock, patch

import httpx
import pytest

from platformxe import FraudLicenseError, PlatformXeAPIError, PlatformXeClient, PlatformXeError
from platformxe.tokens import token_key_id, tokenise

KEY = bytes((i * 37 + 11) % 256 for i in range(32))
HEAD = {"sourceId": "fds_1", "tokenKeyId": token_key_id(KEY)}
CHANGES = {**HEAD, "changes": [{
    "sourceChangeId": "IAM-20931", "change": "granted", "staff": tokenise("person", "EMP-0417", KEY), "system": "core-banking",
    "permission": "TRANSFER_APPROVE", "occurredAt": "2026-12-18T09:14:03Z", "approvers": [tokenise("person", "EMP-0022", KEY)],
    "expiresAt": "2027-01-01T00:00:00Z", "reasonCode": "LEAVE_COVER",
}]}
PAGE = {**HEAD, "list": {
    "system": "core-banking", "listId": "core-banking-2026-12", "asOf": "2026-12-01T00:00:00Z", "totalLines": 2,
    "lines": [{"staff": tokenise("person", "EMP-0022", KEY), "permission": "TRANSFER_APPROVE"}],
}}
STORED = {
    "accepted": 0, "duplicates": 0, "rejected": 1, "list": None, "dryRun": False,
    "issues": [{"list": "changes", "index": 0, "code": "TOO_OLD", "field": "occurredAt"}],
}
LICENSE = ("GET", "/api/v1/fraud/license")
ACCESS = ("POST", "/api/v1/fraud/access")


def _response(body, status=200, headers=None):
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status
    resp.is_success = status < 400
    resp.headers = {"content-type": "application/json", **(headers or {})}
    resp.json.return_value = body
    resp.text = json.dumps(body)
    resp.reason_phrase = ""
    return resp


def _ok(data):
    return _response({"success": True, "data": data})


def _refused(status, code, details=None, headers=None):
    error = {"code": code, "message": "x", **({"details": details} if details else {})}
    return _response({"success": False, "error": error}, status, headers)


def _position(*problems):
    return _ok({"licensee": {"organizationId": "org_1", "name": "x"}, "packs": [], "ready": not problems, "problems": list(problems)})


@pytest.fixture
def client():
    with PlatformXeClient(api_key="test", fraud_licensee="org_1", retries=2) as made, patch("platformxe.client.time.sleep"):
        yield made


def _connected(client):
    with patch.object(client._client, "request", return_value=_position()):
        client.fraud.connect()


def _calls(req):
    return [call.args for call in req.call_args_list]


def test_the_changes_are_posted_as_given_with_no_idempotency_key(client):
    _connected(client)
    with patch.object(client._client, "request", return_value=_ok(STORED)) as req:
        assert client.fraud.send_access(CHANGES) == STORED
    assert _calls(req) == [ACCESS]
    assert req.call_args.kwargs["json"] == CHANGES
    assert not [name for name in req.call_args.kwargs.get("headers") or {} if "idempotency" in name.lower()]


def test_a_page_of_a_list_answers_where_the_list_stands(client):
    answer = {"accepted": 1, "duplicates": 0, "rejected": 0, "issues": [], "dryRun": False,
              "list": {"state": "receiving", "received": 1, "totalLines": 2}}
    _connected(client)
    with patch.object(client._client, "request", return_value=_ok(answer)) as req:
        assert client.fraud.send_access(PAGE) == answer
    assert req.call_args.kwargs["json"] == PAGE


def test_each_attempt_waits_155_seconds_5_more_than_the_server_may_take(client):
    _connected(client)
    with patch.object(client._client, "request", side_effect=[httpx.ConnectError("down"), _ok(STORED)]) as req:
        client.fraud.send_access(PAGE)
    assert [call.kwargs["timeout"] for call in req.call_args_list] == [155.0, 155.0]


def test_the_license_is_checked_first_and_nothing_is_sent_when_it_is_refused(client):
    with patch.object(client._client, "request", return_value=_position("LICENSE_EXPIRED")) as req:
        with pytest.raises(FraudLicenseError) as err:
            client.fraud.send_access(CHANGES)
    assert err.value.code == "LICENSE_EXPIRED"
    assert _calls(req) == [LICENSE]


def test_a_license_refused_meanwhile_stops_the_retry(client):
    _connected(client)
    sends = []

    def request(method, path, **_kwargs):
        if (method, path) == LICENSE:
            return _position("LICENSE_REVOKED")
        sends.append(path)
        with pytest.raises(FraudLicenseError):
            client.fraud.connect()
        raise httpx.ConnectError("down")

    with patch.object(client._client, "request", side_effect=request):
        with pytest.raises(FraudLicenseError) as err:
            client.fraud.send_access(CHANGES)
    assert (err.value.code, len(sends)) == ("LICENSE_REVOKED", 1)


def test_busy_is_raised_at_once_with_the_seconds_to_wait(client):
    _connected(client)
    with patch.object(client._client, "request", return_value=_refused(409, "BUSY", headers={"Retry-After": "30"})) as req:
        with pytest.raises(PlatformXeAPIError) as err:
            client.fraud.send_access(PAGE)
    assert (err.value.status_code, err.value.code, err.value.retry_after, req.call_count) == (409, "BUSY", 30, 1)


def test_a_page_refused_for_its_lines_names_them_in_details(client):
    details = {"issues": [{"list": "lines", "index": 0, "code": "NOT_TOKENISED", "field": "staff"}]}
    _connected(client)
    with patch.object(client._client, "request", return_value=_refused(400, "BAD_REQUEST", details)) as req:
        with pytest.raises(PlatformXeAPIError) as err:
            client.fraud.send_access(PAGE)
    assert (err.value.details, req.call_count) == (details, 1)


@pytest.mark.parametrize("status, code", [(429, "RATE_LIMITED"), (500, "INTERNAL_ERROR"), (503, "SERVICE_UNAVAILABLE")])
def test_a_call_that_was_answered_is_not_sent_again(client, status, code):
    _connected(client)
    with patch.object(client._client, "request", return_value=_refused(status, code)) as req:
        with pytest.raises(PlatformXeAPIError) as err:
            client.fraud.send_access(CHANGES)
    assert (err.value.code, req.call_count) == (code, 1)


def test_a_lost_call_is_never_answered_as_a_result(client):
    # The client fails open by default: access that was never stored would look sent.
    _connected(client)
    with patch.object(client._client, "request", side_effect=httpx.ConnectError("down")) as req:
        with pytest.raises(PlatformXeError):
            client.fraud.send_access(CHANGES)
    assert req.call_count == 3
