# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-12-19  v1.20.0  Initial: the fraud license check.
# 2026-12-19  v1.20.0  Review: overlapping calls, copies, bad answers, a str for packs, the read-only licensee.
# 2026-12-20  v1.20.0  A send that waits goes by the newest read.
# 2026-12-22  v1.22.0 (pending)  fraud.license() returns ``pilots`` as sent (fraud pilot path).
# 2026-12-27  v1.27.0 (pending)  platformxe#135: a license refusal stops a send that waits to be sent again.

"""fraud.license, fraud.connect, and what ingest_events and event_catalog do before they send."""

import threading
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as NotYet  # the built-in one only from Python 3.11
from contextlib import contextmanager
from unittest.mock import patch

import httpx
import pytest

from platformxe import FraudLicenseError, PlatformXeAPIError, PlatformXeClient, PlatformXeError

LICENSE = ("GET", "/api/v1/fraud/license")
EVENTS = ("POST", "/api/v1/fraud/events")
CATALOG = ("GET", "/api/v1/fraud/event-catalog")
BODY = {"sourceId": "fds_1", "tokenKeyId": "k_133170fa", "events": []}
ANSWER = {"accepted": 0, "duplicates": 0, "rejected": 0, "issues": [], "dryRun": False}


def _pack(pack_id, covered, active):
    return {"id": pack_id, "kind": "pack", "covered": covered, "active": active, "pausedBy": None}


POSITION = {
    "licensee": {"organizationId": "org_bank", "name": "Example Bank"},
    "license": {
        "type": "standard", "edition": "ENTERPRISE", "state": "valid", "live": True, "daysLeft": 300,
        "expiresAt": "2027-10-14T10:00:00.000Z", "graceEndsAt": "2027-11-13T10:00:00.000Z",
    },
    "exemption": None, "detectionPackEnabled": True, "termsAccepted": True,
    "packs": [_pack("banking", True, True), _pack("insurance", False, False), _pack("utilities", True, False)],
    "ready": True, "problems": [], "pilots": [],
}


def _not_ready(*problems):
    return {"ready": False, "problems": list(problems)}


def _refusal(status, code):
    return httpx.Response(status, json={"success": False, "error": {"code": code, "message": "x"}})


class _Server:
    """Answers the license route with the position, and the two others with success or ``other``."""

    def __init__(self):
        self.position = {}
        self.other = None
        self.down = None
        self.calls = []
        self.options = []

    def request(self, method, path, **kwargs):
        self.calls.append((method, path))
        self.options.append(kwargs)
        if self.down is not None:
            raise self.down
        if (method, path) == LICENSE:
            return httpx.Response(200, json={"success": True, "data": {**POSITION, **self.position}})
        return self.other or httpx.Response(200, json={"success": True, "data": ANSWER})


@contextmanager
def _served(licensee="org_bank", **position):
    server = _Server()
    server.position = position
    with PlatformXeClient(api_key="test-key", fraud_licensee=licensee, retries=0) as client:
        with patch.object(client._client, "request", side_effect=server.request):
            yield client.fraud, server


def _code(call, *args, **kwargs):
    with pytest.raises(FraudLicenseError) as err:
        call(*args, **kwargs)
    return err.value.code


def test_license_gets_the_position_and_needs_no_licensee():
    with _served(licensee=None) as (fraud, server):
        assert fraud.license() == POSITION
    assert server.calls == [LICENSE]


def test_license_returns_the_pilots_as_sent():
    pilots = [{"plugin": "utilities", "endsOn": "2027-02-28"}, {"plugin": "insurance.health", "endsOn": "2027-03-31"}]
    with _served(licensee=None, pilots=pilots) as (fraud, _):
        assert fraud.license()["pilots"] == pilots


def test_the_check_is_sent_with_the_key():
    seen = []

    def answer(request):
        seen.append((request.method, request.url.path, request.headers["x-api-key"], request.content))
        return httpx.Response(200, json={"success": True, "data": POSITION})

    with PlatformXeClient(api_key="test-key", fraud_licensee="org_bank") as client:
        client._client._transport = httpx.MockTransport(answer)
        client.fraud.connect()
    assert seen == [("GET", "/api/v1/fraud/license", "test-key", b"")]


def test_connect_answers_the_position():
    with _served() as (fraud, _):
        assert fraud.connect() == POSITION
        assert fraud.connect(packs=["banking"]) == POSITION


@pytest.mark.parametrize("exemption", ["first_party", None])
def test_ready_with_no_license_connects(exemption):
    with _served(license=None, exemption=exemption) as (fraud, _):
        assert fraud.connect(accept_trial=False)["license"] is None


@pytest.mark.parametrize("licensee", [None, ""])
def test_no_licensee_is_refused_before_any_request(licensee):
    with _served(licensee=licensee) as (fraud, server):
        assert _code(fraud.connect) == "LICENSEE_NOT_SET"
        assert _code(fraud.ingest_events, BODY) == "LICENSEE_NOT_SET"
        assert _code(fraud.event_catalog) == "LICENSEE_NOT_SET"
    assert server.calls == []


@pytest.mark.parametrize("position", [{}, _not_ready("LICENSE_EXPIRED")])
def test_a_mismatch_never_names_the_other_organisation(position):
    with _served(licensee="org_other", **position) as (fraud, _):
        with pytest.raises(FraudLicenseError) as err:
            fraud.connect()
    assert err.value.code == "LICENSEE_MISMATCH"
    assert "org_bank" not in repr(vars(err.value)) + str(err.value)
    assert "Example Bank" not in repr(vars(err.value)) + str(err.value)


@pytest.mark.parametrize("problem, code", [
    ("LICENSE_EXPIRED", "LICENSE_EXPIRED"),
    ("LICENSE_REVOKED", "LICENSE_REVOKED"),
    ("LICENSE_REGISTRATION_CHANGED", "LICENSE_REGISTRATION_CHANGED"),
    ("LICENSE_REQUIRED", "LICENSE_REQUIRED"),
    ("DETECTION_PACK_REQUIRED", "NOT_READY"),
    ("FRAUD_TERMS_REQUIRED", "TERMS_NOT_ACCEPTED"),
    ("DEMO_ORGANIZATION", "NOT_READY"),
    ("DELETION_IN_PROGRESS", "NOT_READY"),
    ("NO_ACTIVE_PACK", "PACK_NOT_ACTIVE"),
    ("FROM_A_NEWER_SERVER", "NOT_READY"),
])
def test_each_problem_has_its_code_and_is_in_the_message(problem, code):
    with _served(**_not_ready(problem)) as (fraud, _):
        with pytest.raises(FraudLicenseError, match=problem) as err:
            fraud.connect()
    assert err.value.code == code
    assert isinstance(err.value, PlatformXeError) and not isinstance(err.value, PlatformXeAPIError)


def test_the_first_problem_gives_the_code_and_the_message_names_them_all():
    with _served(**_not_ready("LICENSE_EXPIRED", "FRAUD_TERMS_REQUIRED")) as (fraud, _):
        with pytest.raises(FraudLicenseError, match="LICENSE_EXPIRED, FRAUD_TERMS_REQUIRED") as err:
            fraud.connect(packs=["insurance"])
    assert err.value.code == "LICENSE_EXPIRED"


@pytest.mark.parametrize("position", [{"ready": False}, {"ready": None}, {"ready": "yes"}, {"problems": ["NEW"]}])
def test_not_ready_without_a_known_reason_is_refused(position):
    with _served(**position) as (fraud, _):
        assert _code(fraud.connect) == "NOT_READY"


def test_a_trial_is_taken_unless_it_is_refused():
    with _served(license={**POSITION["license"], "type": "trial"}) as (fraud, server):
        fraud.connect()
        assert _code(fraud.connect, accept_trial=False) == "LICENSE_TYPE_REFUSED"
        assert _code(fraud.ingest_events, BODY) == "LICENSE_TYPE_REFUSED"
    assert EVENTS not in server.calls


@pytest.mark.parametrize("packs, code", [
    (["insurance"], "PACK_NOT_COVERED"),
    (["banking", "insurance"], "PACK_NOT_COVERED"),
    (["no-such-pack"], "PACK_NOT_COVERED"),
    (["utilities"], "PACK_NOT_ACTIVE"),
])
def test_a_pack_asked_for_is_covered_and_active_for_later_sends_too(packs, code):
    with _served() as (fraud, server):
        with pytest.raises(FraudLicenseError, match=packs[-1]) as err:
            fraud.connect(packs=packs)
        assert err.value.code == code
        assert _code(fraud.ingest_events, BODY) == code
    assert EVENTS not in server.calls


def test_connect_asks_the_server_each_time_and_its_answer_is_used():
    with _served() as (fraud, server):
        fraud.connect()
        fraud.connect()
        fraud.ingest_events(BODY)
        fraud.event_catalog()
    assert server.calls == [LICENSE, LICENSE, EVENTS, CATALOG]


def test_the_first_call_connects():
    with _served() as (fraud, server):
        fraud.event_catalog()
        fraud.ingest_events(BODY)
    assert server.calls == [LICENSE, CATALOG, EVENTS]


def test_concurrent_first_calls_share_one_check():
    with _served() as (fraud, server):
        threads = 8
        answer, started, waiting = server.request, threading.Event(), threading.Barrier(threads + 1)

        def slow(method, path, **kwargs):
            if (method, path) == LICENSE:
                started.set()
                release.wait(10)
            return answer(method, path, **kwargs)

        release = threading.Event()

        def send():
            waiting.wait(10)
            return fraud.ingest_events(BODY)

        with patch.object(fraud._client._client, "request", side_effect=slow), ThreadPoolExecutor(threads) as pool:
            sends = [pool.submit(send) for _ in range(threads)]
            waiting.wait(10)
            assert started.wait(10)
            release.set()
            assert [s.result(10) for s in sends] == [ANSWER] * threads
    assert server.calls.count(LICENSE) == 1
    assert server.calls.count(EVENTS) == threads


def test_a_shared_check_that_fails_fails_for_all_that_wait():
    with _served() as (fraud, server):
        started, release = threading.Event(), threading.Event()

        def failing(method, path, **_):
            server.calls.append((method, path))
            started.set()
            release.wait(10)
            raise httpx.ConnectError("down")

        with patch.object(fraud._client._client, "request", side_effect=failing), ThreadPoolExecutor(2) as pool:
            first = pool.submit(fraud.ingest_events, BODY)
            assert started.wait(10)
            second = pool.submit(fraud.event_catalog)
            release.set()
            for call in (first, second):
                with pytest.raises(PlatformXeError, match="down"):
                    call.result(10)
    assert set(server.calls) == {LICENSE}


class _Held:
    """Each license read waits for its turn, in the order they were made; every other call succeeds."""

    def __init__(self, server):
        self.server = server
        self.arrived = threading.Semaphore(0)
        self.turns = []
        self.lock = threading.Lock()

    def request(self, method, path, **kwargs):
        if (method, path) != LICENSE:
            return self.server.request(method, path, **kwargs)
        turn = Future()
        with self.lock:
            self.server.calls.append((method, path))
            self.turns.append(turn)
        self.arrived.release()
        return httpx.Response(200, json={"success": True, "data": turn.result(10)})

    def wait(self):
        assert self.arrived.acquire(timeout=10)


def _outcome(call, *args, **kwargs):
    try:
        call(*args, **kwargs)
        return "ok"
    except FraudLicenseError as err:
        return err.code


TRIAL = {**POSITION, "license": {**POSITION["license"], "type": "trial"}}


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
@pytest.mark.parametrize("position, first, second, outcomes", [
    (POSITION, {"packs": ["insurance"]}, {"packs": ["banking"]}, ["PACK_NOT_COVERED", "ok"]),
    (POSITION, {"packs": ["banking"]}, {"packs": ["insurance"]}, ["ok", "PACK_NOT_COVERED"]),
    (TRIAL, {"accept_trial": False}, {}, ["LICENSE_TYPE_REFUSED", "ok"]),
    (TRIAL, {}, {"accept_trial": False}, ["ok", "LICENSE_TYPE_REFUSED"]),
])
def test_overlapping_connects_go_by_their_own_options_and_the_last_made_binds_the_sends(position, first, second, outcomes, order):
    with _served() as (fraud, server):
        server.position = position
        held = _Held(server)
        with patch.object(fraud._client._client, "request", side_effect=held.request), ThreadPoolExecutor(2) as pool:
            runs = []
            for options in (first, second):
                runs.append(pool.submit(_outcome, fraud.connect, **options))
                held.wait()
            for i in order:
                held.turns[i].set_result(position)
                runs[i].result(10)
            assert [r.result(10) for r in runs] == outcomes
        server.calls.clear()
        assert _outcome(fraud.ingest_events, BODY) == outcomes[1]
        # The last connect's answer is kept when it passed, whatever came of the other.
        assert server.calls == ([EVENTS] if outcomes[1] == "ok" else [LICENSE])


def test_connect_does_not_join_a_read_that_began_before_it():
    with _served() as (fraud, server):
        held = _Held(server)
        with patch.object(fraud._client._client, "request", side_effect=held.request), ThreadPoolExecutor(2) as pool:
            early = pool.submit(_outcome, fraud.ingest_events, BODY)
            held.wait()
            connecting = pool.submit(fraud.connect)
            held.wait()
            held.turns[1].set_result({**POSITION, "termsAccepted": False})
            assert connecting.result(10)["termsAccepted"] is False
            held.turns[0].set_result({**POSITION, **_not_ready("LICENSE_EXPIRED")})
            assert early.result(10) == "ok"
            # The older answer neither replaces nor ends the newer one.
            fraud.ingest_events(BODY)
    assert server.calls == [LICENSE, LICENSE, EVENTS, EVENTS]


EXPIRED = {**POSITION, **_not_ready("LICENSE_EXPIRED")}


@contextmanager
def _overlapping(sends):
    """``sends`` sends that wait on one read, and a connect made after them: both reads are held."""
    joined = threading.Semaphore(0)

    class Shared(Future):
        def result(self, timeout=None):
            joined.release()
            return super().result(timeout)

    def all_wait():
        for _ in range(sends - 1):
            assert joined.acquire(timeout=10)

    with _served() as (fraud, server), patch("platformxe.services.fraud_license.Future", Shared):
        held = _Held(server)
        with patch.object(fraud._client._client, "request", side_effect=held.request), ThreadPoolExecutor(sends + 2) as pool:
            waiting = [pool.submit(_outcome, fraud.ingest_events, BODY) for _ in range(sends)]
            held.wait()
            all_wait()
            connecting = pool.submit(_outcome, fraud.connect)
            held.wait()
            yield fraud, server, held, waiting, connecting, all_wait


@pytest.mark.parametrize("sends", [1, 3])
def test_sends_that_wait_while_a_connect_is_refused_ask_once_more_together_and_send_nothing(sends):
    with _overlapping(sends) as (_, server, held, waiting, connecting, all_wait):
        held.turns[1].set_result(EXPIRED)
        assert connecting.result(10) == "LICENSE_EXPIRED"
        held.turns[0].set_result(POSITION)
        held.wait()
        all_wait()
        held.turns[2].set_result(EXPIRED)
        assert [w.result(10) for w in waiting] == ["LICENSE_EXPIRED"] * sends
        assert server.calls == [LICENSE] * 3


def test_a_send_that_waits_goes_by_a_connect_that_is_still_under_way():
    with _overlapping(1) as (_, server, held, waiting, connecting, _all_wait):
        held.turns[0].set_result(POSITION)
        with pytest.raises(NotYet):
            waiting[0].result(0.1)
        held.turns[1].set_result(EXPIRED)
        assert [waiting[0].result(10), connecting.result(10)] == ["LICENSE_EXPIRED"] * 2
        assert server.calls == [LICENSE] * 2


@pytest.mark.parametrize("sends", [1, 3])
@pytest.mark.parametrize("older", [EXPIRED, None])
def test_a_send_that_waits_is_made_when_the_newer_connect_passed_whatever_came_of_the_older_read(older, sends):
    with _overlapping(sends) as (_, server, held, waiting, connecting, _all_wait):
        held.turns[1].set_result(POSITION)
        assert connecting.result(10) == "ok"
        held.turns[0].set_result(older)
        assert [w.result(10) for w in waiting] == ["ok"] * sends
        assert server.calls == [LICENSE] * 2 + [EVENTS] * sends


def test_a_read_that_a_refusal_by_the_server_overtook_is_not_gone_by_either():
    with _served() as (fraud, server):
        held = _Held(server)
        with patch.object(fraud._client._client, "request", side_effect=held.request), ThreadPoolExecutor(3) as pool:
            first = pool.submit(_outcome, fraud.connect)
            held.wait()
            held.turns[0].set_result(POSITION)
            assert first.result(10) == "ok"
            calling, refusal = threading.Event(), Future()

            def call(_before_retry):
                calling.set()
                raise refusal.result(10)

            refused = pool.submit(fraud._connection.send, call)
            assert calling.wait(10)
            fraud._connection._kept = None
            send = pool.submit(_outcome, fraud.ingest_events, BODY)
            held.wait()
            refusal.set_result(PlatformXeAPIError("LICENSE_REQUIRED", "x", 403))
            with pytest.raises(PlatformXeAPIError):
                refused.result(10)
            held.turns[1].set_result(POSITION)
            held.wait()
            held.turns[2].set_result(EXPIRED)
            assert send.result(10) == "LICENSE_EXPIRED"
    assert server.calls == [LICENSE] * 3


def test_connect_answers_a_copy():
    with _served() as (fraud, server):
        position = fraud.connect()
        position["ready"] = False
        position["license"]["type"] = "trial"
        position["packs"][0]["active"] = False
        position["problems"].append("LICENSE_EXPIRED")
        assert fraud.ingest_events(BODY) == ANSWER
    assert server.calls == [LICENSE, EVENTS]


@pytest.mark.parametrize("data", [None, {}, {**POSITION, "licensee": None}, {**POSITION, "licensee": {"organizationId": 7}}, "text"])
def test_a_bad_answer_is_the_ordinary_error_and_is_not_kept(data):
    calls = []

    def answer(method, path, **_):
        calls.append((method, path))
        return httpx.Response(200, json={"success": True, "data": data})

    with PlatformXeClient(api_key="test-key", fraud_licensee="org_bank") as client:
        with patch.object(client._client, "request", side_effect=answer):
            for call in (client.fraud.connect, lambda: client.fraud.ingest_events(BODY), client.fraud.license):
                with pytest.raises(PlatformXeError) as err:
                    call()
                assert not isinstance(err.value, FraudLicenseError)
    assert calls == [LICENSE] * 3


def test_packs_is_a_list_not_one_name():
    with _served() as (fraud, server):
        with pytest.raises(TypeError, match="packs must be a list"):
            fraud.connect(packs="banking")
        assert server.calls == []
        # It was never taken: the sends are bound by nothing.
        assert fraud.ingest_events(BODY) == ANSWER


def test_the_licensee_is_given_to_the_client_and_read_only():
    with _served() as (fraud, _):
        client = fraud._client
        assert client.fraud_licensee == "org_bank"
        with pytest.raises(AttributeError, match=r"PlatformXeClient\(fraud_licensee=\.\.\.\)"):
            client.fraud_licensee = "org_other"
        assert client.fraud_licensee == "org_bank"
    with _served(licensee=None) as (fraud, _):
        with pytest.raises(FraudLicenseError, match=r"PlatformXeClient\(fraud_licensee=\.\.\.\)"):
            fraud.connect()


def test_nothing_is_sent_after_a_refusal_and_the_next_call_asks_again():
    with _served(**_not_ready("LICENSE_EXPIRED")) as (fraud, server):
        assert _code(fraud.ingest_events, BODY) == "LICENSE_EXPIRED"
        assert _code(fraud.event_catalog) == "LICENSE_EXPIRED"
        assert server.calls == [LICENSE, LICENSE]
        server.position = {}
        assert fraud.ingest_events(BODY) == ANSWER


def test_a_refused_connect_ends_the_kept_answer():
    with _served() as (fraud, server):
        fraud.ingest_events(BODY)
        server.position = _not_ready("LICENSE_REVOKED")
        assert _code(fraud.connect) == "LICENSE_REVOKED"
        assert _code(fraud.ingest_events, BODY) == "LICENSE_REVOKED"
    assert server.calls.count(EVENTS) == 1


def test_the_answer_is_kept_for_10_minutes():
    with _served() as (fraud, server), patch("platformxe.services.fraud_license.time.monotonic") as now:
        now.return_value = 1000.0
        fraud.ingest_events(BODY)
        now.return_value = 1599.9
        fraud.ingest_events(BODY)
        assert server.calls.count(LICENSE) == 1
        now.return_value = 1600.0
        fraud.ingest_events(BODY)
    assert server.calls == [LICENSE, EVENTS, EVENTS, LICENSE, EVENTS]


@pytest.mark.parametrize("status, code, checks", [
    (403, "LICENSE_REQUIRED", 2), (409, "NO_ACTIVE_PACK", 2), (409, "TOKEN_KEY_MISMATCH", 1), (403, "FORBIDDEN", 1),
])
def test_a_refusal_by_the_server_is_raised_as_it_is_and_a_license_one_drops_the_answer(status, code, checks):
    with _served() as (fraud, server):
        server.other = _refusal(status, code)
        with pytest.raises(PlatformXeAPIError) as err:
            fraud.ingest_events(BODY)
        assert (err.value.status_code, err.value.code) == (status, code)
        server.other = None
        fraud.event_catalog()
    assert server.calls.count(LICENSE) == checks


def test_a_check_that_fails_raises_the_ordinary_error_and_sends_nothing():
    # The client fails open by default: a lost check must not look like an answer.
    with _served() as (fraud, server):
        server.down = httpx.ConnectError("down")
        for call in (fraud.license, fraud.connect, fraud.event_catalog, lambda: fraud.ingest_events(BODY)):
            with pytest.raises(PlatformXeError) as err:
                call()
            assert not isinstance(err.value, FraudLicenseError)
        assert set(server.calls) == {LICENSE}
        server.down = None
        assert fraud.ingest_events(BODY) == ANSWER


def test_the_methods_that_were_there_before_ask_for_no_license():
    with _served(licensee=None) as (fraud, server):
        fraud.terms.status()
    assert server.calls == [("GET", "/api/v1/fraud/terms/status")]


@contextmanager
def _retrying(meanwhile):
    """Every send gets no answer, and ``meanwhile(client, server)`` is done in the wait before the first re-send."""
    server = _Server()
    waits = []

    def request(method, path, **kwargs):
        answer = server.request(method, path, **kwargs)
        if (method, path) == EVENTS and server.lost:
            raise httpx.ConnectError("the first error" if server.calls.count(EVENTS) == 1 else "a later error")
        return answer

    server.lost = True
    with PlatformXeClient(api_key="test-key", fraud_licensee="org_bank", retries=2) as client:

        def wait(_seconds):
            waits.append(_seconds)
            if len(waits) == 1:
                meanwhile(client, server)

        with patch.object(client._client, "request", side_effect=request), patch("platformxe.client.time.sleep", wait):
            yield client.fraud, server


def _expire(client, server):
    server.position = _not_ready("LICENSE_EXPIRED")


def _connect_refused(client, server):
    _expire(client, server)
    assert _code(client.fraud.connect) == "LICENSE_EXPIRED"


def _another_send_refused_by_the_server(client, server):
    _expire(client, server)
    server.other = _refusal(403, "LICENSE_REQUIRED")
    with pytest.raises(PlatformXeAPIError):
        client.fraud.event_catalog()


def _another_send_refused_once_the_kept_answer_expired(client, server):
    _expire(client, server)
    position, _until = client.fraud._connection._kept
    client.fraud._connection._kept = (position, 0.0)
    assert _code(client.fraud.event_catalog) == "LICENSE_EXPIRED"


@pytest.mark.parametrize("meanwhile", [
    _connect_refused, _another_send_refused_by_the_server, _another_send_refused_once_the_kept_answer_expired,
])
def test_a_license_refusal_stops_a_send_that_waits_to_be_sent_again(meanwhile):
    with _retrying(meanwhile) as (fraud, server):
        assert _code(fraud.ingest_events, BODY) == "LICENSE_EXPIRED"
    assert server.calls.count(EVENTS) == 1


def test_a_connect_that_passed_meanwhile_lets_the_send_be_sent_again():
    def meanwhile(client, server):
        client.fraud.connect(packs=["banking"])
        server.lost = False

    with _retrying(meanwhile) as (fraud, server):
        assert fraud.ingest_events(BODY) == ANSWER
    # The connect's answer was gone by: no third check.
    assert server.calls == [LICENSE, EVENTS, LICENSE, EVENTS]


def test_with_no_refusal_meanwhile_the_send_is_sent_again_with_no_new_check():
    with _retrying(lambda client, server: None) as (fraud, server):
        with pytest.raises(PlatformXeError, match="after 3 attempts: a later error"):
            fraud.ingest_events(BODY)
    assert server.calls == [LICENSE, EVENTS, EVENTS, EVENTS]


def test_when_the_new_check_fails_the_send_ends_with_its_own_error():
    def meanwhile(client, server):
        _connect_refused(client, server)
        server.down = httpx.ConnectError("no license answer")

    with _retrying(meanwhile) as (fraud, server):
        with pytest.raises(PlatformXeError, match="after 1 attempts: the first error") as err:
            fraud.ingest_events(BODY)
        assert not isinstance(err.value, FraudLicenseError)
    assert server.calls.count(EVENTS) == 1
