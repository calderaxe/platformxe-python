# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
#
# CHANGELOG:
# 2026-12-27  v1.27.0 (pending)  platformxe#13: created.
# =============================================================================

"""Media service — check a video at a URL, and ingest it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, Optional

from .call_options import slow_call_timeout, slow_once, with_given
from .paths import fill_path

if TYPE_CHECKING:
    from ..client import AsyncPlatformXeClient, PlatformXeClient

MEDIA_PROBE_PATH = "/api/v1/media/probe"
MEDIA_INGEST_PATH = "/api/v1/media/ingest"
MEDIA_INGEST_JOB_PATH = "/api/v1/media/ingest/{id}"


def _probe_body(source_url: str, mode: Optional[str]) -> Dict[str, Any]:
    return with_given({"sourceUrl": source_url}, {"mode": mode})


def _ingest_body(
    module: str,
    entity_id: str,
    source_url: str,
    caller_ref: Optional[str],
    mime_type: Optional[str],
    submit_streaming: Optional[bool],
) -> Dict[str, Any]:
    return with_given(
        {"module": module, "entityId": entity_id, "sourceUrl": source_url},
        {"callerRef": caller_ref, "mimeType": mime_type, "submitStreaming": submit_streaming},
    )


class MediaService:
    def __init__(self, client: "PlatformXeClient"):
        self._client = client

    def probe(self, source_url: str, mode: Optional[str] = None) -> Dict[str, Any]:
        """Check that a public https URL is a readable video, before you register or ingest it
        (``POST /api/v1/media/probe``, scope ``storage:upload``). Nothing is stored.

        Answers ``{"ok": True, "container": "mp4" | "webm" | "avi" | "unknown"}``. ``mode="soft"`` lets a source through when
        the network fails, as ``"unknown"``. A source that fails raises ``PlatformXeAPIError`` with code ``PROBE_FAILED``
        (400), and the reason in ``err.details["reason"]``: ``INVALID_URL``, ``SOURCE_UNREACHABLE``, ``SOURCE_TOO_SMALL``,
        ``SOURCE_NOT_VIDEO`` or ``SOURCE_UNREADABLE``. No answer raises too, whatever ``fail_open`` says.
        """
        return self._client.post(
            MEDIA_PROBE_PATH, json=_probe_body(source_url, mode), fail_open=False, timeout=slow_call_timeout(self._client))

    def ingest(
        self,
        module: str,
        entity_id: str,
        source_url: str,
        caller_ref: Optional[str] = None,
        mime_type: Optional[str] = None,
        submit_streaming: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Check a video at a public https URL and send it to streaming (``POST /api/v1/media/ingest``, scope
        ``storage:upload``). ``submit_streaming=False`` stops after the check.

        **Read** ``status`` **on the answer.** The job comes back for a source that was refused too: ``probe_failed``, with the
        reason in ``errorMessage`` and ``metadata["code"]``. ``failed`` is one that stopped on the way. On ``completed``,
        ``streamingAssetId`` names the asset for ``client.streaming.get_asset`` (None with ``submit_streaming=False``). Look at
        ``metadata["streamingStatus"]`` too: ``errored`` means that streaming did not take the video, and no webhook will come.

        Each call makes a new job, so the client never sends it again. No answer raises, whatever ``fail_open`` says: the job
        may have been made.
        """
        return self._client.post(
            MEDIA_INGEST_PATH,
            json=_ingest_body(module, entity_id, source_url, caller_ref, mime_type, submit_streaming),
            **slow_once(self._client),
        )

    def get_ingest(self, job_id: str) -> Dict[str, Any]:
        """One of your ingest jobs (``GET /api/v1/media/ingest/{id}``, scope ``storage:read``). 404 for any other."""
        return self._client.get(fill_path(MEDIA_INGEST_JOB_PATH, id=job_id))


class AsyncMediaService:
    """Async twin of :class:`MediaService`."""

    def __init__(self, client: "AsyncPlatformXeClient"):
        self._client = client

    async def probe(self, source_url: str, mode: Optional[str] = None) -> Dict[str, Any]:
        """As :meth:`MediaService.probe`."""
        return await self._client.post(
            MEDIA_PROBE_PATH, json=_probe_body(source_url, mode), fail_open=False, timeout=slow_call_timeout(self._client))

    async def ingest(
        self,
        module: str,
        entity_id: str,
        source_url: str,
        caller_ref: Optional[str] = None,
        mime_type: Optional[str] = None,
        submit_streaming: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """As :meth:`MediaService.ingest`: read ``status`` on the answer."""
        return await self._client.post(
            MEDIA_INGEST_PATH,
            json=_ingest_body(module, entity_id, source_url, caller_ref, mime_type, submit_streaming),
            **slow_once(self._client),
        )

    async def get_ingest(self, job_id: str) -> Dict[str, Any]:
        """As :meth:`MediaService.get_ingest`."""
        return await self._client.get(fill_path(MEDIA_INGEST_JOB_PATH, id=job_id))
