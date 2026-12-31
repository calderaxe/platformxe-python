# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
#
# CHANGELOG:
# 2026-12-27  v1.27.0 (pending)  platformxe#140: created.
# 2026-12-28  v1.32.0 (pending)  send_access().
# =============================================================================

"""``client.fraud`` of the async client: every method of the sync one (``fraud.py``), awaited.

The sync service only builds a request and gives back what the client answers. Made on an async client, that is what to
await. So each method here has the signature of the sync one and calls it: paths, bodies and rules are written once.
tests/test_async_fraud.py fails when a method or a signature differs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, Optional, Sequence

from .fraud import (
    FraudCasesService,
    FraudDevicesService,
    FraudFederationService,
    FraudListsService,
    FraudRulesService,
    FraudService,
    FraudTermsService,
)
from .fraud_license import AsyncFraudConnection

if TYPE_CHECKING:
    from ..client import AsyncPlatformXeClient


class AsyncFraudTermsService:
    """The async ``client.fraud.terms``: as the sync one."""

    def __init__(self, client: AsyncPlatformXeClient):
        made: Any = FraudTermsService
        self._sync: Any = made(client)

    async def status(self) -> Dict[str, Any]:
        """As the sync ``fraud.terms.status``."""
        return await self._sync.status()

    async def accept(self, accepted_by: str, version: str) -> Dict[str, Any]:
        """As the sync ``fraud.terms.accept``."""
        return await self._sync.accept(accepted_by, version)


class AsyncFraudFederationService:
    """The async ``client.fraud.federation``: as the sync one."""

    def __init__(self, client: AsyncPlatformXeClient):
        made: Any = FraudFederationService
        self._sync: Any = made(client)

    async def preview(self, group_id: str) -> Dict[str, Any]:
        """As the sync ``fraud.federation.preview``."""
        return await self._sync.preview(group_id)

    async def push(self, group_id: str, idempotency_key: Optional[str] = None) -> Dict[str, Any]:
        """As the sync ``fraud.federation.push``."""
        return await self._sync.push(group_id, idempotency_key)


class AsyncFraudCasesService:
    """The async ``client.fraud.cases``: as the sync one."""

    def __init__(self, client: AsyncPlatformXeClient):
        made: Any = FraudCasesService
        self._sync: Any = made(client)

    async def list(
        self,
        status: Optional[str] = None,
        decision_id: Optional[str] = None,
        overdue_only: bool = False,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> Dict[str, Any]:
        """As the sync ``fraud.cases.list``."""
        return await self._sync.list(status, decision_id, overdue_only, limit, offset)

    async def get(self, case_id: str) -> Dict[str, Any]:
        """As the sync ``fraud.cases.get``."""
        return await self._sync.get(case_id)

    async def open(self, **payload: Any) -> Dict[str, Any]:
        """As the sync ``fraud.cases.open``."""
        return await self._sync.open(**payload)

    async def update(self, case_id: str, **payload: Any) -> Dict[str, Any]:
        """As the sync ``fraud.cases.update``."""
        return await self._sync.update(case_id, **payload)

    async def transition(self, case_id: str, **payload: Any) -> Dict[str, Any]:
        """As the sync ``fraud.cases.transition``."""
        return await self._sync.transition(case_id, **payload)


class AsyncFraudRulesService:
    """The async ``client.fraud.rules``: as the sync one."""

    def __init__(self, client: AsyncPlatformXeClient):
        made: Any = FraudRulesService
        self._sync: Any = made(client)

    async def list(self, status: Optional[str] = None) -> Dict[str, Any]:
        """As the sync ``fraud.rules.list``."""
        return await self._sync.list(status)

    async def get(self, rule_id: str) -> Dict[str, Any]:
        """As the sync ``fraud.rules.get``."""
        return await self._sync.get(rule_id)

    async def create(self, **payload: Any) -> Dict[str, Any]:
        """As the sync ``fraud.rules.create``."""
        return await self._sync.create(**payload)

    async def update(self, rule_id: str, expected_version: Optional[int] = None, **payload: Any) -> Dict[str, Any]:
        """As the sync ``fraud.rules.update``."""
        return await self._sync.update(rule_id, expected_version, **payload)

    async def transition(self, rule_id: str, target: str, expected_version: Optional[int] = None) -> Dict[str, Any]:
        """As the sync ``fraud.rules.transition``."""
        return await self._sync.transition(rule_id, target, expected_version)

    async def draft(self, rule_id: str) -> Dict[str, Any]:
        """As the sync ``fraud.rules.draft``."""
        return await self._sync.draft(rule_id)

    async def shadow(self, rule_id: str) -> Dict[str, Any]:
        """As the sync ``fraud.rules.shadow``."""
        return await self._sync.shadow(rule_id)

    async def publish(self, rule_id: str) -> Dict[str, Any]:
        """As the sync ``fraud.rules.publish``."""
        return await self._sync.publish(rule_id)

    async def archive(self, rule_id: str) -> Dict[str, Any]:
        """As the sync ``fraud.rules.archive``."""
        return await self._sync.archive(rule_id)

    async def shadow_report(
        self,
        rule_id: str,
        from_: Optional[str] = None,
        to: Optional[str] = None,
        version: Optional[int] = None,
    ) -> Dict[str, Any]:
        """As the sync ``fraud.rules.shadow_report``."""
        return await self._sync.shadow_report(rule_id, from_, to, version)


class AsyncFraudListsService:
    """The async ``client.fraud.lists``: as the sync one."""

    def __init__(self, client: AsyncPlatformXeClient):
        made: Any = FraudListsService
        self._sync: Any = made(client)

    async def list(self) -> Dict[str, Any]:
        """As the sync ``fraud.lists.list``."""
        return await self._sync.list()

    async def get(self, list_id: str) -> Dict[str, Any]:
        """As the sync ``fraud.lists.get``."""
        return await self._sync.get(list_id)

    async def create(self, source: str, name: str, kind: str) -> Dict[str, Any]:
        """As the sync ``fraud.lists.create``."""
        return await self._sync.create(source, name, kind)

    async def update(self, list_id: str, **payload: Any) -> Dict[str, Any]:
        """As the sync ``fraud.lists.update``."""
        return await self._sync.update(list_id, **payload)

    async def delete(self, list_id: str) -> Dict[str, Any]:
        """As the sync ``fraud.lists.delete``."""
        return await self._sync.delete(list_id)

    async def list_entries(self, list_id: str) -> Dict[str, Any]:
        """As the sync ``fraud.lists.list_entries``."""
        return await self._sync.list_entries(list_id)

    async def add_entry(self, list_id: str, **payload: Any) -> Dict[str, Any]:
        """As the sync ``fraud.lists.add_entry``."""
        return await self._sync.add_entry(list_id, **payload)

    async def remove_entry(self, list_id: str, entry_id: str) -> Dict[str, Any]:
        """As the sync ``fraud.lists.remove_entry``."""
        return await self._sync.remove_entry(list_id, entry_id)


class AsyncFraudDevicesService:
    """The async ``client.fraud.devices``: as the sync one."""

    def __init__(self, client: AsyncPlatformXeClient):
        made: Any = FraudDevicesService
        self._sync: Any = made(client)

    async def seen(self, **payload: Any) -> Dict[str, Any]:
        """As the sync ``fraud.devices.seen``."""
        return await self._sync.seen(**payload)


class AsyncFraudService:
    """The async ``client.fraud``: as the sync one."""

    def __init__(self, client: AsyncPlatformXeClient):
        # Any: on an async client, each of its methods answers a coroutine.
        made: Any = FraudService
        self._sync: Any = made(client, AsyncFraudConnection(client, client.fraud_licensee))
        self.cases = AsyncFraudCasesService(client)
        self.rules = AsyncFraudRulesService(client)
        self.lists = AsyncFraudListsService(client)
        self.devices = AsyncFraudDevicesService(client)
        self.terms = AsyncFraudTermsService(client)
        self.federation = AsyncFraudFederationService(client)

    async def activate(self, idempotency_key: Optional[str] = None) -> Dict[str, Any]:
        """As the sync ``fraud.activate``."""
        return await self._sync.activate(idempotency_key)

    async def license(self) -> Dict[str, Any]:
        """As the sync ``fraud.license``."""
        return await self._sync.license()

    async def connect(self, packs: Optional[Sequence[str]] = None, accept_trial: bool = True) -> Dict[str, Any]:
        """As the sync ``fraud.connect``."""
        return await self._sync.connect(packs, accept_trial)

    async def ingest_events(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """As the sync ``fraud.ingest_events``."""
        return await self._sync.ingest_events(body)

    async def send_access(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """As the sync ``fraud.send_access``."""
        return await self._sync.send_access(body)

    async def event_catalog(self) -> Dict[str, Any]:
        """As the sync ``fraud.event_catalog``."""
        return await self._sync.event_catalog()

    async def decide(
        self,
        subject_id: str,
        subject_kind: str,
        action: str,
        resource_kind: str,
        resource_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """As the sync ``fraud.decide``."""
        return await self._sync.decide(
            subject_id, subject_kind, action, resource_kind, resource_id, context, idempotency_key,
        )

    async def shadow_decide(
        self,
        subject_id: str,
        subject_kind: str,
        action: str,
        resource_kind: str,
        resource_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """As the sync ``fraud.shadow_decide``."""
        return await self._sync.shadow_decide(subject_id, subject_kind, action, resource_kind, resource_id, context)

    async def screen(
        self,
        name: str,
        dob: Optional[str] = None,
        country: Optional[str] = None,
        identifiers: Optional[Dict[str, str]] = None,
        kinds: Optional[Sequence[str]] = None,
        threshold: Optional[float] = None,
        decision_id: Optional[str] = None,
        require_complete: bool = False,
    ) -> Dict[str, Any]:
        """As the sync ``fraud.screen``."""
        return await self._sync.screen(name, dob, country, identifiers, kinds, threshold, decision_id, require_complete)

    async def list_decisions(
        self,
        subject_id: Optional[str] = None,
        verdict: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> Dict[str, Any]:
        """As the sync ``fraud.list_decisions``."""
        return await self._sync.list_decisions(subject_id, verdict, limit, offset)

    async def get_decision(self, decision_id: str) -> Dict[str, Any]:
        """As the sync ``fraud.get_decision``."""
        return await self._sync.get_decision(decision_id)
