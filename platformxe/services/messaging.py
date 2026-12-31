# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
#
# CHANGELOG:
# 2026-12-20  v1.21.0 (pending)  platformxe#116/#118: send_email(no_queue=) sends noQueue.
# 2026-12-26  v1.26.0 (pending)  platformxe#58: an attachment may name a stored file (docs).
# 2026-12-27  v1.27.0 (pending)  platformxe#58: send_email with a stored file waits at least
#   65 s, and is not sent again after no answer (email_call_options).
# =============================================================================

"""Messaging service — email, SMS, WhatsApp."""

from __future__ import annotations
from typing import Any, Dict, List, Optional, Union, TYPE_CHECKING

from .call_options import slow_once

if TYPE_CHECKING:
    from ..client import PlatformXeClient


def email_call_options(client: Any, attachments: Optional[List[Dict]]) -> Dict[str, Any]:
    """The server reads a stored file from storage before it sends (sync and async)."""
    reads_file = any("fileId" in attachment for attachment in attachments or [])
    return slow_once(client) if reads_file else {}


class MessagingService:
    def __init__(self, client: PlatformXeClient):
        self._client = client

    def send_email(
        self,
        to: Union[str, List[str]],
        subject: str,
        html: str,
        reply_to: Optional[Union[str, List[str]]] = None,
        attachments: Optional[List[Dict]] = None,
        *,
        from_: str,
        cc: Optional[List[str]] = None,
        bcc: Optional[List[str]] = None,
        text: Optional[str] = None,
        caller_ref: Optional[str] = None,
        template_id: Optional[str] = None,
        variables: Optional[Dict[str, str]] = None,
        no_queue: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Send a transactional email (POST /api/v1/messaging/email/send).

        ``from_`` is required: an address or "Name <address>", at most 320
        characters. ``to`` (and ``cc`` / ``bcc``, up to 10 each) hold one
        address or "Name <address>" per entry. ``reply_to`` is one address or a
        list of 1 to 5, each at most 320 characters. ``template_id`` names a
        built-in, platform or your organisation's template (another's or an
        unknown id: 404), rendered with ``variables`` (string values) or none;
        its subject, HTML and text replace ``subject`` / ``html`` / ``text``.
        ``caller_ref`` (at most 200 characters) is stored with the email's
        message log entries. ``attachments`` entries are
        ``{"filename": ..., "content": <base64>}``, or ``{"fileId": ...}`` (with
        an optional ``"filename"``) for a stored file of your organisation's:
        the key then needs ``storage:read`` too, and the attachments hold at
        most 15 MB in all. Such an email waits at least 65 s, and is not sent
        again after no answer, which raises: it may have gone out. ``no_queue=True`` is for an
        email that holds a secret (a temporary password, a sign-in link): it
        is never stored in the retry queue, so when every route fails it
        raises ``EMAIL_NOT_ACCEPTED`` (503, ``retry_after``) and you send it
        again yourself. The server checks every limit and answers 400 (a
        refused field) or 404.

        The answer's ``queued`` is true when every provider failed and the
        email is in the retry queue; ``deduplicated`` is true with it when your
        identical email (same recipients, subject and content) was already
        queued. An email neither sent nor queued raises ``PlatformXeAPIError``,
        which the client never re-sends; wait its ``retry_after`` (seconds)
        before sending again: ``EMAIL_RATE_LIMITED`` (429, the sending limit
        for the recipient), ``EMAIL_NOT_ACCEPTED`` (503, every route failed and
        the queue could not store it) or ``EMAIL_PROVIDER_UNAVAILABLE`` (503).
        """
        body: Dict[str, Any] = {
            "from": from_,
            "to": to if isinstance(to, list) else [to],
            "subject": subject,
            "html": html,
        }
        if reply_to:
            body["replyTo"] = reply_to
        if attachments:
            body["attachments"] = attachments
        if cc is not None:
            body["cc"] = cc
        if bcc is not None:
            body["bcc"] = bcc
        if text is not None:
            body["text"] = text
        if caller_ref is not None:
            body["callerRef"] = caller_ref
        if template_id is not None:
            body["templateId"] = template_id
        if variables is not None:
            body["variables"] = variables
        if no_queue is not None:
            body["noQueue"] = no_queue
        return self._client.post(
            "/api/v1/messaging/email/send", json=body, **email_call_options(self._client, attachments))

    def send_sms(self, to: str, message: str, region_code: Optional[str] = None) -> Dict[str, Any]:
        body: Dict[str, Any] = {"to": to, "message": message}
        if region_code:
            body["regionCode"] = region_code
        return self._client.post("/api/v1/messaging/sms", json=body)

    def send_whatsapp(
        self,
        to: str,
        message: Optional[str] = None,
        template_name: Optional[str] = None,
        template_params: Optional[Dict[str, str]] = None,
        template_language: Optional[str] = None,
        caller_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Dispatch a WhatsApp send.

        PlatformXe defaults to click-to-chat mode: when no Meta credentials are
        configured server-side, the response carries `clickToChatUrl` +
        `deepLink` instead of a `messageId`. The calling app is expected to
        surface those URLs to the operator (e.g. as an "Open WhatsApp" button)
        — the operator's own WhatsApp Desktop / mobile app handles the actual
        send. When Meta credentials are configured, the call routes through
        Meta's Graph API and returns a `messageId` instead.
        """
        body: Dict[str, Any] = {"to": to}
        if message is not None:
            body["message"] = message
        if template_name is not None:
            body["templateName"] = template_name
        if template_params is not None:
            body["templateParams"] = template_params
        if template_language is not None:
            body["templateLanguage"] = template_language
        if caller_ref is not None:
            body["callerRef"] = caller_ref
        return self._client.post("/api/v1/messaging/whatsapp", json=body)

    def build_whatsapp_link(self, to: str, message: Optional[str] = None) -> Dict[str, Any]:
        """Build a click-to-chat URL pair (wa.me + whatsapp://) without side effects.

        Use this when you only need the URL — e.g. rendering an "Open WhatsApp"
        button in an agent portal — and don't want the call recorded in the
        transactional message log. Use send_whatsapp() if you do want it logged.
        """
        body: Dict[str, Any] = {"to": to}
        if message is not None:
            body["message"] = message
        return self._client.post("/api/v1/messaging/whatsapp/link", json=body)

    def whatsapp_health(self) -> Dict[str, Any]:
        """Run the WhatsApp diagnostic probe.

        Returns the active operating mode (click_to_chat vs meta_cloud_api),
        per-check results, and the calling organisation's own most recent
        FAILED sends (recipients masked).
        """
        return self._client.get("/api/v1/messaging/whatsapp/health")

    def email_health(self) -> Dict[str, Any]:
        """The email routes in the order they are tried, with their
        circuit-breaker state, and the retry queue counts.

        A key with an organisation reads each route as its chain position
        (``primary``, ``fallback_1``, ...), never a provider name, and its own
        organisation's queue counts; a platform key reads the route names and
        the whole queue.
        """
        return self._client.get("/api/v1/messaging/email/health")

    def sms_health(self) -> Dict[str, Any]:
        return self._client.get("/api/v1/messaging/sms/health")

    def queue_stats(self) -> Dict[str, Any]:
        """The email retry queue by status: pending, processing, sent, deadLetter.

        The counts are the key's organisation's emails only (a platform key,
        with no organisation, reads the whole queue).
        """
        return self._client.get("/api/v1/messaging/queue/stats")

    def process_queue(self) -> Dict[str, Any]:
        """Process the email retry queue now (20 due emails).

        Platform keys only: the queue holds every organisation's emails, so a
        key with an organisation gets ``PlatformXeAPIError`` 403 FORBIDDEN.
        The queue processes on its own schedule; tenants never need this.
        """
        return self._client.post("/api/v1/messaging/queue/process")

    def get_processor(self) -> Dict[str, Any]:
        """Get the messaging processor configuration."""
        return self._client.get("/api/v1/messaging/processor")

    def update_processor(self, enabled: Optional[bool] = None, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Update the messaging processor configuration."""
        body: Dict[str, Any] = {}
        if enabled is not None:
            body["enabled"] = enabled
        if config is not None:
            body["config"] = config
        return self._client.put("/api/v1/messaging/processor", json=body)
