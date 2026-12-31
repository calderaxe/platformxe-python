# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-12-27  (1.27.0, pending)  platformxe#86: created.
# =============================================================================

"""What the storage media methods send, against the fields the routes read. Sync and async send the same."""

import base64
import inspect
import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from platformxe import AsyncPlatformXeClient, PlatformXeClient, PlatformXeError


def _ok(data):
    body = {"success": True, "data": data}
    resp = MagicMock(spec=httpx.Response)
    resp.status_code, resp.is_success, resp.reason_phrase = 200, True, "OK"
    resp.headers = {"content-type": "application/json"}
    resp.json.return_value, resp.text = body, json.dumps(body)
    return resp


@pytest.fixture(params=[PlatformXeClient, AsyncPlatformXeClient], ids=["sync", "async"])
def send(request):
    """Makes one storage call, and answers what it returned and the request it made."""

    async def go(method, *args, **kwargs):
        client = request.param(api_key="test")
        with patch.object(client._client, "request", return_value=_ok({"id": "f1"})) as sent:
            result = getattr(client.storage, method)(*args, **kwargs)
            if inspect.isawaitable(result):
                result = await result
        closed = client.close()
        if inspect.isawaitable(closed):
            await closed
        sent.assert_called_once()
        return result, sent.call_args.args, sent.call_args.kwargs

    return go


def _file(tmp_path, name, content=b"abc"):
    path = tmp_path / name
    path.write_bytes(content)
    return path


@pytest.mark.asyncio
async def test_upload_file(send, tmp_path):
    result, args, kwargs = await send(
        "upload_file", _file(tmp_path, "a.png"), module="properties", entity_id="p1", category="photo", metadata={"k": 1},
    )
    assert result == {"id": "f1"}
    assert args == ("POST", "/api/v1/storage/media/upload")
    assert kwargs["json"] == {
        "module": "properties", "entityId": "p1", "filename": "a.png", "mimeType": "image/png",
        "content": base64.b64encode(b"abc").decode(), "category": "photo", "metadata": {"k": 1},
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("name, given, sent_type", [
    ("a.HEIC", None, "image/heic"),
    ("a.webp", None, "image/webp"),
    ("a.docx", None, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ("a.xlsx", None, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("a.png", "image/x-own", "image/x-own"),
    ("a", None, "application/octet-stream"),
])
async def test_upload_file_type(send, tmp_path, name, given, sent_type):
    _, _, kwargs = await send("upload_file", _file(tmp_path, name), module="m", entity_id="e", content_type=given)
    assert kwargs["json"]["mimeType"] == sent_type


@pytest.mark.asyncio
async def test_batch_upload(send, tmp_path):
    _, args, kwargs = await send(
        "batch_upload", [_file(tmp_path, "a.png"), str(_file(tmp_path, "b.pdf", b"d"))], module="properties", entity_id="p1",
    )
    assert args == ("POST", "/api/v1/storage/media/upload/batch")
    assert kwargs["json"] == {"module": "properties", "entityId": "p1", "files": [
        {"filename": "a.png", "mimeType": "image/png", "content": base64.b64encode(b"abc").decode()},
        {"filename": "b.pdf", "mimeType": "application/pdf", "content": base64.b64encode(b"d").decode()},
    ]}


@pytest.mark.asyncio
async def test_sign_upload(send):
    _, args, kwargs = await send("sign_upload", "a.mp4", "video/mp4")
    assert args == ("POST", "/api/v1/storage/media/sign-upload")
    assert kwargs["json"] == {"filename": "a.mp4", "mimeType": "video/mp4"}
    _, _, kwargs = await send("sign_upload", "a.mp4", "video/mp4", module="properties", entity_id="p1")
    assert kwargs["json"] == {"filename": "a.mp4", "mimeType": "video/mp4", "module": "properties", "entityId": "p1"}


@pytest.mark.asyncio
async def test_register_url(send):
    _, args, kwargs = await send("register_url", "https://x.test/a.mp4", "a.mp4", 70000, "video/mp4")
    assert args == ("POST", "/api/v1/storage/media/register")
    required = {"url": "https://x.test/a.mp4", "originalFilename": "a.mp4", "fileSize": 70000, "mimeType": "video/mp4"}
    assert kwargs["json"] == required
    _, _, kwargs = await send(
        "register_url", "https://x.test/a.mp4", "a.mp4", 70000, "video/mp4", storage_path="t/a.mp4", module="properties",
        entity_id="p1", width=1920, height=1080, duration=12.5, format="mp4", source_probed=True,
    )
    assert kwargs["json"] == {
        **required, "storagePath": "t/a.mp4", "module": "properties", "entityId": "p1", "width": 1920, "height": 1080,
        "duration": 12.5, "format": "mp4", "sourceProbed": True,
    }


@pytest.mark.asyncio
async def test_list_files(send):
    _, args, kwargs = await send("list_files", "properties", "p1")
    assert args == ("GET", "/api/v1/storage/media/files")
    assert kwargs["params"] == {"module": "properties", "entityId": "p1"}


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["get_file", "delete_file"])
async def test_a_file_id_stays_one_path_segment(send, method):
    _, args, _ = await send(method, "a/b?c")
    assert args[1] == "/api/v1/storage/media/files/a%2Fb%3Fc"
    with pytest.raises(ValueError):
        await send(method, "..")


@pytest.mark.asyncio
@pytest.mark.parametrize("client_class", [PlatformXeClient, AsyncPlatformXeClient], ids=["sync", "async"])
@pytest.mark.parametrize("method, key, attempts, wait", [
    ("upload_file", None, 1, 65.0),
    ("upload_file", "k1", 3, 65.0),
    ("batch_upload", None, 1, 305.0),
    ("register_url", None, 3, 65.0),  # registering again adds nothing
])
async def test_no_answer_is_an_error_and_a_file_is_not_stored_twice(tmp_path, client_class, method, key, attempts, wait):
    path = _file(tmp_path, "a.png")
    record = {"module": "properties", "entity_id": "p1"}
    args, kwargs = {
        "upload_file": ((path,), {**record, "idempotency_key": key}),
        "batch_upload": (([path],), record),
        "register_url": (("https://x.test/a.png", "a.png", 3, "image/png"), {}),
    }[method]
    client = client_class(api_key="test")  # fail_open is on
    with patch("time.sleep"), patch("asyncio.sleep", AsyncMock()):
        with patch.object(client._client, "request", side_effect=httpx.ReadTimeout("slow")) as sent:
            with pytest.raises(PlatformXeError, match=f"after {attempts} attempts"):
                result = getattr(client.storage, method)(*args, **kwargs)
                if inspect.isawaitable(result):
                    await result
    assert sent.call_count == attempts
    assert sent.call_args.kwargs["timeout"] == wait
    assert sent.call_args.kwargs.get("headers") == ({"x-idempotency-key": key} if key else None)
