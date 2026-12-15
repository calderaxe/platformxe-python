# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-12-12  (1.19.0, pending) Created (platformxe#44): pins the method, path
#   and body of every client.domains call, sync and async. add / register send
#   the provider the API requires; fromName only when given; ids are quoted.
# =============================================================================

"""Contract tests for the domains service."""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from platformxe import AsyncPlatformXeClient, PlatformXeClient


def _ok(data):
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = 200
    resp.is_success = True
    resp.headers = {"content-type": "application/json"}
    body = {"success": True, "data": data}
    resp.json.return_value = body
    resp.text = json.dumps(body)
    resp.reason_phrase = "OK"
    return resp


def _call(method, *args, **kwargs):
    client = PlatformXeClient(api_key="test")
    with patch.object(client._client, "request", return_value=_ok({"ok": True})) as mock_req:
        getattr(client.domains, method)(*args, **kwargs)
    client.close()
    return mock_req.call_args


def _acall(method, *args, **kwargs):
    async def run():
        client = AsyncPlatformXeClient(api_key="test")
        with patch.object(client._client, "request", new=AsyncMock(return_value=_ok({"ok": True}))) as mock_req:
            await getattr(client.domains, method)(*args, **kwargs)
        await client.close()
        return mock_req.call_args
    return asyncio.run(run())


class TestDomainsService:
    def test_add_sends_the_provider(self):
        args, kwargs = _call("add", "mail.example.com", "RESEND")
        assert args == ("POST", "/api/v1/domains")
        assert kwargs["json"] == {"domain": "mail.example.com", "provider": "RESEND"}

    def test_add_sends_from_name_only_when_given(self):
        _, kwargs = _call("add", "mail.example.com", "SENDGRID", from_name="Acme")
        assert kwargs["json"] == {"domain": "mail.example.com", "provider": "SENDGRID", "fromName": "Acme"}

    def test_register_is_add(self):
        args, kwargs = _call("register", domain="mail.example.com", provider="MAILGUN")
        assert args == ("POST", "/api/v1/domains")
        assert kwargs["json"] == {"domain": "mail.example.com", "provider": "MAILGUN"}

    def test_id_paths_are_quoted(self):
        assert _call("get", "dom 1/x")[0] == ("GET", "/api/v1/domains/dom%201%2Fx")
        assert _call("delete", "dom_1")[0] == ("DELETE", "/api/v1/domains/dom_1")
        assert _call("verify", "dom_1")[0] == ("POST", "/api/v1/domains/dom_1/verify")
        assert _call("list")[0] == ("GET", "/api/v1/domains")


class TestAsyncDomainsService:
    def test_add_and_register_send_the_provider(self):
        args, kwargs = _acall("add", "mail.example.com", "RESEND", from_name="Acme")
        assert args == ("POST", "/api/v1/domains")
        assert kwargs["json"] == {"domain": "mail.example.com", "provider": "RESEND", "fromName": "Acme"}
        _, kwargs = _acall("register", "mail.example.com", "RESEND")
        assert kwargs["json"] == {"domain": "mail.example.com", "provider": "RESEND"}

    def test_id_paths(self):
        assert _acall("get", "dom_1")[0] == ("GET", "/api/v1/domains/dom_1")
        assert _acall("verify", "dom_1")[0] == ("POST", "/api/v1/domains/dom_1/verify")
