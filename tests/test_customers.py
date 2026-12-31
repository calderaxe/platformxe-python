# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-12-30  (1.30.0, pending)  platformxe#37: a client's customers are kept apart.
# =============================================================================

"""customer_ref on the workflow methods and the emit, and customer_required on a registration."""

import inspect
import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from platformxe import AsyncPlatformXeClient, PlatformXeClient

_RULE = {"code": "a", "name": "A", "event": {"name": "acme.order.paid"}, "actions": [], "isActive": True}

# method, its arguments, the request it makes, its body
_CALLS = [
    ("list", (), ("GET", "/api/v1/workflows"), None),
    ("get", ("t1",), ("GET", "/api/v1/workflows/t1"), None),
    ("update", ("t1",), ("PATCH", "/api/v1/workflows/t1"), {}),
    ("delete", ("t1",), ("DELETE", "/api/v1/workflows/t1"), None),
    ("dry_run", ("t1", {"total": 1}), ("POST", "/api/v1/workflows/t1"), {"entityData": {"total": 1}}),
    ("list_history", ("t1",), ("GET", "/api/v1/workflows/t1/history"), None),
    ("list_executions", (), ("GET", "/api/v1/workflows/executions"), None),
    ("get_execution", ("r1",), ("GET", "/api/v1/workflows/executions/r1"), None),
    ("retry_execution", ("r1",), ("POST", "/api/v1/workflows/executions/r1/retry"), {}),
]


def _ok(data=None):
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = 200
    resp.is_success = True
    resp.headers = {"content-type": "application/json"}
    body = {"success": True, "data": data or {}}
    resp.json.return_value = body
    resp.text = json.dumps(body)
    resp.reason_phrase = "OK"
    return resp


@pytest.mark.parametrize("name,args,request_line,body", _CALLS)
def test_customer_ref_is_sent_when_given_and_an_empty_one_is_refused(name, args, request_line, body):
    client = PlatformXeClient(api_key="test")
    method = getattr(client.workflows, name)
    with patch.object(client._client, "request", return_value=_ok()) as req:
        method(*args, customer_ref="cus 1&a=b")
        assert req.call_args[0] == request_line
        assert req.call_args[1]["params"] == {"customerRef": "cus 1&a=b"}
        assert req.call_args[1].get("json") == body
        method(*args)
        assert not req.call_args[1].get("params")
        req.reset_mock()
        with pytest.raises(ValueError, match="customer_ref is empty"):
            method(*args, customer_ref="")
        req.assert_not_called()
    client.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("name,args,request_line,body", _CALLS)
async def test_async_customer_ref_makes_the_same_request(name, args, request_line, body):
    client = AsyncPlatformXeClient(api_key="test")
    method = getattr(client.workflows, name)
    with patch.object(client._client, "request", new=AsyncMock(return_value=_ok())) as req:
        await method(*args, customer_ref="cus_1")
        assert req.call_args[0] == request_line
        assert req.call_args[1]["params"] == {"customerRef": "cus_1"}
        assert req.call_args[1].get("json") == body
        req.reset_mock()
        with pytest.raises(ValueError):
            await method(*args, customer_ref="")
        req.assert_not_called()
    await client.close()


def test_the_other_filters_go_beside_it():
    client = PlatformXeClient(api_key="test")
    with patch.object(client._client, "request", return_value=_ok()) as req:
        client.workflows.list(page=2, code="thank", customer_ref="cus_1")
        assert req.call_args[1]["params"] == {"page": "2", "code": "thank", "customerRef": "cus_1"}
        client.workflows.list_executions(status="FAILED", limit=5, customer_ref="cus_1")
        assert req.call_args[1]["params"] == {"status": "FAILED", "limit": "5", "customerRef": "cus_1"}
        client.workflows.list_history("t1", cursor="3", customer_ref="cus_1")
        assert req.call_args[1]["params"] == {"cursor": "3", "customerRef": "cus_1"}
        with pytest.raises(ValueError, match="code is empty"):
            client.workflows.list(code="")
    client.close()


def test_a_trigger_for_one_customer_or_all_and_the_switch_between_all_and_none():
    client = PlatformXeClient(api_key="test")
    with patch.object(client._client, "request", return_value=_ok()) as req:
        client.workflows.create(name="Thank", customerRef="cus_1")
        assert req.call_args[1]["json"] == {"name": "Thank", "customerRef": "cus_1"}
        client.workflows.update("t1", allCustomers=False)
        assert req.call_args[1]["json"] == {"allCustomers": False}
    client.close()


def test_put_bundle_of_one_customer():
    client = PlatformXeClient(api_key="test")
    with patch.object(client._client, "request", return_value=_ok()) as req:
        client.workflows.put_bundle(1, [_RULE], customer_ref="cus_1")
        assert req.call_args[1]["json"] == {
            "contractVersion": 1, "revision": 1, "rules": [_RULE], "customerRef": "cus_1",
        }
        req.reset_mock()
        with pytest.raises(ValueError):
            client.workflows.put_bundle(1, [_RULE], customer_ref="")
        req.assert_not_called()
    client.close()


@pytest.mark.asyncio
async def test_async_put_bundle_of_one_customer():
    client = AsyncPlatformXeClient(api_key="test")
    with patch.object(client._client, "request", new=AsyncMock(return_value=_ok())) as req:
        await client.workflows.put_bundle(1, [_RULE], customer_ref="cus_1")
        assert req.call_args[1]["json"]["customerRef"] == "cus_1"
    await client.close()


def test_the_event_calls_send_what_was_given():
    client = PlatformXeClient(api_key="test")
    custom = client.events.custom
    with patch.object(client._client, "request", return_value=_ok()) as req:
        def sent():
            return req.call_args[1]["json"]

        for register in (custom.register, custom.dry_run):
            register("acme", "order.paid", "1.0.0", {}, customer_required=True)
            assert sent()["customerRequired"] is True
            register("acme", "order.paid", "1.0.0", {})
            assert "customerRequired" not in sent()
        for emit in (custom.emit, custom.dry_run_emit):
            emit("acme.order.paid", {}, customer_ref="cus_1")
            assert sent()["customerRef"] == "cus_1"
            # The API refuses it; left out, the emit would be of no customer.
            emit("acme.order.paid", {}, customer_ref="")
            assert sent()["customerRef"] == ""
            emit("acme.order.paid", {})
            assert "customerRef" not in sent()
    client.close()


def test_the_two_clients_take_the_same_arguments():
    sync, other = PlatformXeClient(api_key="test"), AsyncPlatformXeClient(api_key="test")
    for name in [call[0] for call in _CALLS] + ["put_bundle"]:
        ours = inspect.signature(getattr(sync.workflows, name)).parameters
        theirs = inspect.signature(getattr(other.workflows, name)).parameters
        assert list(ours) == list(theirs), name
    sync.close()
