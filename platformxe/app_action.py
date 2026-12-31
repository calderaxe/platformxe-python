# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
#
# CHANGELOG:
# 2026-12-30  v1.32.0 (pending)  Initial: verify_app_action and AppActionError (platformxe#37).
# =============================================================================

"""Checks an ``APP_ACTION`` request before your app acts on it.

An ``APP_ACTION`` is what a workflow trigger asks your own app to do. PlatformXe POSTs it to your endpoint, signed with
that endpoint's secret. The TypeScript and Go SDKs answer the same for the same request (tests/app-action-vectors.json),
so a change here is a change in all three.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from typing import Any, Dict, Mapping, Optional, Sequence, Union

from .exceptions import PlatformXeError

__all__ = ["AppActionError", "verify_app_action"]

_TOLERANCE_SECONDS = 300
_CONTRACT_VERSION = 1
_TIMESTAMP = re.compile("0*([0-9]{1,15})")

_MESSAGES = {
    "MISSING": "The request has no X-Caldera-Signature or no X-Caldera-Timestamp header",
    "BAD_TIMESTAMP": "X-Caldera-Timestamp is not a time in seconds",
    "STALE": "The request was signed more than 5 minutes ago, or this machine's clock is wrong",
    "MISMATCH": "The signature is not that of this body and secret. Pass the body as it arrived, not one written again",
    "NOT_APP_ACTION": "The request is signed, but it is not an APP_ACTION that this version of the SDK knows",
}


class AppActionError(PlatformXeError):
    """The request is not an ``APP_ACTION`` to act on (1.32.0).

    ``code`` is MISSING, BAD_TIMESTAMP, STALE or MISMATCH: answer 401. Or it is NOT_APP_ACTION: the request is from
    PlatformXe, but is something else, such as a webhook event of the same endpoint.
    """

    def __init__(self, code: str):
        self.code = code
        self.message = _MESSAGES[code]
        super().__init__(f"[{code}] {self.message}")


def _header(headers: Mapping[str, str], name: str) -> Optional[str]:
    for key, value in headers.items():
        if key.lower() == name:
            return value
    return None


def verify_app_action(
    raw_body: Union[bytes, str], headers: Mapping[str, str], secret: Union[str, Sequence[str]],
) -> Dict[str, Any]:
    """The ``APP_ACTION`` request, once it is known to be from PlatformXe.

    ``raw_body`` is the body as it arrived (``request.get_data()`` in Flask, ``request.body`` in Django,
    ``await request.body()`` in FastAPI). ``secret`` is the secret of the endpoint the action names, or several while you
    rotate it. Raises :class:`AppActionError`.

    The same request can arrive more than once: keep its ``deliveryId`` with the work you did, and answer
    ``already_done`` when it comes again."""
    secrets = [s for s in ([secret] if isinstance(secret, str) else secret or []) if s]
    if not secrets:
        raise ValueError("secret is empty: pass the secret of your webhook endpoint")
    body = raw_body.encode("utf-8") if isinstance(raw_body, str) else bytes(raw_body)

    signature = _header(headers, "x-caldera-signature")
    sent_at = _header(headers, "x-caldera-timestamp")
    if not signature or not sent_at:
        raise AppActionError("MISSING")
    digits = _TIMESTAMP.fullmatch(sent_at.strip())
    if digits is None:
        raise AppActionError("BAD_TIMESTAMP")
    timestamp = int(digits.group(1))
    if abs(int(time.time()) - timestamp) > _TOLERANCE_SECONDS:
        raise AppActionError("STALE")

    message = f"{timestamp}.".encode("ascii") + body
    presented = signature.encode("utf-8", "replace")
    # Every secret is tried, so the time taken does not say which one it was.
    matches = [
        hmac.compare_digest(b"sha256=" + hmac.new(s.encode("utf-8"), message, hashlib.sha256).hexdigest().encode("ascii"), presented)
        for s in secrets
    ]
    if not any(matches):
        raise AppActionError("MISMATCH")

    try:
        request = json.loads(body)
    except ValueError:
        raise AppActionError("NOT_APP_ACTION") from None
    if not isinstance(request, dict):
        raise AppActionError("NOT_APP_ACTION")
    version = request.get("contractVersion")
    named = all(isinstance(request.get(field), str) and request[field] for field in ("deliveryId", "action"))
    if isinstance(version, bool) or version != _CONTRACT_VERSION or not named:
        raise AppActionError("NOT_APP_ACTION")
    return request
