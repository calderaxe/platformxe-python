# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
#
# CHANGELOG:
# 2026-12-27  v1.27.0 (pending)  platformxe#13: created. What media and streaming send, sync and async.
# =============================================================================

"""client.media and client.streaming: requests, answers and how often they are sent."""

import asyncio
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from platformxe import AsyncPlatformXeClient, PlatformXeAPIError, PlatformXeClient, PlatformXeError

URL = "https://v.test/a.mp4"
VIDEO = {"module": "properties", "entityId": "p1", "sourceUrl": URL}


@pytest.fixture(params=["sync", "async"])
def call(request):
    """Makes one call against ``answer`` (a response, or an exception): its result and the requests seen."""

    def made(space, method, *args, answer, **kwargs):
        seen = []

        def handle(req_method, path, **sent):
            seen.append((req_method, path, sent))
            if isinstance(answer, Exception):
                raise answer
            return answer

        if request.param == "sync":
            with PlatformXeClient(api_key="test") as client, patch.object(client._client, "request", side_effect=handle):
                return seen, getattr(getattr(client, space), method)(*args, **kwargs)

        async def run():
            async with AsyncPlatformXeClient(api_key="test") as client:
                with patch.object(client._client, "request", side_effect=handle):
                    return await getattr(getattr(client, space), method)(*args, **kwargs)

        return seen, asyncio.run(run())

    return made


def _data(data, status=200):
    return httpx.Response(status, json={"success": True, "data": data})


def _error(status, code, details=None):
    return httpx.Response(status, json={"success": False, "error": {"code": code, "message": "x", "details": details}})


@pytest.mark.parametrize("space, method, args, kwargs, path, body", [
    ("media", "probe", (URL,), {}, "/api/v1/media/probe", {"sourceUrl": URL}),
    ("media", "probe", (URL, "soft"), {}, "/api/v1/media/probe", {"sourceUrl": URL, "mode": "soft"}),
    ("media", "ingest", ("properties", "p1", URL), {}, "/api/v1/media/ingest", VIDEO),
    (
        "media", "ingest", ("properties", "p1", URL),
        {"caller_ref": "r1", "mime_type": "video/mp4", "submit_streaming": False}, "/api/v1/media/ingest",
        {**VIDEO, "callerRef": "r1", "mimeType": "video/mp4", "submitStreaming": False},
    ),
    ("streaming", "submit", ("properties", "p1", URL), {}, "/api/v1/streaming/video/submit", VIDEO),
    (
        "streaming", "submit", ("properties", "p1", URL), {"caller_ref": "r1"}, "/api/v1/streaming/video/submit",
        {**VIDEO, "callerRef": "r1"},
    ),
])
def test_a_post_sends_what_the_route_reads(call, space, method, args, kwargs, path, body):
    seen, answer = call(space, method, *args, answer=_data({"id": "x"}, 201), **kwargs)
    assert answer == {"id": "x"}
    assert seen == [("POST", path, {"json": body, "timeout": 65.0})]


@pytest.mark.parametrize("space, method, path", [
    ("media", "get_ingest", "/api/v1/media/ingest/a%2Fb"),
    ("streaming", "get_asset", "/api/v1/streaming/video/assets/a%2Fb"),
])
def test_a_read_quotes_its_id(call, space, method, path):
    seen, answer = call(space, method, "a/b", answer=_data({"id": "a/b"}))
    assert answer == {"id": "a/b"}
    assert [(m, p) for m, p, _ in seen] == [("GET", path)]
    with pytest.raises(ValueError):
        call(space, method, "", answer=_data({}))


def test_a_job_whose_source_was_refused_is_answered(call):
    job = {"id": "j1", "status": "probe_failed", "errorMessage": "x", "metadata": {"code": "SOURCE_NOT_VIDEO"}}
    assert call("media", "ingest", "properties", "p1", URL, answer=_data(job, 400))[1] == job


def test_a_refusal_raises_with_its_reason(call):
    with pytest.raises(PlatformXeAPIError) as err:
        call("media", "probe", URL, answer=_error(400, "PROBE_FAILED", {"reason": "SOURCE_TOO_SMALL"}))
    assert (err.value.code, err.value.details) == ("PROBE_FAILED", {"reason": "SOURCE_TOO_SMALL"})
    with pytest.raises(PlatformXeAPIError) as err:
        call("streaming", "submit", "properties", "p1", URL, answer=_error(400, "SOURCE_NOT_VIDEO"))
    assert err.value.code == "SOURCE_NOT_VIDEO"


@pytest.mark.parametrize("space, method, args, attempts", [
    ("media", "probe", (URL,), 3),  # makes nothing
    ("media", "ingest", ("properties", "p1", URL), 1),
    ("streaming", "submit", ("properties", "p1", URL), 1),
])
def test_no_answer_is_an_error_and_what_makes_something_is_sent_once(call, space, method, args, attempts):
    # fail_open is on by default.
    with patch("time.sleep"), patch("asyncio.sleep", AsyncMock()):
        with pytest.raises(PlatformXeError, match=f"after {attempts} attempts: slow"):
            call(space, method, *args, answer=httpx.ReadTimeout("slow"))
