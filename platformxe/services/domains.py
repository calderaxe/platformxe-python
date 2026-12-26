# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
#
# CHANGELOG:
# 2026-12-12  v1.19.0 (pending)  platformxe#44: add() sends the email provider
#   POST /api/v1/domains requires (RESEND, SENDGRID or MAILGUN) and the optional
#   from_name; register() is the same call under the name the docs and the
#   TypeScript SDK use. WHY: add() sent only {"domain": ...}, so every call was
#   refused 400 VALIDATION_ERROR "provider is required". Paths are module
#   constants filled with paths.fill_path, so a domain id is URL-quoted.
# =============================================================================

"""Domains service — sending domain management."""

from __future__ import annotations
from typing import Any, Dict, Optional, TYPE_CHECKING

from .paths import fill_path

if TYPE_CHECKING:
    from ..client import PlatformXeClient

DOMAINS_PATH = "/api/v1/domains"
DOMAIN_BY_ID_PATH = "/api/v1/domains/{id}"
DOMAIN_VERIFY_PATH = "/api/v1/domains/{id}/verify"

#: The email providers POST /api/v1/domains accepts.
DOMAIN_PROVIDERS = ("RESEND", "SENDGRID", "MAILGUN")


def domain_path(template: str, domain_id: str) -> str:
    """Fill the ``{id}`` placeholder of a domain path template."""
    return fill_path(template, id=domain_id)


def domain_body(domain: str, provider: str, from_name: Optional[str] = None) -> Dict[str, Any]:
    """The POST /api/v1/domains body (sync and async): fromName only when given."""
    body: Dict[str, Any] = {"domain": domain, "provider": provider}
    if from_name is not None:
        body["fromName"] = from_name
    return body


class DomainsService:
    def __init__(self, client: PlatformXeClient):
        self._client = client

    def list(self) -> Dict[str, Any]:
        return self._client.get(DOMAINS_PATH)

    def add(self, domain: str, provider: str, from_name: Optional[str] = None) -> Dict[str, Any]:
        """Register a sending domain with an email provider (RESEND, SENDGRID or MAILGUN).

        The API checks the provider; from_name is sent only when given.
        """
        return self._client.post(DOMAINS_PATH, json=domain_body(domain, provider, from_name))

    def register(self, domain: str, provider: str, from_name: Optional[str] = None) -> Dict[str, Any]:
        """The same call as add(), under the name the docs and the TypeScript SDK use."""
        return self.add(domain, provider, from_name)

    def get(self, domain_id: str) -> Dict[str, Any]:
        return self._client.get(domain_path(DOMAIN_BY_ID_PATH, domain_id))

    def delete(self, domain_id: str) -> Dict[str, Any]:
        return self._client.delete(domain_path(DOMAIN_BY_ID_PATH, domain_id))

    def verify(self, domain_id: str) -> Dict[str, Any]:
        return self._client.post(domain_path(DOMAIN_VERIFY_PATH, domain_id))
