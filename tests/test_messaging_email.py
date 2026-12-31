# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-11-11  (pending release) Created (Batch A closing fix, fix5 code review
#   M4, NO-DRIFT): send_email sends the required from (from_) and a replyTo
#   string or list, sync and async; the optional fields only when given.
# 2026-11-16  (pending release) W2 Task 5b (NO-DRIFT): the not-accepted answers
#   (429 EMAIL_RATE_LIMITED, 503 EMAIL_NOT_ACCEPTED /
#   EMAIL_PROVIDER_UNAVAILABLE) raise once with retry_after and are never
#   re-sent; a deduplicated send is returned as queued.
# 2026-12-20  (1.21.0, pending) platformxe#116/#118: no_queue is sent as noQueue
#   (email and template send, sync and async), and only when given.
# 2026-12-26  (1.26.0, pending) platformxe#58: a stored file attachment is sent as given.
# 2026-12-27  (1.27.0, pending) platformxe#58: such an email waits 65 s and is sent once.
# =============================================================================

"""Contract tests for messaging.send_email."""

import asyncio
import json
from contextlib import nullcontext
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from platformxe import AsyncPlatformXeClient, PlatformXeAPIError, PlatformXeClient, PlatformXeError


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


RESULT = {"messageId": "m1", "provider": "primary", "queued": False}


def _send(*args, **kwargs):
    client = PlatformXeClient(api_key="test")
    with patch.object(client._client, "request", return_value=_ok(RESULT)) as mock_req:
        result = client.messaging.send_email(*args, **kwargs)
    client.close()
    return mock_req.call_args, result


class TestSendEmail:
    def test_from_is_sent_and_reply_to_list_is_kept(self):
        (args, kwargs), result = _send(
            "jane@acme.ng", "Hi", "<p>Hi</p>",
            reply_to=["desk@app.ng", "Ops <ops@app.ng>"],
            from_="App <hello@app.ng>",
        )
        assert args == ("POST", "/api/v1/messaging/email/send")
        assert kwargs["json"] == {
            "from": "App <hello@app.ng>",
            "to": ["jane@acme.ng"],
            "subject": "Hi",
            "html": "<p>Hi</p>",
            "replyTo": ["desk@app.ng", "Ops <ops@app.ng>"],
        }
        assert result == RESULT

    def test_one_reply_to_string_and_the_optional_fields(self):
        (_, kwargs), _ = _send(
            ["a@acme.ng"], "S", "<p>h</p>", "desk@app.ng",
            from_="hello@app.ng", cc=["c@acme.ng"], bcc=["b@acme.ng"], text="h",
            caller_ref="order:1", template_id="tpl_1", variables={"name": "Ada"},
        )
        assert kwargs["json"] == {
            "from": "hello@app.ng",
            "to": ["a@acme.ng"],
            "subject": "S",
            "html": "<p>h</p>",
            "replyTo": "desk@app.ng",
            "cc": ["c@acme.ng"],
            "bcc": ["b@acme.ng"],
            "text": "h",
            "callerRef": "order:1",
            "templateId": "tpl_1",
            "variables": {"name": "Ada"},
        }

    def test_from_is_required(self):
        client = PlatformXeClient(api_key="test")
        with pytest.raises(TypeError):
            client.messaging.send_email("a@acme.ng", "S", "<p>h</p>")
        client.close()

    def test_async_sends_the_same_body(self):
        async def run():
            client = AsyncPlatformXeClient(api_key="test")
            with patch.object(client._client, "request", new=AsyncMock(return_value=_ok(RESULT))) as mock_req:
                await client.messaging.send_email(
                    "jane@acme.ng", "Hi", "<p>Hi</p>", reply_to=["desk@app.ng"], from_="hello@app.ng",
                )
            await client.close()
            return mock_req.call_args

        (args, kwargs) = asyncio.run(run())
        assert args == ("POST", "/api/v1/messaging/email/send")
        assert kwargs["json"]["from"] == "hello@app.ng"
        assert kwargs["json"]["replyTo"] == ["desk@app.ng"]


class TestNoQueue:
    """platformxe#116/#118: a secret-carrying email is sent with noQueue."""

    def test_a_stored_file_attachment_is_sent_as_given(self):
        attachments = [{"fileId": "f_1", "filename": "Offer.pdf"}, {"fileId": "f_2"}]
        (_, kwargs), _result = _send("jane@acme.ng", "Hi", "<p>Hi</p>", from_="hello@app.ng", attachments=attachments)
        assert kwargs["json"]["attachments"] == attachments

    def test_send_email_sends_no_queue_only_when_given(self):
        (_, kwargs), _ = _send("jane@acme.ng", "Hi", "<p>Hi</p>", from_="hello@app.ng", no_queue=True)
        assert kwargs["json"]["noQueue"] is True
        (_, kwargs), _ = _send("jane@acme.ng", "Hi", "<p>Hi</p>", from_="hello@app.ng")
        assert "noQueue" not in kwargs["json"]

    def test_template_send_sends_no_queue_sync_and_async(self):
        client = PlatformXeClient(api_key="test")
        with patch.object(client._client, "request", return_value=_ok({"send": RESULT})) as mock_req:
            client.templates.send("tpl_1", ["jane@acme.ng"], {"name": "Jane"}, no_queue=True)
            client.templates.send("tpl_1", ["jane@acme.ng"])
        client.close()
        first, second = mock_req.call_args_list
        assert first.args == ("POST", "/api/v1/templates/tpl_1/send")
        assert first.kwargs["json"] == {"to": ["jane@acme.ng"], "variables": {"name": "Jane"}, "noQueue": True}
        assert second.kwargs["json"] == {"to": ["jane@acme.ng"], "variables": {}}

        async def run():
            aclient = AsyncPlatformXeClient(api_key="test")
            with patch.object(aclient._client, "request", new=AsyncMock(return_value=_ok({"send": RESULT}))) as amock:
                await aclient.messaging.send_email("jane@acme.ng", "Hi", "<p>Hi</p>", from_="hello@app.ng", no_queue=True)
                await aclient.templates.send("tpl_1", ["jane@acme.ng"], no_queue=True)
            await aclient.close()
            return amock.call_args_list

        email_call, template_call = asyncio.run(run())
        assert email_call.kwargs["json"]["noQueue"] is True
        assert template_call.kwargs["json"]["noQueue"] is True


def _error(status, code, retry_after=None, content_type="application/json"):
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status
    resp.is_success = False
    resp.headers = {"content-type": content_type}
    if retry_after is not None:
        resp.headers["retry-after"] = str(retry_after)
    body = {"success": False, "error": {"code": code, "message": "not accepted"}}
    resp.json.return_value = body
    resp.text = json.dumps(body) if content_type == "application/json" else "upstream unavailable"
    resp.reason_phrase = "Service Unavailable"
    return resp


class TestSendEmailNotAccepted:
    """W2 Task 5b (NO-DRIFT): the not-accepted answers carry Retry-After and are never re-sent."""

    @pytest.mark.parametrize(
        "status,code,retry_after",
        [
            (429, "EMAIL_RATE_LIMITED", 2710),
            (503, "EMAIL_NOT_ACCEPTED", 60),
            (503, "EMAIL_PROVIDER_UNAVAILABLE", 300),
        ],
    )
    def test_raised_once_with_retry_after_and_no_sleep(self, status, code, retry_after):
        client = PlatformXeClient(api_key="test", retries=2, fail_open=True)
        with patch.object(client._client, "request", return_value=_error(status, code, retry_after)) as mock_req, \
                patch("platformxe.client.time.sleep") as sleep:
            with pytest.raises(PlatformXeAPIError) as raised:
                client.messaging.send_email("jane@acme.ng", "Hi", "<p>Hi</p>", from_="hello@app.ng")
        client.close()
        assert raised.value.code == code
        assert raised.value.status_code == status
        assert raised.value.retry_after == retry_after
        # One request: the client never re-sends it (and so never sooner than Retry-After).
        assert mock_req.call_count == 1
        sleep.assert_not_called()

    def test_a_gateway_error_that_is_not_json_carries_retry_after_too(self):
        client = PlatformXeClient(api_key="test", retries=2)
        with patch.object(
            client._client, "request", return_value=_error(503, "X", 120, content_type="text/plain"),
        ) as mock_req:
            with pytest.raises(PlatformXeAPIError) as raised:
                client.messaging.send_email("jane@acme.ng", "Hi", "<p>Hi</p>", from_="hello@app.ng")
        client.close()
        assert raised.value.code == "HTTP_503"
        assert raised.value.retry_after == 120
        assert mock_req.call_count == 1

    def test_a_deduplicated_send_is_returned_as_queued(self):
        client = PlatformXeClient(api_key="test")
        answer = {"provider": "none", "queued": True, "deduplicated": True}
        with patch.object(client._client, "request", return_value=_ok(answer)):
            result = client.messaging.send_email("jane@acme.ng", "Hi", "<p>Hi</p>", from_="hello@app.ng")
        client.close()
        assert result == answer

    def test_async_raises_once_with_retry_after(self):
        async def run():
            client = AsyncPlatformXeClient(api_key="test", retries=2)
            mock_req = AsyncMock(return_value=_error(429, "EMAIL_RATE_LIMITED", 86000))
            with patch.object(client._client, "request", new=mock_req):
                with pytest.raises(PlatformXeAPIError) as raised:
                    await client.messaging.send_email("jane@acme.ng", "Hi", "<p>Hi</p>", from_="hello@app.ng")
            await client.close()
            return raised.value, mock_req.call_count

        error, calls = asyncio.run(run())
        assert error.code == "EMAIL_RATE_LIMITED"
        assert error.retry_after == 86000
        assert calls == 1


STORED = [{"filename": "a.txt", "content": "YQ=="}, {"fileId": "f_1"}]
INLINE = [{"filename": "a.txt", "content": "YQ=="}]


@pytest.mark.parametrize("attachments, client_timeout, attempts, waits", [
    (STORED, 10.0, 1, 65.0),
    (STORED, 90.0, 1, None),  # the client's own is longer
    (INLINE, 10.0, 3, None),
    (None, 10.0, 3, None),
])
def test_an_email_with_a_stored_file_waits_longer_and_is_sent_once(attachments, client_timeout, attempts, waits):
    args = {"attachments": attachments, "from_": "hello@app.ng"}
    # fail_open is on: only the email with a stored file raises.
    raised = pytest.raises(PlatformXeError, match="after 1 attempts") if attempts == 1 else nullcontext()

    async def send_async():
        async with AsyncPlatformXeClient(api_key="test", timeout=client_timeout) as client:
            with patch.object(client._client, "request", AsyncMock(side_effect=httpx.ReadTimeout("slow"))) as request, raised:
                await client.messaging.send_email("jane@acme.ng", "Hi", "<p>Hi</p>", **args)
        return request

    with patch("time.sleep"), patch("asyncio.sleep", AsyncMock()):
        with PlatformXeClient(api_key="test", timeout=client_timeout) as client:
            with patch.object(client._client, "request", side_effect=httpx.ReadTimeout("slow")) as request, raised:
                client.messaging.send_email("jane@acme.ng", "Hi", "<p>Hi</p>", **args)
        for made in (request, asyncio.run(send_async())):
            assert made.call_count == attempts
            assert made.call_args.kwargs.get("timeout") == waits
