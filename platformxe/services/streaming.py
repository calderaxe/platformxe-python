# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
#
# CHANGELOG:
# 2026-12-27  v1.27.0 (pending)  platformxe#13: created.
# =============================================================================

"""Streaming service — send a video for streaming, and read its state."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, Optional

from .call_options import slow_once, with_given
from .paths import fill_path

if TYPE_CHECKING:
    from ..client import AsyncPlatformXeClient, PlatformXeClient

STREAMING_SUBMIT_PATH = "/api/v1/streaming/video/submit"
STREAMING_ASSET_PATH = "/api/v1/streaming/video/assets/{id}"


def _submit_body(module: str, entity_id: str, source_url: str, caller_ref: Optional[str]) -> Dict[str, Any]:
    return with_given({"module": module, "entityId": entity_id, "sourceUrl": source_url}, {"callerRef": caller_ref})


class StreamingService:
    def __init__(self, client: "PlatformXeClient"):
        self._client = client

    def submit(self, module: str, entity_id: str, source_url: str, caller_ref: Optional[str] = None) -> Dict[str, Any]:
        """Send a video at a public https URL for streaming (``POST /api/v1/streaming/video/submit``, scope
        ``streaming:submit``).

        It answers the asset at once, normally ``pending``: wait for the ``streaming.video.ready`` or
        ``streaming.video.errored`` webhook, or read :meth:`get_asset`. ``errored`` here means that the streaming provider did
        not take it. The same ``module``, ``entity_id`` and ``source_url`` again answer the asset that is already pending or
        ready. A source that is not a readable video raises ``PlatformXeAPIError`` (400) with the reason as its ``code``, as in
        ``client.media.probe``.

        The client never sends it again: two at the same moment could make two assets. No answer raises, whatever
        ``fail_open`` says.
        """
        return self._client.post(
            STREAMING_SUBMIT_PATH,
            json=_submit_body(module, entity_id, source_url, caller_ref),
            **slow_once(self._client),
        )

    def get_asset(self, asset_id: str) -> Dict[str, Any]:
        """One of your assets and, once it can be played, its ``playbackUrls`` (``GET /api/v1/streaming/video/assets/{id}``,
        scope ``streaming:read``). 404 for any other."""
        return self._client.get(fill_path(STREAMING_ASSET_PATH, id=asset_id))


class AsyncStreamingService:
    """Async twin of :class:`StreamingService`."""

    def __init__(self, client: "AsyncPlatformXeClient"):
        self._client = client

    async def submit(
        self, module: str, entity_id: str, source_url: str, caller_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """As :meth:`StreamingService.submit`."""
        return await self._client.post(
            STREAMING_SUBMIT_PATH,
            json=_submit_body(module, entity_id, source_url, caller_ref),
            **slow_once(self._client),
        )

    async def get_asset(self, asset_id: str) -> Dict[str, Any]:
        """As :meth:`StreamingService.get_asset`."""
        return await self._client.get(fill_path(STREAMING_ASSET_PATH, id=asset_id))
