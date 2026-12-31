# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-12-20  (1.29.0, pending)  Tenured and ephemeral registrations:
#   register sends expires_at as expiresAt (a string as given, a timezone-aware
#   datetime as ISO 8601; a naive one refused before any request), omits it
#   when not given (tenured); list sends lifetime; the answers' lifetime and
#   expiresAt pass through as answered.
# 2026-12-20  (1.29.0, pending)  Lifetime review: dry_run sends expires_at as
#   expiresAt exactly as register does, omits it when not given, and refuses a
#   naive datetime before any request.
# =============================================================================

"""Contract tests for custom event registration lifetimes."""

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import httpx
import pytest

from platformxe import CUSTOM_EVENT_LIFETIMES, PlatformXeAPIError, PlatformXeClient, __version__


def _ok(data, status=200):
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status
    resp.is_success = True
    resp.headers = {"content-type": "application/json"}
    body = {"success": True, "data": data}
    resp.json.return_value = body
    resp.text = json.dumps(body)
    resp.reason_phrase = "OK"
    return resp


SCHEMA = {"type": "object", "properties": {"id": {"type": "string"}}}
REGISTERED = {
    "id": "cer_1",
    "status": "draft",
    "lifetime": "ephemeral",
    "expiresAt": "2027-01-31T00:00:00.000Z",
}


def _register(client, **kwargs):
    with patch.object(client._client, "request", return_value=_ok(REGISTERED, 201)) as req:
        result = client.events.custom.register("promo", "flash", "1.0.0", SCHEMA, **kwargs)
    args, call = req.call_args
    assert args == ("POST", "/api/v1/events/custom")
    return result, call["json"]


def test_version_and_lifetimes():
    assert __version__ == "1.34.0"
    assert CUSTOM_EVENT_LIFETIMES == ("tenured", "ephemeral")


def test_register_without_expires_at_is_tenured_nothing_sent():
    client = PlatformXeClient(api_key="test")
    _, body = _register(client)
    assert "expiresAt" not in body
    _, body = _register(client, expires_at=None)
    assert "expiresAt" not in body
    client.close()


def test_register_sends_a_string_expires_at_as_given_and_returns_the_lifetime():
    client = PlatformXeClient(api_key="test")
    result, body = _register(client, expires_at="2027-01-31T01:00:00+01:00")
    assert body["expiresAt"] == "2027-01-31T01:00:00+01:00"
    assert result["lifetime"] == "ephemeral"
    assert result["expiresAt"] == "2027-01-31T00:00:00.000Z"
    client.close()


def test_register_sends_an_aware_datetime_in_iso_8601_with_its_offset():
    client = PlatformXeClient(api_key="test")
    _, body = _register(client, expires_at=datetime(2027, 1, 31, tzinfo=timezone.utc))
    assert body["expiresAt"] == "2027-01-31T00:00:00+00:00"
    lagos = timezone(timedelta(hours=1))
    _, body = _register(client, expires_at=datetime(2027, 1, 31, 1, 0, 0, 500000, tzinfo=lagos))
    assert body["expiresAt"] == "2027-01-31T01:00:00.500000+01:00"
    client.close()


def test_register_refuses_a_naive_datetime_or_another_type_before_any_request():
    client = PlatformXeClient(api_key="test")
    with patch.object(client._client, "request") as req:
        with pytest.raises(ValueError, match="timezone-aware"):
            client.events.custom.register("promo", "flash", "1.0.0", SCHEMA, expires_at=datetime(2027, 1, 31))
        with pytest.raises(TypeError):
            client.events.custom.register("promo", "flash", "1.0.0", SCHEMA, expires_at=1798675200)  # type: ignore[arg-type]
    req.assert_not_called()
    client.close()


def test_list_sends_lifetime_only_when_given():
    client = PlatformXeClient(api_key="test")
    page = {
        "events": [
            {"id": "cer_1", "status": "archived", "lifetime": "ephemeral", "expiresAt": "2026-11-01T00:00:00.000Z"},
        ],
        "pagination": {"limit": 100, "offset": 0, "total": 1, "hasMore": False},
    }
    with patch.object(client._client, "request", return_value=_ok(page)) as req:
        result = client.events.custom.list(status="archived", lifetime="ephemeral")
    args, call = req.call_args
    assert args == ("GET", "/api/v1/events/custom")
    assert call["params"] == {"status": "archived", "lifetime": "ephemeral"}
    assert result["events"][0]["lifetime"] == "ephemeral"
    with patch.object(client._client, "request", return_value=_ok(page)) as req:
        client.events.custom.list()
    assert req.call_args[1]["params"] == {}
    client.close()


def test_get_passes_the_lifetime_fields_through():
    client = PlatformXeClient(api_key="test")
    row = {"id": "cer_1", "status": "published", "lifetime": "tenured", "expiresAt": None, "archivedAt": None}
    with patch.object(client._client, "request", return_value=_ok(row)) as req:
        result = client.events.custom.get("cer_1")
    assert req.call_args[0] == ("GET", "/api/v1/events/custom/cer_1")
    assert result["lifetime"] == "tenured"
    assert result["expiresAt"] is None
    client.close()


def _dry_run(client, **kwargs):
    report = {"valid": True, "schemaHash": "h", "semverBump": "initial"}
    with patch.object(client._client, "request", return_value=_ok(report)) as req:
        result = client.events.custom.dry_run("promo", "flash", "1.0.0", SCHEMA, **kwargs)
    args, call = req.call_args
    assert args == ("POST", "/api/v1/events/custom/dry-run")
    return result, call["json"]


def test_dry_run_sends_expires_at_as_register_does():
    client = PlatformXeClient(api_key="test")
    result, body = _dry_run(client, expires_at="2027-01-31T01:00:00+01:00")
    assert body["expiresAt"] == "2027-01-31T01:00:00+01:00"
    assert result["valid"] is True
    _, body = _dry_run(client, expires_at=datetime(2027, 1, 31, tzinfo=timezone.utc))
    assert body["expiresAt"] == "2027-01-31T00:00:00+00:00"
    # The same wire value register sends for the same input.
    _, registered = _register(client, expires_at=datetime(2027, 1, 31, tzinfo=timezone.utc))
    assert body["expiresAt"] == registered["expiresAt"]
    client.close()


def test_dry_run_without_expires_at_sends_nothing():
    client = PlatformXeClient(api_key="test")
    _, body = _dry_run(client)
    assert "expiresAt" not in body
    _, body = _dry_run(client, expires_at=None)
    assert "expiresAt" not in body
    client.close()


def test_dry_run_refuses_a_naive_datetime_before_any_request():
    client = PlatformXeClient(api_key="test")
    with patch.object(client._client, "request") as req:
        with pytest.raises(ValueError, match="timezone-aware"):
            client.events.custom.dry_run("promo", "flash", "1.0.0", SCHEMA, expires_at=datetime(2027, 1, 31))
    req.assert_not_called()
    client.close()


def test_stop_rules_is_sent_only_when_asked():
    client = PlatformXeClient(api_key="test")
    _, body = _register(client)
    assert "stopRules" not in body
    _, body = _register(client, stop_rules=True)
    assert body["stopRules"] is True
    _, body = _dry_run(client)
    assert "stopRules" not in body and "status" not in body
    _, body = _dry_run(client, status="published", stop_rules=True)
    assert (body["status"], body["stopRules"]) == ("published", True)
    stopped = [{"id": "wt_1", "name": "Thank", "reason": "event_field_missing"}]
    with patch.object(client._client, "request", return_value=_ok({"id": "cer_1", "rulesStopped": stopped})) as req:
        assert client.events.custom.publish("cer_1", stop_rules=True)["rulesStopped"] == stopped
        client.events.custom.publish("cer_1")
    assert [call.kwargs["json"] for call in req.call_args_list] == [
        {"status": "published", "stopRules": True},
        {"status": "published"},
    ]
    client.close()


def test_a_refused_publish_names_the_rules_in_details():
    client = PlatformXeClient(api_key="test")
    rules = [{"id": "wt_1", "name": "Thank", "reason": "event_field_missing"}]
    refused = _ok(None, 409)
    refused.is_success = False
    refused.json.return_value = {
        "success": False,
        "error": {"code": "rules_would_stop", "message": "1 running rule", "details": {"rules": rules}},
    }
    with patch.object(client._client, "request", return_value=refused):
        with pytest.raises(PlatformXeAPIError) as caught:
            client.events.custom.publish("cer_1")
    assert (caught.value.code, caught.value.details) == ("rules_would_stop", {"rules": rules})
    client.close()
