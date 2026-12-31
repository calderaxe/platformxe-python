# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-10-08  v1.7.0  PlatformXeAPIError gains optional ``details`` (the
#   envelope's error.details dict — e.g. details["path"] on 422
#   AI_OUTPUT_INVALID, details["metric"] on 429 AI_QUOTA_EXCEEDED) and
#   ``retry_after`` (the Retry-After header in seconds) for the AI gateway
#   and vision routes (caldera-platformxe#22). Both default to None and are
#   keyword arguments after the existing three, so existing callers and the
#   str() form are unchanged.
# 2026-12-19  v1.20.0  FraudLicenseError: the license check of fraud.connect(),
#   fraud.ingest_events() and fraud.event_catalog().
# 2026-12-27  v1.27.0 (pending)  platformxe#135: FraudLicenseError may come
#   before a re-send too (docs).
# 2026-12-28  v1.32.0 (pending)  FraudLicenseError: fraud.send_access() too (docs).
# =============================================================================

"""PlatformXe SDK exceptions."""

from typing import Any, Dict, Optional


class PlatformXeError(Exception):
    """Base exception for PlatformXe SDK."""
    pass


class PlatformXeAPIError(PlatformXeError):
    """API returned an error response."""
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int,
        details: Optional[Dict[str, Any]] = None,
        retry_after: Optional[int] = None,
    ):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details
        self.retry_after = retry_after
        super().__init__(f"[{code}] {message} (HTTP {status_code})")


class FraudLicenseError(PlatformXeError):
    """The organisation is not licensed for this call (1.20.0).

    Raised by ``fraud.connect``, ``fraud.ingest_events``, ``fraud.send_access`` and ``fraud.event_catalog`` before the call
    is made: nothing was sent. It may also be raised before the call is sent again (1.27.0): an earlier attempt got no answer, so its events may
    be stored. Sending them again later is safe.

    ``code`` is one of LICENSEE_NOT_SET, LICENSEE_MISMATCH, LICENSE_REQUIRED, LICENSE_EXPIRED, LICENSE_REVOKED,
    LICENSE_REGISTRATION_CHANGED, LICENSE_TYPE_REFUSED, PACK_NOT_COVERED, PACK_NOT_ACTIVE, TERMS_NOT_ACCEPTED and
    NOT_READY (any other reason: the message holds the server's code).
    """
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")
