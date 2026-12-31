# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-12-27  v1.27.0 (pending)  platformxe#140: created.
# =============================================================================

"""client.fraud of the async client: the same methods as the sync one, and its license check."""

import asyncio
import inspect
from contextlib import asynccontextmanager
from unittest.mock import patch

import httpx
import pytest

from platformxe import AsyncPlatformXeClient, FraudLicenseError, PlatformXeAPIError, PlatformXeClient, PlatformXeError

LICENSE = ("GET", "/api/v1/fraud/license")
EVENTS = ("POST", "/api/v1/fraud/events")
CATALOG = ("GET", "/api/v1/fraud/event-catalog")
BODY = {"sourceId": "fds_1", "tokenKeyId": "k_133170fa", "events": []}
ANSWER = {"accepted": 0, "duplicates": 0, "rejected": 0, "issues": [], "dryRun": False}
POSITION = {
    "licensee": {"organizationId": "org_bank", "name": "Example Bank"},
    "license": {"type": "standard", "state": "valid", "live": True},
    "packs": [
        {"id": "banking", "covered": True, "active": True},
        {"id": "insurance", "covered": False, "active": False},
    ],
    "ready": True, "problems": [],
}
EXPIRED = {**POSITION, "ready": False, "problems": ["LICENSE_EXPIRED"]}

SPACES = ("", "terms", "federation", "cases", "rules", "lists", "devices")


def _methods(service):
    return {name: m for name, m in inspect.getmembers(service, inspect.ismethod) if not name.startswith("_")}


@pytest.mark.asyncio
@pytest.mark.parametrize("space", SPACES)
async def test_every_method_of_the_sync_client_is_there_with_its_signature(space):
    with PlatformXeClient(api_key="test") as sync:
        async with AsyncPlatformXeClient(api_key="test") as client:
            theirs = _methods(getattr(sync.fraud, space) if space else sync.fraud)
            ours = _methods(getattr(client.fraud, space) if space else client.fraud)
    assert theirs
    assert {n: inspect.signature(m) for n, m in ours.items()} == {n: inspect.signature(m) for n, m in theirs.items()}
    assert all(inspect.iscoroutinefunction(m) for m in ours.values())


# A value for each required argument, by name.
GIVEN = {
    "body": BODY, "accepted_by": "a", "version": "1", "group_id": "g", "case_id": "c", "rule_id": "r", "target": "shadow",
    "list_id": "l", "entry_id": "e", "source": "s", "name": "n", "kind": "k", "decision_id": "d", "subject_id": "u",
    "subject_kind": "user", "action": "pay", "resource_kind": "payment",
}


@pytest.mark.asyncio
@pytest.mark.parametrize("space", SPACES)
async def test_every_method_sends_what_the_sync_one_sends(space):
    async def sent(client, name):
        """The requests of one call with a value for every argument."""
        seen = []

        def request(method, path, **kwargs):
            seen.append((method, path, kwargs))
            return httpx.Response(200, json={"success": True, "data": POSITION})

        method = getattr(getattr(client.fraud, space) if space else client.fraud, name)
        args = {}
        for p in inspect.signature(method).parameters.values():
            if p.kind is p.VAR_KEYWORD:
                args["extra"] = 1
            else:
                args[p.name] = GIVEN[p.name] if p.default is p.empty else True if isinstance(p.default, bool) else ["7"]
        if name == "connect":
            args = {"packs": ["banking"]}
        with patch.object(client._client, "request", side_effect=request):
            answer = method(**args)
            if inspect.isawaitable(answer):
                answer = await answer
        assert answer == POSITION
        return seen

    with PlatformXeClient(api_key="test", fraud_licensee="org_bank") as sync:
        async with AsyncPlatformXeClient(api_key="test", fraud_licensee="org_bank") as client:
            for name in _methods(getattr(sync.fraud, space) if space else sync.fraud):
                calls = await sent(client, name)
                assert calls and calls == await sent(sync, name), name


class _Server:
    """Answers the license route with ``position``. An exception as ``events`` or ``license`` is raised instead."""

    def __init__(self):
        self.position = POSITION
        self.license_error = None
        self.events_error = None
        self.catalog = None
        self.hold = None
        self.calls = []

    async def request(self, method, path, **_kwargs):
        self.calls.append((method, path))
        if (method, path) == LICENSE:
            position, error = self.position, self.license_error
            if self.hold is not None:
                await self.hold.wait()
            if error is not None:
                raise error
            return httpx.Response(200, json={"success": True, "data": position})
        if (method, path) == EVENTS and self.events_error is not None:
            raise self.events_error
        if (method, path) == CATALOG and self.catalog is not None:
            return self.catalog
        return httpx.Response(200, json={"success": True, "data": ANSWER})


@asynccontextmanager
async def _served(retries=0, licensee="org_bank"):
    server = _Server()
    async with AsyncPlatformXeClient(api_key="test", fraud_licensee=licensee, retries=retries) as client:
        with patch.object(client._client, "request", side_effect=server.request):
            yield client.fraud, server


async def _code(call):
    with pytest.raises(FraudLicenseError) as err:
        await call
    return err.value.code


async def _until(met):
    for _ in range(1000):
        if met():
            return
        await asyncio.sleep(0)
    raise AssertionError("never met")


@pytest.mark.asyncio
async def test_the_first_call_connects_and_the_answer_is_kept():
    async with _served() as (fraud, server):
        assert await fraud.ingest_events(BODY) == ANSWER
        await fraud.event_catalog()
        assert server.calls == [LICENSE, EVENTS, CATALOG]
        position = await fraud.connect(packs=["banking"])
        assert position == POSITION
        position["ready"] = False  # a copy
        await fraud.ingest_events(BODY)
    assert server.calls == [LICENSE, EVENTS, CATALOG, LICENSE, EVENTS]


@pytest.mark.asyncio
async def test_the_licensee_is_needed_and_read_only():
    async with _served(licensee=None) as (fraud, server):
        with pytest.raises(FraudLicenseError, match=r"for: AsyncPlatformXeClient\(fraud_licensee=\.\.\.\)") as err:
            await fraud.ingest_events(BODY)
        assert err.value.code == "LICENSEE_NOT_SET" and server.calls == []
    async with AsyncPlatformXeClient(api_key="test", fraud_licensee="org_bank") as client:
        assert client.fraud_licensee == "org_bank"
        with pytest.raises(AttributeError, match="AsyncPlatformXeClient"):
            client.fraud_licensee = "org_other"


@pytest.mark.asyncio
async def test_a_refusal_sends_nothing_and_binds_the_sends():
    async with _served() as (fraud, server):
        assert await _code(fraud.connect(packs=["insurance"])) == "PACK_NOT_COVERED"
        assert await _code(fraud.ingest_events(BODY)) == "PACK_NOT_COVERED"
        with pytest.raises(TypeError, match="packs must be a list"):
            await fraud.connect(packs="banking")
    assert server.calls == [LICENSE, LICENSE]


@pytest.mark.asyncio
@pytest.mark.parametrize("position, outcome", [(POSITION, ANSWER), (EXPIRED, "LICENSE_EXPIRED")])
async def test_sends_made_together_share_one_check(position, outcome):
    async def send():
        try:
            return await fraud.ingest_events(BODY)
        except FraudLicenseError as err:
            return err.code

    async with _served() as (fraud, server):
        server.position = position
        assert await asyncio.gather(*(send() for _ in range(5))) == [outcome] * 5
    assert server.calls.count(LICENSE) == 1


@pytest.mark.asyncio
async def test_a_cancelled_send_does_not_end_the_check_the_others_wait_for():
    async with _served() as (fraud, server):
        server.hold = asyncio.Event()
        first = asyncio.ensure_future(fraud.ingest_events(BODY))
        await _until(lambda: server.calls == [LICENSE])
        second = asyncio.ensure_future(fraud.ingest_events(BODY))
        await asyncio.sleep(0)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        server.hold.set()
        assert await second == ANSWER
    assert server.calls == [LICENSE, EVENTS]


@pytest.mark.asyncio
async def test_a_send_that_waits_goes_by_a_newer_connect():
    async with _served() as (fraud, server):
        older = server.hold = asyncio.Event()
        send = asyncio.ensure_future(fraud.ingest_events(BODY))
        await _until(lambda: server.calls == [LICENSE])
        server.hold, server.position = None, EXPIRED
        assert await _code(fraud.connect()) == "LICENSE_EXPIRED"
        older.set()
        assert await _code(send) == "LICENSE_EXPIRED"
    assert server.calls == [LICENSE] * 3


@pytest.mark.asyncio
async def test_a_check_that_fails_is_the_ordinary_error_and_is_not_kept():
    async with _served() as (fraud, server):
        server.license_error = httpx.ConnectError("down")
        for call in (fraud.license, fraud.connect, fraud.event_catalog, lambda: fraud.ingest_events(BODY)):
            with pytest.raises(PlatformXeError, match="down") as err:
                await call()
            assert not isinstance(err.value, FraudLicenseError)
        assert set(server.calls) == {LICENSE}
        server.license_error = None
        assert await fraud.ingest_events(BODY) == ANSWER


async def _connect_refused(fraud, server):
    server.position = EXPIRED
    assert await _code(fraud.connect()) == "LICENSE_EXPIRED"


async def _another_send_refused_by_the_server(fraud, server):
    server.position = EXPIRED
    server.catalog = httpx.Response(403, json={"success": False, "error": {"code": "LICENSE_REQUIRED", "message": "x"}})
    with pytest.raises(PlatformXeAPIError):
        await fraud.event_catalog()


async def _another_send_refused_once_the_kept_answer_expired(fraud, server):
    server.position = EXPIRED
    connection = fraud._sync._connection
    connection._kept = (connection._kept[0], 0.0)
    assert await _code(fraud.event_catalog()) == "LICENSE_EXPIRED"


async def _nothing(_fraud, _server):
    pass


@asynccontextmanager
async def _retrying(meanwhile):
    """Every event send gets no answer, and ``meanwhile`` is done in the wait before the first re-send."""
    waits = []

    async with _served(retries=2) as (fraud, server):
        server.events_error = httpx.ConnectError("the send's own error")
        real_sleep = asyncio.sleep

        async def wait(seconds, *_args):
            if seconds == 0:
                return await real_sleep(0)
            waits.append(seconds)
            if len(waits) == 1:
                await meanwhile(fraud, server)

        with patch("asyncio.sleep", wait):
            yield fraud, server


@pytest.mark.asyncio
@pytest.mark.parametrize("meanwhile", [
    _connect_refused, _another_send_refused_by_the_server, _another_send_refused_once_the_kept_answer_expired,
])
async def test_a_license_refusal_stops_a_send_that_waits_to_be_sent_again(meanwhile):
    async with _retrying(meanwhile) as (fraud, server):
        assert await _code(fraud.ingest_events(BODY)) == "LICENSE_EXPIRED"
    assert server.calls.count(EVENTS) == 1


@pytest.mark.asyncio
async def test_a_send_is_sent_again_with_no_new_check_when_nothing_was_refused():
    async with _retrying(_nothing) as (fraud, server):
        with pytest.raises(PlatformXeError, match="after 3 attempts: the send's own error"):
            await fraud.ingest_events(BODY)
    assert server.calls == [LICENSE, EVENTS, EVENTS, EVENTS]


@pytest.mark.asyncio
async def test_when_the_new_check_fails_the_send_ends_with_its_own_error():
    async def meanwhile(fraud, server):
        await _connect_refused(fraud, server)
        server.license_error = httpx.ConnectError("no license answer")

    async with _retrying(meanwhile) as (fraud, server):
        with pytest.raises(PlatformXeError, match="after 1 attempts: the send's own error") as err:
            await fraud.ingest_events(BODY)
        assert not isinstance(err.value, FraudLicenseError)
    assert server.calls.count(EVENTS) == 1
