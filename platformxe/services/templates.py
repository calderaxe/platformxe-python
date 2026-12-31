# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
#
# CHANGELOG:
# 2026-12-20  v1.21.0 (pending)  platformxe#116/#118: send(no_queue=) and template_send_body (shared with the async client).
# =============================================================================

"""Templates service — CRUD, render, send."""

from __future__ import annotations
from typing import Any, Dict, Optional, Union, List, TYPE_CHECKING

if TYPE_CHECKING:
    from ..client import PlatformXeClient


def template_send_body(
    to: Union[str, List[str]], variables: Optional[Dict[str, Any]], no_queue: Optional[bool]
) -> Dict[str, Any]:
    """The template send's body (sync and async): noQueue only when given."""
    body: Dict[str, Any] = {"to": to, "variables": variables or {}}
    if no_queue is not None:
        body["noQueue"] = no_queue
    return body


class TemplatesService:
    def __init__(self, client: PlatformXeClient):
        self._client = client

    def list(self) -> Dict[str, Any]:
        return self._client.get("/api/v1/templates")

    def create(self, name: str, subject: str, html: str, **kwargs: Any) -> Dict[str, Any]:
        return self._client.post("/api/v1/templates", json={"name": name, "subject": subject, "html": html, **kwargs})

    def get(self, template_id: str) -> Dict[str, Any]:
        return self._client.get(f"/api/v1/templates/{template_id}")

    def update(self, template_id: str, **kwargs: Any) -> Dict[str, Any]:
        return self._client.patch(f"/api/v1/templates/{template_id}", json=kwargs)

    def delete(self, template_id: str) -> Dict[str, Any]:
        return self._client.delete(f"/api/v1/templates/{template_id}")

    def render(self, template_id: str, variables: Dict[str, Any]) -> Dict[str, Any]:
        return self._client.post(f"/api/v1/templates/{template_id}/render", json={"variables": variables})

    def send(
        self,
        template_id: str,
        to: Union[str, List[str]],
        variables: Optional[Dict[str, Any]] = None,
        *,
        no_queue: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Render and send a template (POST /api/v1/templates/{id}/send).

        ``no_queue=True`` when the variables hold a secret: the email is never
        stored in the retry queue (a total failure raises ``EMAIL_NOT_ACCEPTED``).
        """
        return self._client.post(f"/api/v1/templates/{template_id}/send", json=template_send_body(to, variables, no_queue))
