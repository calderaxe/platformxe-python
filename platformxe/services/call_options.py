# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
#
# CHANGELOG:
# 2026-12-27  v1.27.0 (pending)  platformxe#13 / #58: created, from permissions.py and storage.py.
# =============================================================================

"""How a call is made when the client's own settings do not suit it. Shared by the sync and async clients."""

from __future__ import annotations

from typing import Any, Dict, Optional

# The least a slow call waits: a push to many members, or one that handles a file (an upload, a video at its URL, a stored
# file that an email attaches).
SLOW_CALL_SECONDS = 65.0


def slow_call_timeout(client: Any, least: float = SLOW_CALL_SECONDS) -> Optional[float]:
    """The wait of a slow call. None keeps the client's own, when that is as long."""
    wait = client.timeout
    return least if isinstance(wait, (int, float)) and wait < least else None


def slow_once(client: Any, least: float = SLOW_CALL_SECONDS) -> Dict[str, Any]:
    """A slow call that may not run twice. After no answer it may have run: it is not sent again, and that is an error."""
    return {"timeout": slow_call_timeout(client, least), "retries": 0, "fail_open": False}


def with_given(body: Dict[str, Any], optional: Dict[str, Any]) -> Dict[str, Any]:
    """The body with the optional fields that have a value."""
    body.update({key: value for key, value in optional.items() if value is not None})
    return body
