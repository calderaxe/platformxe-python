# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-12-25  Initial: check sends actor only when given; update_policy sends isActive; list_change_logs sends the period.
# 2026-12-25  get_audit_logs sends its filters; export_audit its page.
# 2026-12-25  A federation push answers the API's list.
# 2026-12-25  The roles a member accepts, and the fraud push's paths.
# 2026-12-25  Every id in a path is quoted once.
# 2026-12-25  An empty filter is refused before anything is sent; a push is sent once.
# 2026-12-25  The fraud push: its idempotency key, its wait, and when it is sent again. The role push waits as long.

"""Permission checks, policy changes, the change log and a federation push, sync and async."""

import asyncio
import json
from unittest.mock import MagicMock, patch

import httpx
import pytest

from platformxe import AsyncPlatformXeClient, PlatformXeClient, PlatformXeError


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


@pytest.fixture(params=["sync", "async"])
def sent(request):
    """Runs one permissions call and answers the arguments of its HTTP request."""
    def run(call):
        if request.param == "sync":
            client = PlatformXeClient(api_key="k", base_url="https://x.test")
            with patch.object(client._client, "request", return_value=_ok({})) as req:
                call(client.permissions)
            return req.call_args
        client = AsyncPlatformXeClient(api_key="k", base_url="https://x.test")

        async def answer(*_args, **_kwargs):
            return _ok({})

        with patch.object(client._client, "request", side_effect=answer) as req:
            asyncio.run(call(client.permissions))
        return req.call_args
    return run


def test_check_sends_actor_only_when_given(sent):
    base = {"adminId": "a", "path": "docs", "action": "READ", "resource": None, "context": None}
    assert sent(lambda p: p.check("a", "docs", "READ")).kwargs["json"] == base
    assert sent(lambda p: p.check("a", "docs", "READ", actor={"suspended": True})).kwargs["json"] == {**base, "actor": {"suspended": True}}


def test_shadow_check_sends_the_same_attributes(sent):
    body = sent(lambda p: p.shadow_check("a", "docs", "READ", True, resource={"status": "x"}, actor={"b": 1})).kwargs["json"]
    assert (body["localDecision"], body["resource"], body["actor"]) == (True, {"status": "x"}, {"b": 1})
    assert "actor" not in sent(lambda p: p.shadow_check("a", "docs", "READ", True)).kwargs["json"]


def test_update_policy_sends_the_name_the_api_knows(sent):
    assert sent(lambda p: p.update_policy("pol_1", priority=2, is_active=False)).kwargs["json"] == {"priority": 2, "isActive": False}
    assert sent(lambda p: p.update_policy("pol_1", isActive=True)).kwargs["json"] == {"isActive": True}


def test_list_change_logs_sends_the_period(sent):
    params = sent(lambda p: p.list_change_logs(entity_type="role", from_date="2026-04-01", to_date="2026-04-02", limit=200)).kwargs["params"]
    assert params == {"entityType": "role", "from": "2026-04-01", "to": "2026-04-02", "limit": "200"}


def test_get_audit_logs_sends_its_filters(sent):
    params = sent(lambda p: p.get_audit_logs(admin_id="a", path="docs", action="READ", allowed=False, from_date="2026-04-01", to_date="2026-04-02", page=2, limit=200)).kwargs["params"]
    assert params == {
        "adminId": "a", "path": "docs", "action": "READ", "allowed": "false", "from": "2026-04-01", "to": "2026-04-02", "page": "2", "limit": "200",
    }
    assert sent(lambda p: p.get_audit_logs(allowed=True)).kwargs["params"] == {"allowed": "true"}


def test_export_audit_sends_its_page(sent):
    params = sent(lambda p: p.export_audit(from_date="2026-04-01", limit=500, offset=1000)).kwargs["params"]
    assert params == {"from": "2026-04-01", "limit": "500", "offset": "1000"}


def test_a_federation_push_answers_a_list():
    pushed = [{"adminId": "a", "targetOrgId": "org_b", "assignmentsCount": 1, "durationMs": 4}]
    client = PlatformXeClient(api_key="k", base_url="https://x.test")
    with patch.object(client._client, "request", return_value=_ok(pushed)) as req:
        assert client.permissions.push_federation_permissions("g1", ["a"]) == pushed
    assert req.call_args.kwargs["json"] == {"adminIds": ["a"], "targetOrgId": None}


@pytest.mark.parametrize("method, path, call", [
    ("GET", "resolve/{}", lambda p, i: p.resolve(i)),
    ("GET", "roles/{}", lambda p, i: p.get_role(i)),
    ("PATCH", "roles/{}", lambda p, i: p.update_role(i, name="x")),
    ("DELETE", "roles/{}", lambda p, i: p.delete_role(i)),
    ("GET", "roles/{}/capabilities", lambda p, i: p.get_role_capabilities(i)),
    ("PUT", "roles/{}/capabilities", lambda p, i: p.set_role_capabilities(i, [])),
    ("GET", "roles/{}/modules", lambda p, i: p.get_role_module_permissions(i)),
    ("PUT", "roles/{}/modules", lambda p, i: p.set_role_module_permissions(i, [])),
    ("GET", "overrides/{}", lambda p, i: p.list_overrides(i)),
    ("DELETE", "overrides/remove/{}", lambda p, i: p.delete_override(i)),
    ("GET", "assignments/{}", lambda p, i: p.get_assignment(i)),
    ("PUT", "assignments/{}", lambda p, i: p.set_assignment(i, "r")),
    ("DELETE", "assignments/{}", lambda p, i: p.delete_assignment(i)),
    ("PATCH", "policies/{}", lambda p, i: p.update_policy(i, priority=1)),
    ("DELETE", "policies/{}", lambda p, i: p.delete_policy(i)),
    ("GET", "federation/groups/{}", lambda p, i: p.get_federation_group(i)),
    ("DELETE", "federation/groups/{}", lambda p, i: p.delete_federation_group(i)),
    ("POST", "federation/groups/{}/members", lambda p, i: p.add_federation_member(i, "o", "LT")),
    ("POST", "federation/groups/{}/members/accept", lambda p, i: p.accept_federation_membership(i)),
    ("GET", "federation/groups/{}/members/accepted-roles", lambda p, i: p.get_federation_accepted_roles(i)),
    ("PUT", "federation/groups/{}/members/accepted-roles", lambda p, i: p.set_federation_accepted_roles(i, [])),
    ("DELETE", "federation/groups/{}/members", lambda p, i: p.remove_federation_member(i, "o&x=1")),
    ("POST", "federation/groups/{}/pull", lambda p, i: p.pull_federation_modules(i)),
    ("POST", "federation/groups/{}/push", lambda p, i: p.push_federation_permissions(i, [])),
    ("GET", "federation/groups/{}/status", lambda p, i: p.get_federation_status(i)),
])
def test_an_id_in_a_path_is_quoted_once(sent, method, path, call):
    request = sent(lambda p: call(p, "a/b?c#d%e"))
    assert request.args[0] == method
    assert request.args[1].endswith("/api/v1/permissions/" + path.format("a%2Fb%3Fc%23d%25e"))
    if method == "DELETE" and path.endswith("/members"):
        assert request.kwargs["params"] == {"organizationId": "o&x=1"}
    for bad in ("", ".."):
        with pytest.raises(ValueError):
            sent(lambda p: call(p, bad))


@pytest.mark.parametrize("call", [
    *[lambda p, n=n: p.list_relationships(**{n: ""}) for n in ("objectNamespace", "objectId", "relation", "subjectNamespace", "subjectId")],
    *[lambda p, n=n: p.get_audit_logs(**{n: ""}) for n in ("admin_id", "path", "action", "from_date", "to_date")],
    *[lambda p, n=n: p.list_change_logs(**{n: ""}) for n in ("entity_type", "entity_id", "changed_by", "from_date", "to_date")],
    lambda p: p.list_assignments(role_id=""),
    *[lambda p, n=n: p.export_audit(**{n: ""}) for n in ("from_date", "to_date")],
])
def test_an_empty_filter_is_refused_before_anything_is_sent(sent, call):
    with pytest.raises(ValueError, match="is empty"):
        sent(call)


def test_a_filter_left_out_or_none_is_not_sent(sent):
    assert sent(lambda p: p.list_relationships(subjectId=None, relation="read", limit=5)).kwargs["params"] == {"relation": "read", "limit": 5}
    assert sent(lambda p: p.get_audit_logs(admin_id=None)).kwargs["params"] == {}


def test_a_push_is_not_sent_again_after_a_timeout():
    client = PlatformXeClient(api_key="k", base_url="https://x.test", retries=2, fail_open=True)
    with patch.object(client._client, "request", side_effect=httpx.ReadTimeout("slow")) as req, pytest.raises(PlatformXeError):
        client.permissions.push_federation_permissions("grp", ["a"])
    assert req.call_count == 1
    other = AsyncPlatformXeClient(api_key="k", base_url="https://x.test", retries=2, fail_open=True)
    with patch.object(other._client, "request", side_effect=httpx.ReadTimeout("slow")) as req, pytest.raises(PlatformXeError):
        asyncio.run(other.permissions.push_federation_permissions("grp", ["a"]))
    assert req.call_count == 1


@pytest.mark.parametrize("wait, waited", [(10.0, 65.0), (120.0, 120.0), (None, None)])
def test_a_role_push_waits_at_least_65_seconds(wait, waited):
    client = PlatformXeClient(api_key="k", base_url="https://x.test", timeout=wait)
    with patch.object(client._client, "request", return_value=_ok([])) as req:
        client.permissions.push_federation_permissions("grp", ["a"])
    assert req.call_args.kwargs.get("timeout", client.timeout) == waited
    other = AsyncPlatformXeClient(api_key="k", base_url="https://x.test", timeout=wait)
    with patch.object(other._client, "request", return_value=_ok([])) as req:
        asyncio.run(other.permissions.push_federation_permissions("grp", ["a"]))
    assert req.call_args.kwargs.get("timeout", other.timeout) == waited


def test_the_roles_a_member_accepts_are_sent_as_given(sent):
    assert sent(lambda p: p.accept_federation_membership("g")).kwargs["json"] == {}
    assert sent(lambda p: p.accept_federation_membership("g", ["Editor"])).kwargs["json"] == {"acceptedRoles": ["Editor"]}
    assert sent(lambda p: p.accept_federation_membership("g", [])).kwargs["json"] == {"acceptedRoles": []}
    assert sent(lambda p: p.set_federation_accepted_roles("g", [])).kwargs["json"] == {"acceptedRoles": []}
    assert sent(lambda p: p.set_federation_accepted_roles("g", None)).kwargs["json"] == {"acceptedRoles": None}


def test_a_role_given_and_taken_away_is_sent_with_its_reason(sent):
    assert sent(lambda p: p.set_assignment("a", "r")).kwargs["json"] == {"roleId": "r"}
    assert sent(lambda p: p.set_assignment("a", "r", reason="new")).kwargs["json"] == {"roleId": "r", "reason": "new"}
    assert "json" not in sent(lambda p: p.delete_assignment("a")).kwargs
    assert sent(lambda p: p.delete_assignment("a", reason="left")).kwargs["json"] == {"reason": "left"}
    assert sent(lambda p: p.list_assignments(role_id="r", limit=5, offset=10)).kwargs["params"] == {"roleId": "r", "limit": "5", "offset": "10"}


@pytest.mark.parametrize("call", [
    lambda p: p.accept_federation_membership("grp"),
    lambda p: p.get_federation_accepted_roles("grp"),
    lambda p: p.set_federation_accepted_roles("grp", []),
    lambda p: p.set_assignment("a", "r"),
    lambda p: p.delete_assignment("a"),
])
def test_a_choice_or_a_role_that_was_not_sent_is_an_error(call):
    client = PlatformXeClient(api_key="k", base_url="https://x.test", retries=0)
    with patch.object(client._client, "request", side_effect=httpx.ReadTimeout("slow")), pytest.raises(PlatformXeError):
        call(client.permissions)
    other = AsyncPlatformXeClient(api_key="k", base_url="https://x.test", retries=0)
    with patch.object(other._client, "request", side_effect=httpx.ReadTimeout("slow")), pytest.raises(PlatformXeError):
        asyncio.run(call(other.permissions))


def test_the_fraud_push_quotes_its_group_id():
    client = PlatformXeClient(api_key="k", base_url="https://x.test")
    for call, name in ((client.fraud.federation.preview, "preview"), (client.fraud.federation.push, "push")):
        with patch.object(client._client, "request", return_value=_ok({})) as req:
            call("a/b")
        assert req.call_args.args[1].endswith(f"/api/v1/permissions/federation/groups/a%2Fb/fraud/{name}")
        with pytest.raises(ValueError):
            call("..")


@pytest.mark.parametrize("call, sends, key", [
    (lambda f: f.push("g"), 1, None),
    (lambda f: f.push("g", idempotency_key=""), 1, None),
    (lambda f: f.push("g", idempotency_key="k1"), 3, "k1"),
    (lambda f: f.push("g", "k1"), 3, "k1"),
    (lambda f: f.preview("g"), 3, None),
])
def test_a_lost_fraud_push_is_an_error_and_is_sent_again_only_with_a_key(call, sends, key):
    client = PlatformXeClient(api_key="k", base_url="https://x.test", retries=2, fail_open=True)
    with patch("time.sleep"), patch.object(client._client, "request", side_effect=httpx.ReadTimeout("slow")) as req, pytest.raises(PlatformXeError):
        call(client.fraud.federation)
    assert req.call_count == sends
    for sent_call in req.call_args_list:
        assert (sent_call.kwargs.get("headers") or {}).get("x-idempotency-key") == key
        assert sent_call.kwargs["timeout"] == 65.0


@pytest.mark.parametrize("wait", [120.0, None])
def test_a_longer_wait_of_the_client_is_kept(wait):
    client = PlatformXeClient(api_key="k", base_url="https://x.test", timeout=wait)
    for call in (client.fraud.federation.preview, client.fraud.federation.push):
        with patch.object(client._client, "request", return_value=_ok({})) as req:
            call("g")
        assert req.call_args.kwargs.get("timeout", client.timeout) == wait
