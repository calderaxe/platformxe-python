# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================

#
# CHANGELOG:
# 2026-09-15  v1.6.0  AsyncDocumentsService folder/override methods brought
#   in line with the sync DocumentsService: create_folder(owner_type,
#   owner_id), get_folder_by_owner(), deprecated list_folders(), explicit
#   request_override/process_override parameters with the legacy camelCase
#   **kwargs form still accepted (DeprecationWarning). The async copies still
#   sent the broken pre-1.6.0 shapes; they now share documents.py's builders.
# 2026-09-21  v1.6.0  Add AsyncPdfService.rasterize() to match the new sync
#   PdfService.rasterize() (pdf.py) — POST /api/v1/pdf/rasterize. Same
#   pdf_base64->pdfBase64 kwarg mapping so the async and sync clients cannot
#   drift on wire shape. See pdf.py's CHANGELOG for the full rationale.
# 2026-10-08  v1.7.0  Add AsyncAiService (complete / extract / profile /
#   usage) and AsyncVisionService (analyze_room) for the AI gateway and
#   vision routes (caldera-platformxe#22). They reuse ai.py's / vision.py's
#   body, query and header builders, so the async and sync clients cannot
#   drift on wire shape.
# 2026-10-08  v1.7.0  (pending release, xadmin#29) AsyncAiService.complete
#   takes tools / tool_choice; add AsyncKnowledgeService (upsert_document /
#   delete_document / list_documents / search) reusing knowledge.py's
#   builders.
# 2026-10-20  (pending release) Webhooks v2: AsyncWebhooksService gains
#   dispatch / deliveries / redeliver and recipient_ref / engine_version,
#   reusing webhooks.py's builders and path templates.
# 2026-10-20  (pending release) Webhooks v2 review fix wave 2:
#   AsyncWebhooksService.dispatch accepts data=None (sent as {}, through the
#   shared build_dispatch_body); limit / page of 0 are no longer sent
#   (build_page_params), matching the sync client and the Go SDK.
# 2026-10-09  (pending release) Final review: the async AI, vision and
#   knowledge calls pass the same per-call options as the sync ones
#   (MODEL_CALL_OPTIONS, analyze_room_call_options, UPSERT / SEARCH_CALL_OPTIONS).
# 2026-11-01  (pending release) AsyncPermissionsService.create_override gains
#   replace= (a GRANT over a live DENY is refused 409 OVERRIDE_DENY_ACTIVE
#   without it); resolve() documents deniedCapabilities, which a local
#   evaluator must apply. Same as the sync PermissionsService.
# 2026-11-13  v1.12.0  verify_business (async twin, shared body builder).
# 2026-11-08  v1.11.0  NO-DRIFT with the sync client and the TS / Go SDKs:
#   AsyncIdentityService gains providers_health, verify_bvn, verify_nin,
#   verify_account, liveness, face_match and dlq (AsyncIdentityDlqService),
#   built by identity.py's shared helpers; AsyncMessagingService gains
#   build_whatsapp_link and whatsapp_health. check_batch is typed as the
#   list the route answers (it always returned it).
# 2026-11-18  (1.12.0) AsyncIdentityService.resolve takes the required
#   keyword-only `purpose` (resolve_body, shared with the sync client);
#   resolve_linked defaults to False, as the API.
# 2026-11-12  (pending release) Task 4 fix round 4: AsyncWorkflowsService.evaluate
#   sends entityData (payload= is a deprecated alias) and the optional fields,
#   through workflows.py's evaluate_request_body.
# 2026-11-18  v1.12.0  AsyncDocumentsService gains categories (list / create /
#   update / deactivate) and settings (get / update), built by documents.py's
#   shared helpers.
# 2026-11-20  (1.13.0, pending) Fidelity register fix: AsyncWorkflowsService
#   .dry_run posts to /api/v1/workflows/{id} with {entityData} (the
#   /dry-run path it used does not exist), through workflows.py's
#   dry_run_request_body; AsyncStorageService.reorder_files sends PATCH (the
#   route takes no POST).
# 2026-11-20  (1.13.0, pending) Fix round: AsyncWorkflowsService get / update /
#   delete / dry_run URL-quote the id through events.py's _fill (an empty id
#   raises ValueError, require_workflow_id); dry_run reads a context as the
#   sync client.
# 2026-11-20  (1.13.0, pending) Fidelity W2: AsyncEventsService.ingest sends
#   entityData (it sent payload, which the route does not read), through
#   events.py's build_ingest_body; payload is a deprecated alias. Its
#   warning names the caller's frame (_stacklevel=3, review N3).
# 2026-11-20  (1.14.0, pending) W3: AsyncPdfService.generate and
#   AsyncQrService.generate_batch (keywords, idempotency_key) through pdf.py's
#   / qr.py's builders; new AsyncBillingService (list_invoices / get_invoice)
#   through billing.py's paths and builders.
# 2026-11-20  (1.14.0, pending) W3 review: generate / generate_batch take
#   pdf.generation_call_options (65 s, never fail-open, sent once without an
#   idempotency key); get_invoice refuses an empty id, "." and ".." through
#   billing.invoice_path.
# 2026-11-20  (1.13.0, pending) Re-review R4, R5: the workflow id is filled by
#   paths.fill_path (events.py's _fill is gone); AsyncWorkflowsService.list
#   takes page, limit, is_active, trigger_type and event_type
#   (workflows.list_query_params, shared with the sync client).
# 2026-11-22  (1.15.0, pending) New AsyncLicenseService.get (GET
#   /api/v1/license, scope license:read) through license.py's path.
# 2026-12-12  (1.19.0, pending) platformxe#44: AsyncDomainsService.add sends
#   the required provider and the optional fromName (shared domain_body), and
#   register() is the same call; paths are the domains.py constants. WHY: every
#   add was refused 400 "provider is required".
# 2026-12-20  (1.21.0, pending) platformxe#116/#118: send_email(no_queue=) and
#   templates.send(no_queue=) send noQueue (an email holding a secret is never
#   queued); the template body is templates.template_send_body.
# 2026-12-25  (pending release) check() and shadow_check() take actor=, and
#   shadow_check() resource=, which policy conditions read. update_policy()
#   sends is_active as isActive (it was ignored, and is now refused by the
#   API). list_change_logs() takes from_date / to_date.
#   list_roles(), get_role_capabilities(), get_role_module_permissions() and
#   list_overrides() too. The docstrings say what resolve() leaves out, how
#   relationships are paged and written, and what a push and an override refuse.
#   Every id in a permissions path is quoted (fill_path). An empty filter
#   raises ValueError, and a push is sent once.
# 2026-12-25  (1.24.0, pending) accept_federation_membership(accepted_roles=),
#   get_ / set_federation_accepted_roles, and list_ / get_ / set_ /
#   delete_assignment(s), as on the sync client. The accept and the read
#   never fail open. A federation push waits at least 65 s.
# 2026-12-26  v1.26.0 (pending)  platformxe#58: an attachment may name a stored
#   file (docs, as messaging.py).
# 2026-12-27  (1.27.0, pending) platformxe#86: AsyncStorageService upload_file,
#   batch_upload, sign_upload, register_url and list_files send what their
#   routes read (every call was a 400), through storage.py's builders.
#   platformxe#58: send_email with a stored file, as messaging.py.
#   platformxe#14: AsyncIdentityService.demo_resolve.
#   platformxe#31: AsyncThreadsService.add_participant(rejoin=True).
# 2026-12-28  (1.28.0, pending) platformxe#37: AsyncWorkflowsService
#   list_executions, get_execution, retry_execution, put_bundle and list_history, as
#   workflows.py.
# =============================================================================

"""Async service implementations for AsyncPlatformXeClient."""

from __future__ import annotations
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union, TYPE_CHECKING

from .ai import MODEL_CALL_OPTIONS, build_complete_body, build_extract_body, build_messages_body, build_usage_params
from .ai_tools import AI_TOOLS_PATH
from .domains import DOMAIN_BY_ID_PATH, DOMAIN_VERIFY_PATH, DOMAINS_PATH, domain_body, domain_path
from .identity import (
    DEMO_CALL_OPTIONS,
    DEMO_RESOLVE_PATH,
    dlq_list_params,
    face_match_body,
    idempotency_headers,
    liveness_body,
    resolve_body,
    verify_account_body,
    verify_business_body,
    verify_bvn_body,
    verify_nin_body,
)
from .knowledge import (
    SEARCH_CALL_OPTIONS,
    UPSERT_CALL_OPTIONS,
    build_document_ref_params,
    build_list_params,
    build_search_body,
    build_upsert_document_body,
)
from .documents import (
    CATEGORIES_PATH,
    SETTINGS_PATH,
    UNSET,
    build_process_override_body,
    build_request_override_body,
    category_body,
    category_key_params,
    category_list_params,
    check_deprecated_list_folders,
    folder_owner_params,
)
from .events import (
    EVENT_LOG_PATH,
    EVENT_SUBSCRIPTIONS_PATH,
    EVENT_SUBSCRIPTION_BY_ID_PATH,
    EVENT_SUBSCRIPTION_REPLAY_PATH,
    EVENTS_INGEST_PATH,
    build_create_subscription_body,
    build_event_log_params,
    build_ingest_body,
    build_replay_body,
    subscription_path,
)
from .vision import analyze_room_call_options, build_analyze_room_body, idempotency_headers
from .call_options import slow_once
from .paths import fill_path
from .messaging import email_call_options
from .permissions import federation_call_options, given_filters
from .workflows import (
    WORKFLOW_BY_ID_PATH, WORKFLOW_EVENT_OUTCOMES_PATH, WORKFLOW_EXECUTION_BY_ID_PATH, WORKFLOW_EXECUTION_RETRY_PATH, WORKFLOW_EXECUTIONS_PATH,
    WORKFLOW_BUNDLE_PATH, WORKFLOW_HISTORY_PATH, WORKFLOWS_PATH, bundle_request,
    customer_call, customer_query_params, dry_run_request_body, evaluate_request_body, event_outcome_query_params, execution_query_params,
    history_query_params, list_query_params,
    require_workflow_id,
)
from .pdf import PDF_GENERATE_PATH, build_generate_body, generation_call_options
from .qr import QR_BATCH_PATH, build_batch_body
from .storage import (
    BATCH_UPLOAD_PATH, BATCH_UPLOAD_SECONDS, FILE_BY_ID_PATH, FILES_PATH, REGISTER_PATH, SIGN_UPLOAD_PATH, UPLOAD_PATH,
    batch_upload_body, register_body, register_call_options, sign_upload_body, upload_body, upload_call_options,
)
from .templates import template_send_body
from .billing import INVOICES_PATH, build_invoice_list_params, invoice_path
from .license import LICENSE_PATH
from .webhooks import (
    WEBHOOKS_PATH, WEBHOOK_BY_ID_PATH, WEBHOOK_ROTATE_PATH, WEBHOOK_TEST_PATH,
    WEBHOOK_DELIVERIES_PATH, WEBHOOK_DISPATCH_PATH, build_create_body,
    build_dispatch_body, build_page_params, redeliver_path, webhook_path,
)

if TYPE_CHECKING:
    from ..client import AsyncPlatformXeClient


class AsyncPermissionsService:
    """Async permissions service — RBAC, ABAC, ReBAC, Federation."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def check(self, admin_id: str, path: str, action: str, resource: Optional[Dict] = None, context: Optional[Dict] = None, actor: Optional[Dict] = None) -> Dict[str, Any]:
        """``resource``, ``actor`` and ``context`` are what policy conditions read. ``actor.id`` is always ``admin_id``."""
        body: Dict[str, Any] = {
            "adminId": admin_id, "path": path, "action": action,
            "resource": resource, "context": context,
        }
        if actor is not None:
            body["actor"] = actor
        return await self._client.post("/api/v1/permissions/check", json=body)

    async def check_batch(self, checks: List[Dict]) -> List[Dict[str, Any]]:
        """The results in request order: the route answers a bare list."""
        return await self._client.post("/api/v1/permissions/check-batch", json={"checks": checks})  # type: ignore[return-value]

    async def resolve(self, admin_id: str) -> Dict[str, Any]:
        """Resolved capabilities for an admin.

        The result carries ``deniedCapabilities`` (``path:action`` of every live DENY override). A local
        evaluator MUST refuse any request one covers (same action, same path or a sub-path,
        case-insensitive, trailing '/' ignored; an entry with a ``*`` covers every path that starts with the
        text before it) before using ``capabilities``, which may still hold role
        wildcards a deny overrides.

        It holds no resource policies and no relationships, and a module entry in ``permissions`` may have
        ``conditions`` that limit it. Only ``check`` gives the full answer.
        """
        return await self._client.get(fill_path("/api/v1/permissions/resolve/{adminId}", adminId=admin_id))

    async def list_roles(self) -> List[Dict[str, Any]]:
        return await self._client.get("/api/v1/permissions/roles")

    async def create_role(self, name: str, description: Optional[str] = None, model: str = "SIMPLE") -> Dict[str, Any]:
        return await self._client.post("/api/v1/permissions/roles", json={
            "name": name, "description": description, "model": model,
        })

    async def get_role(self, role_id: str) -> Dict[str, Any]:
        return await self._client.get(fill_path("/api/v1/permissions/roles/{id}", id=role_id))

    async def update_role(self, role_id: str, name: Optional[str] = None, description: Optional[str] = None) -> Dict[str, Any]:
        body: Dict[str, Any] = {}
        if name is not None:
            body["name"] = name
        if description is not None:
            body["description"] = description
        return await self._client.patch(fill_path("/api/v1/permissions/roles/{id}", id=role_id), json=body)

    async def delete_role(self, role_id: str) -> Dict[str, Any]:
        return await self._client.delete(fill_path("/api/v1/permissions/roles/{id}", id=role_id))

    async def get_role_capabilities(self, role_id: str) -> List[str]:
        """The role's ``path:action`` strings."""
        return await self._client.get(fill_path("/api/v1/permissions/roles/{id}/capabilities", id=role_id))

    async def set_role_capabilities(self, role_id: str, capabilities: List[str]) -> Dict[str, Any]:
        """Replace the role's capabilities. The API answers ``{"success": True}`` alone."""
        return await self._client.put(fill_path("/api/v1/permissions/roles/{id}/capabilities", id=role_id), json={"capabilities": capabilities})

    async def get_role_module_permissions(self, role_id: str) -> List[Dict[str, Any]]:
        """One ``{moduleId, actions}`` for each module, without its conditions."""
        return await self._client.get(fill_path("/api/v1/permissions/roles/{id}/modules", id=role_id))

    async def set_role_module_permissions(self, role_id: str, modules: List[Dict]) -> Dict[str, Any]:
        """Replace the role's modules. Each entry is ``{moduleId, actions}``; any other field is refused (400).

        The API answers ``{"success": True}`` alone.
        """
        return await self._client.put(fill_path("/api/v1/permissions/roles/{id}/modules", id=role_id), json={"modules": modules})

    async def list_overrides(self, admin_id: str) -> List[Dict[str, Any]]:
        return await self._client.get(fill_path("/api/v1/permissions/overrides/{adminId}", adminId=admin_id))

    async def create_override(self, admin_id: str, path: str, action: str, effect: str, reason: str, expires_at: Optional[str] = None, replace: bool = False) -> Dict[str, Any]:
        """Create or replace the one override for (admin_id, path, action).

        The API answers 201 on create and 200 when it replaced the existing override. A GRANT over a
        live DENY is refused (409 OVERRIDE_DENY_ACTIVE) unless ``replace=True``; a DENY over a live DENY
        keeps the later expiry (no expiry wins). ``path`` names one path: a ``*`` is refused (400), and a DENY
        already covers every path below its own. A GRANT that a live DENY on another path covers is refused with the
        same 409, ``replace`` or not: delete that DENY first. ``expires_at`` is an ISO 8601 time with a zone, in the
        future; leave it out for an override that does not expire.
        """
        body: Dict[str, Any] = {
            "adminId": admin_id, "path": path, "action": action,
            "effect": effect, "reason": reason, "expiresAt": expires_at,
        }
        if replace:
            body["replace"] = True
        return await self._client.post("/api/v1/permissions/overrides", json=body)

    async def delete_override(self, override_id: str) -> Dict[str, Any]:
        return await self._client.delete(fill_path("/api/v1/permissions/overrides/remove/{id}", id=override_id))

    async def list_assignments(self, role_id: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None) -> Dict[str, Any]:
        """A page of who holds a role in this organization, by person: ``{"assignments": [...], "pagination": {"limit", "offset", "hasMore", "nextOffset"}}``.

        ``role_id``: only those who hold this role. ``limit`` is 50 unless given and at most 200.
        """
        params = given_filters({"roleId": role_id, "limit": str(limit) if limit else None, "offset": str(offset) if offset else None})
        return await self._client.get("/api/v1/permissions/assignments", params=params)

    async def get_assignment(self, admin_id: str) -> Dict[str, Any]:
        """The role a person holds: ``{adminId, roleId, roleName, federationGroupId, createdAt, updatedAt}``. 404 when they hold none.

        ``federationGroupId`` is the federation group whose push gave it. None when this organization gave it itself, and
        for a role pushed before the group was recorded (up to December 2026), which only ``delete_assignment`` ends.
        """
        return await self._client.get(fill_path("/api/v1/permissions/assignments/{adminId}", adminId=admin_id))

    async def set_assignment(self, admin_id: str, role_id: str, reason: Optional[str] = None) -> Dict[str, Any]:
        """Give a person one of this organization's roles, in place of the one they hold: a person holds one.

        Sent again, it changes nothing. The role is this organization's own from then on, also when a federation group
        had given it: a push leaves it alone. When it could not be sent, PlatformXeError is raised, fail_open or not.
        """
        body = {"roleId": role_id} if reason is None else {"roleId": role_id, "reason": reason}
        return await self._client.put(fill_path("/api/v1/permissions/assignments/{adminId}", adminId=admin_id), json=body, fail_open=False)

    async def delete_assignment(self, admin_id: str, reason: Optional[str] = None) -> Dict[str, Any]:
        """Take a person's role away, whoever gave it: ``{"deleted": False}`` when they held none.

        One a federation group gave comes back with the next push that names the person: to keep it from them, give them
        a role of this organization's own. Taking it off the accepted roles takes it from everyone. When it could not be sent, PlatformXeError is raised, fail_open or not.
        """
        return await self._client.delete(
            fill_path("/api/v1/permissions/assignments/{adminId}", adminId=admin_id), json=None if reason is None else {"reason": reason}, fail_open=False)

    async def list_policies(self) -> Dict[str, Any]:
        return await self._client.get("/api/v1/permissions/policies")

    async def create_policy(self, path: str, action: str, condition: Dict, effect: str, priority: int = 0, description: Optional[str] = None) -> Dict[str, Any]:
        return await self._client.post("/api/v1/permissions/policies", json={
            "path": path, "action": action, "condition": condition,
            "effect": effect, "priority": priority, "description": description,
        })

    async def update_policy(self, policy_id: str, **kwargs: Any) -> Dict[str, Any]:
        """Change any of path, action, condition, effect, priority, description and is_active; another name is refused (400)."""
        if "is_active" in kwargs:
            kwargs["isActive"] = kwargs.pop("is_active")
        return await self._client.patch(fill_path("/api/v1/permissions/policies/{id}", id=policy_id), json=kwargs)

    async def delete_policy(self, policy_id: str) -> Dict[str, Any]:
        return await self._client.delete(fill_path("/api/v1/permissions/policies/{id}", id=policy_id))

    async def list_relationships(self, **params: Any) -> Dict[str, Any]:
        """A page of tuples, newest first: ``{"relationships": [...], "pagination": {"limit", "offset", "hasMore", "nextOffset"}}``.

        Filters: ``objectNamespace``, ``objectId``, ``relation``, ``subjectNamespace``, ``subjectId``. ``limit`` is 50
        unless given and at most 100.
        """
        return await self._client.get("/api/v1/permissions/relationships", params=given_filters(params))

    async def update_relationships(self, operations: List[Dict]) -> Dict[str, Any]:
        """Apply a batch, all or nothing. Each operation is ``{"action": "WRITE" or "DELETE", "tuple": {...}}``.

        A tuple has ``objectNamespace``, ``objectId``, ``relation``, ``subjectNamespace``, ``subjectId`` and, optionally,
        ``subjectRelation``.
        """
        return await self._client.post("/api/v1/permissions/relationships", json=operations)

    async def register_module(self, id: str, app: str, name: str, paths: List[str], description: Optional[str] = None) -> Dict[str, Any]:
        """Register a module, or update one your organization registered. The ``id`` is kept as sent; a new one
        that differs only in case from another of yours is refused (409).
        A check on a FULL role matches the ``id`` as registered, or all in lower case."""
        return await self._client.post("/api/v1/permissions/modules", json={
            "id": id, "app": app, "name": name, "paths": paths, "description": description,
        })

    async def list_modules(self) -> Dict[str, Any]:
        """``{"modules": [...]}``. ``actions`` are what a role can be given on the module, ``paths`` what it was registered with."""
        return await self._client.get("/api/v1/permissions/modules")

    async def get_audit_logs(self, admin_id: Optional[str] = None, path: Optional[str] = None, page: Optional[int] = None, limit: Optional[int] = None, action: Optional[str] = None, allowed: Optional[bool] = None, from_date: Optional[str] = None, to_date: Optional[str] = None) -> Dict[str, Any]:
        """A page of permission decisions, newest first: ``{"logs": [...], "pagination": {"page", "limit", "hasMore"}}``.

        ``limit`` is 20 unless given and at most 200. ``from_date`` and ``to_date`` are ISO 8601.
        """
        params = given_filters({
            "adminId": admin_id, "path": path, "action": action,
            "allowed": None if allowed is None else "true" if allowed else "false",
            "from": from_date, "to": to_date, "page": str(page) if page else None, "limit": str(limit) if limit else None,
        })
        return await self._client.get("/api/v1/permissions/audit", params=params)

    async def list_change_logs(self, entity_type: Optional[str] = None, entity_id: Optional[str] = None, changed_by: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None, from_date: Optional[str] = None, to_date: Optional[str] = None) -> Dict[str, Any]:
        """A page of the change log, newest first: ``{"logs": [...], "pagination": {"limit", "offset", "hasMore", "nextOffset"}}``.

        ``entity_type`` is role, capability, module, override, policy, assignment, relationship,
        module_registration or federation_membership.
        ``limit`` is 50 unless given and at most 200. ``from_date`` and ``to_date`` are ISO 8601.
        """
        params = given_filters({
            "entityType": entity_type, "entityId": entity_id, "changedBy": changed_by, "from": from_date, "to": to_date,
            "limit": str(limit) if limit else None, "offset": str(offset) if offset else None,
        })
        return await self._client.get("/api/v1/permissions/audit/changes", params=params)

    async def export_audit(self, from_date: Optional[str] = None, to_date: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None) -> Dict[str, Any]:
        """Decisions and changes together: ``{"decisions": [...], "changes": [...], "pagination": {"hasMore", "nextOffset", ...}}``.

        ``limit`` counts each list and is 10,000 unless given, the most there is.
        """
        params = given_filters({
            "from": from_date, "to": to_date,
            "limit": str(limit) if limit else None, "offset": str(offset) if offset else None,
        })
        return await self._client.get("/api/v1/permissions/audit/export", params=params)

    async def shadow_check(self, admin_id: str, path: str, action: str, local_decision: bool, context: Optional[Dict] = None, resource: Optional[Dict] = None, actor: Optional[Dict] = None) -> Dict[str, Any]:
        """Compares ``local_decision`` with the server's. Send the attributes ``check`` would be sent, or policies are read without them."""
        body: Dict[str, Any] = {
            "adminId": admin_id, "path": path, "action": action,
            "localDecision": local_decision, "context": context,
        }
        if resource is not None:
            body["resource"] = resource
        if actor is not None:
            body["actor"] = actor
        return await self._client.post("/api/v1/permissions/shadow-check", json=body)

    # Federation

    async def create_federation_group(self, name: str) -> Dict[str, Any]:
        return await self._client.post("/api/v1/permissions/federation/groups", json={"name": name})

    async def list_federation_groups(self) -> List[Dict[str, Any]]:
        """The groups this organization owns, without their members (``get_federation_group`` has them)."""
        return await self._client.get("/api/v1/permissions/federation/groups")

    async def get_federation_group(self, group_id: str) -> Dict[str, Any]:
        return await self._client.get(fill_path("/api/v1/permissions/federation/groups/{id}", id=group_id))

    async def delete_federation_group(self, group_id: str) -> Dict[str, Any]:
        return await self._client.delete(fill_path("/api/v1/permissions/federation/groups/{id}", id=group_id))

    async def add_federation_member(self, group_id: str, organization_id: str, prefix: str) -> Dict[str, Any]:
        """Invite an organization into the group (owner only). Status: INVITED."""
        return await self._client.post(fill_path("/api/v1/permissions/federation/groups/{id}/members", id=group_id), json={
            "organizationId": organization_id, "prefix": prefix,
        })

    async def accept_federation_membership(
        self, group_id: str, accepted_roles: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Accept this organization's invitation to a federation group.

        Call with the invited organization's own API key: the caller's
        organization is the one accepted. Returns the ``ACTIVE`` membership.
        ``accepted_roles`` names the roles the group may give in it, compared
        exactly: None for any role, ``[]`` for none.
        """
        body: Dict[str, Any] = {} if accepted_roles is None else {"acceptedRoles": accepted_roles}
        return await self._client.post(fill_path("/api/v1/permissions/federation/groups/{id}/members/accept", id=group_id), json=body, fail_open=False)

    async def get_federation_accepted_roles(self, group_id: str) -> Dict[str, Any]:
        """The roles this organization accepts from the group: ``{groupId, status, acceptedRoles}`` (None: any role, ``[]``: none).

        When it could not be read, PlatformXeError is raised, fail_open or not.
        """
        return await self._client.get(fill_path("/api/v1/permissions/federation/groups/{id}/members/accepted-roles", id=group_id), fail_open=False)

    async def set_federation_accepted_roles(self, group_id: str, accepted_roles: Optional[List[str]]) -> Dict[str, Any]:
        """Choose the roles this organization accepts from the group: their names, None for any role, or ``[]`` for none.

        Only the member itself can choose, never the owner. A role the group gave that is no longer accepted is taken
        back at once: ``takenBack`` says from how many people. One that becomes accepted is given by the next push. When
        it could not be sent, PlatformXeError is raised, fail_open or not: the choice may not have changed.
        """
        return await self._client.put(fill_path("/api/v1/permissions/federation/groups/{id}/members/accepted-roles", id=group_id), json={
            "acceptedRoles": accepted_roles,
        }, fail_open=False)

    async def remove_federation_member(self, group_id: str, organization_id: str) -> Dict[str, Any]:
        """Remove a membership; pass your own org id to leave or decline."""
        return await self._client.delete(fill_path("/api/v1/permissions/federation/groups/{id}/members", id=group_id), params={"organizationId": organization_id})

    async def pull_federation_modules(
        self, group_id: str, target_org_id: Optional[str] = None
    ) -> Union[Dict[str, Any], List[Dict[str, Any]]]:
        """Count and log the modules a member has registered; nothing is copied.

        With ``target_org_id`` the answer is one ``{targetOrgId, modulesCount, durationMs}``. Without it, a list with
        one for each accepted member; a member that failed has ``error``.
        """
        return await self._client.post(fill_path("/api/v1/permissions/federation/groups/{id}/pull", id=group_id), json={"targetOrgId": target_org_id})

    async def push_federation_permissions(self, group_id: str, admin_ids: List[str], target_org_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Mirror people's roles, in one member or in every accepted member: each gets the role of the same name as theirs in the group owner.

        One the group gave before is replaced, or taken back when they hold none any more. ``assignmentsCount`` 0: this organization gives them no role, also for an id nobody has. A role
        this group did not give is left alone, and people who are not named are not touched. Answers one
        ``{adminId, targetOrgId, assignmentsCount, roleCreated, durationMs}`` for each person and member, with ``error`` when it
        failed or they keep such a role (``ROLE_ALREADY_HELD: ...``, ``ROLE_NOT_FROM_GROUP: ...``, ``ROLE_NOT_ACCEPTED: ...``, ``SYSTEM_ROLE_REFUSED: ...``,
        ``MEMBER_NOT_FOUND: ...``, ``PUSH_FAILED: ...``): read it on every entry, for one member too.
        ``takenBack`` with an ``error``: the role the group had given was taken back all the same.
        ``roleCreated``: the member had no role of that name, and one was made there with no permissions.
        At most 50 people. It waits at least 65 s and is sent once: after a timeout PlatformXeError is raised, fail_open or not, and it may
        have been applied, so look at ``get_federation_status`` before sending it again.
        """
        return await self._client.post(fill_path("/api/v1/permissions/federation/groups/{id}/push", id=group_id), json={
            "adminIds": admin_ids, "targetOrgId": target_org_id,
        }, retries=0, **federation_call_options(self._client))

    async def get_federation_status(self, group_id: str) -> Dict[str, Any]:
        """The group, its members and its 20 latest pulls and pushes: ``{group, members, recentSyncs}``."""
        return await self._client.get(fill_path("/api/v1/permissions/federation/groups/{id}/status", id=group_id))


class AsyncIdentityDlqService:
    """Async twin of IdentityDlqService (identity verification dead-letter queue)."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def list(
        self,
        unreplayed_only: bool = False,
        subject_id: Optional[str] = None,
        kind: Optional[str] = None,
        country_code: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> Dict[str, Any]:
        return await self._client.get(
            "/api/v1/identity/dlq",
            params=dlq_list_params(unreplayed_only, subject_id, kind, country_code, limit, offset),
        )

    async def stats(self) -> Dict[str, Any]:
        return await self._client.get("/api/v1/identity/dlq/stats")

    async def get(self, dlq_id: str) -> Dict[str, Any]:
        return await self._client.get(f"/api/v1/identity/dlq/{dlq_id}")

    async def replay(self, dlq_id: str, idempotency_key: Optional[str] = None) -> Dict[str, Any]:
        """Async IdentityDlqService.replay (identity.py): same answer and errors
        (409 REPLAY_IN_PROGRESS, 500 when the replay did not complete)."""
        return await self._client.post(
            f"/api/v1/identity/dlq/{dlq_id}/replay",
            json={},
            headers=idempotency_headers(idempotency_key),
        )


class AsyncIdentityService:
    """Async identity service — resolve, verify, lookup, KYC, biometrics, DLQ."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client
        self.dlq = AsyncIdentityDlqService(client)

    async def resolve(
        self,
        type: str,
        value: str,
        resolve_linked: bool = False,
        consent_reference: str = "",
        consent_obtained_at: str = "",
        *,
        purpose: str,
    ) -> Dict[str, Any]:
        """Async twin of IdentityService.resolve (``purpose`` required, ``resolve_linked`` False by default, 1.12.0)."""
        return await self._client.post("/api/v1/identity/resolve", json=resolve_body(
            type, value, purpose, resolve_linked, consent_reference, consent_obtained_at,
        ))

    async def verify(
        self,
        type: str,
        value: str,
        first_name: str,
        last_name: str,
        date_of_birth: Optional[str] = None,
        supporting_nin: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Async twin of IdentityService.verify (``supporting_nin``: PASSPORT only)."""
        body: Dict[str, Any] = {
            "type": type, "value": value,
            "matchAgainst": {"firstName": first_name, "lastName": last_name},
        }
        if date_of_birth:
            body["matchAgainst"]["dateOfBirth"] = date_of_birth
        if supporting_nin is not None:
            body["supporting"] = {"nin": supporting_nin}
        return await self._client.post("/api/v1/identity/verify", json=body)

    async def lookup(self, type: str, value: str, purpose: str, consent_reference: str) -> Dict[str, Any]:
        """Raw registry lookup (v1.10.0): purpose and consent reference required."""
        return await self._client.get(
            "/api/v1/identity/lookup",
            params={"type": type, "value": value, "purpose": purpose, "consentReference": consent_reference},
        )

    async def demo_resolve(self, type: str, value: str) -> Dict[str, Any]:
        """Async twin of IdentityService.demo_resolve (three calls a day for each IP address)."""
        return await self._client.post(DEMO_RESOLVE_PATH, json={"type": type, "value": value}, **DEMO_CALL_OPTIONS)

    async def providers(self) -> Dict[str, Any]:
        return await self._client.get("/api/v1/identity/providers")

    async def providers_health(self) -> Dict[str, Any]:
        return await self._client.get("/api/v1/identity/providers/health")

    async def verify_bvn(
        self,
        subject_id: str,
        bvn: str,
        first_name: str,
        last_name: str,
        date_of_birth: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        return await self._client.post(
            "/api/v1/identity/verify-bvn",
            json=verify_bvn_body(subject_id, bvn, first_name, last_name, date_of_birth),
            headers=idempotency_headers(idempotency_key),
        )

    async def verify_nin(
        self,
        subject_id: str,
        nin: str,
        first_name: str,
        last_name: str,
        date_of_birth: str,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Async twin of IdentityService.verify_nin (date_of_birth required)."""
        return await self._client.post(
            "/api/v1/identity/verify-nin",
            json=verify_nin_body(subject_id, nin, first_name, last_name, date_of_birth),
            headers=idempotency_headers(idempotency_key),
        )

    async def verify_account(
        self,
        subject_id: str,
        account_number: str,
        bank_code: str,
        first_name: str,
        last_name: str,
        threshold: Optional[float] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        return await self._client.post(
            "/api/v1/identity/verify-account",
            json=verify_account_body(subject_id, account_number, bank_code, first_name, last_name, threshold),
            headers=idempotency_headers(idempotency_key),
        )

    async def verify_business(
        self,
        subject_id: str,
        registration_type: str,
        registration_number: str,
        expected_name: str,
        tin: Optional[str] = None,
        threshold: Optional[float] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Async twin of IdentityService.verify_business (business:verify)."""
        return await self._client.post(
            "/api/v1/identity/verify-business",
            json=verify_business_body(
                subject_id, registration_type, registration_number, expected_name, tin, threshold,
            ),
            headers=idempotency_headers(idempotency_key),
        )

    async def liveness(
        self,
        subject_id: str,
        image_url: Optional[str] = None,
        image_base64: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        image_content_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        return await self._client.post(
            "/api/v1/identity/liveness",
            json=liveness_body(subject_id, image_url, image_base64, image_content_type),
            headers=idempotency_headers(idempotency_key),
        )

    async def face_match(
        self,
        subject_id: str,
        selfie_url: Optional[str] = None,
        selfie_base64: Optional[str] = None,
        reference_url: Optional[str] = None,
        reference_base64: Optional[str] = None,
        threshold: Optional[float] = None,
        idempotency_key: Optional[str] = None,
        reference_verification_id: Optional[str] = None,
        selfie_content_type: Optional[str] = None,
        reference_content_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Async twin of IdentityService.face_match (reference_verification_id
        compares with a verified NIN check's registry photo)."""
        return await self._client.post(
            "/api/v1/identity/face-match",
            json=face_match_body(
                subject_id, selfie_url, selfie_base64, reference_url, reference_base64,
                threshold, reference_verification_id, selfie_content_type, reference_content_type,
            ),
            headers=idempotency_headers(idempotency_key),
        )

    async def get_processor(self) -> Dict[str, Any]:
        """Get the identity processor configuration."""
        return await self._client.get("/api/v1/identity/processor")

    async def update_processor(self, enabled: Optional[bool] = None, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Update the identity processor configuration."""
        body: Dict[str, Any] = {}
        if enabled is not None:
            body["enabled"] = enabled
        if config is not None:
            body["config"] = config
        return await self._client.put("/api/v1/identity/processor", json=body)


class AsyncMessagingService:
    """Async messaging service — email, SMS, WhatsApp."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def send_email(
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

        ``queued`` / ``deduplicated`` and the not-accepted errors
        (``EMAIL_RATE_LIMITED``, ``EMAIL_NOT_ACCEPTED``,
        ``EMAIL_PROVIDER_UNAVAILABLE``, each with ``retry_after``, never
        re-sent by the client) are as for the sync ``send_email``.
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
        return await self._client.post(
            "/api/v1/messaging/email/send", json=body, **email_call_options(self._client, attachments))

    async def send_sms(self, to: str, message: str, region_code: Optional[str] = None) -> Dict[str, Any]:
        body: Dict[str, Any] = {"to": to, "message": message}
        if region_code:
            body["regionCode"] = region_code
        return await self._client.post("/api/v1/messaging/sms", json=body)

    async def send_whatsapp(self, to: str, template_id: Optional[str] = None, message: Optional[str] = None, phone_number_id: Optional[str] = None) -> Dict[str, Any]:
        body: Dict[str, Any] = {"to": to}
        if template_id:
            body["templateId"] = template_id
        if message:
            body["message"] = message
        if phone_number_id:
            body["phoneNumberId"] = phone_number_id
        return await self._client.post("/api/v1/messaging/whatsapp", json=body)

    async def build_whatsapp_link(self, to: str, message: Optional[str] = None) -> Dict[str, Any]:
        """Async twin of MessagingService.build_whatsapp_link (nothing is sent)."""
        body: Dict[str, Any] = {"to": to}
        if message is not None:
            body["message"] = message
        return await self._client.post("/api/v1/messaging/whatsapp/link", json=body)

    async def whatsapp_health(self) -> Dict[str, Any]:
        """Async twin of MessagingService.whatsapp_health (the caller's own recent failures)."""
        return await self._client.get("/api/v1/messaging/whatsapp/health")

    async def email_health(self) -> Dict[str, Any]:
        """Async twin of MessagingService.email_health (chain positions for a key with an organisation)."""
        return await self._client.get("/api/v1/messaging/email/health")

    async def sms_health(self) -> Dict[str, Any]:
        return await self._client.get("/api/v1/messaging/sms/health")

    async def queue_stats(self) -> Dict[str, Any]:
        """The email retry queue by status, for the key's organisation (see the sync ``queue_stats``)."""
        return await self._client.get("/api/v1/messaging/queue/stats")

    async def process_queue(self) -> Dict[str, Any]:
        """Process the email retry queue now: platform keys only (a key with an organisation gets 403 FORBIDDEN)."""
        return await self._client.post("/api/v1/messaging/queue/process")

    async def get_processor(self) -> Dict[str, Any]:
        """Get the messaging processor configuration."""
        return await self._client.get("/api/v1/messaging/processor")

    async def update_processor(self, enabled: Optional[bool] = None, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Update the messaging processor configuration."""
        body: Dict[str, Any] = {}
        if enabled is not None:
            body["enabled"] = enabled
        if config is not None:
            body["config"] = config
        return await self._client.put("/api/v1/messaging/processor", json=body)


class AsyncWebhooksService:
    """Async webhooks service — CRUD, rotate, test, v2 recipient endpoints,
    dispatch, deliveries. Reuses webhooks.py's builders and path templates."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def list(
        self,
        recipient_ref: Optional[str] = None,
        limit: Optional[int] = None,
        page: Optional[int] = None,
    ) -> Dict[str, Any]:
        return await self._client.get(WEBHOOKS_PATH, params=build_page_params(recipient_ref, limit, page))

    async def create(
        self,
        name: str,
        url: str,
        events: List[str],
        engine_version: Optional[int] = None,
        recipient_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        return await self._client.post(
            WEBHOOKS_PATH, json=build_create_body(name, url, events, engine_version, recipient_ref)
        )

    async def get(self, webhook_id: str) -> Dict[str, Any]:
        return await self._client.get(webhook_path(WEBHOOK_BY_ID_PATH, webhook_id))

    async def update(self, webhook_id: str, **kwargs: Any) -> Dict[str, Any]:
        return await self._client.patch(webhook_path(WEBHOOK_BY_ID_PATH, webhook_id), json=kwargs)

    async def delete(self, webhook_id: str) -> Dict[str, Any]:
        return await self._client.delete(webhook_path(WEBHOOK_BY_ID_PATH, webhook_id))

    async def rotate_secret(self, webhook_id: str) -> Dict[str, Any]:
        return await self._client.post(webhook_path(WEBHOOK_ROTATE_PATH, webhook_id))

    async def test(self, webhook_id: str) -> Dict[str, Any]:
        return await self._client.post(webhook_path(WEBHOOK_TEST_PATH, webhook_id))

    async def dispatch(
        self,
        recipient_ref: str,
        event_type: str,
        event_id: str,
        data: Optional[Dict[str, Any]],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Same request as WebhooksService.dispatch (a None data is sent as {})."""
        return await self._client.post(
            WEBHOOK_DISPATCH_PATH,
            json=build_dispatch_body(recipient_ref, event_type, event_id, data),
            headers=idempotency_headers(idempotency_key),
        )

    async def deliveries(
        self, webhook_id: str, limit: Optional[int] = None, page: Optional[int] = None
    ) -> Dict[str, Any]:
        return await self._client.get(
            webhook_path(WEBHOOK_DELIVERIES_PATH, webhook_id), params=build_page_params(None, limit, page)
        )

    async def redeliver(self, delivery_id: str) -> Dict[str, Any]:
        return await self._client.post(redeliver_path(delivery_id))


class AsyncTemplatesService:
    """Async templates service — CRUD, render, send."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def list(self) -> Dict[str, Any]:
        return await self._client.get("/api/v1/templates")

    async def create(self, name: str, subject: str, html: str, **kwargs: Any) -> Dict[str, Any]:
        return await self._client.post("/api/v1/templates", json={"name": name, "subject": subject, "html": html, **kwargs})

    async def get(self, template_id: str) -> Dict[str, Any]:
        return await self._client.get(f"/api/v1/templates/{template_id}")

    async def update(self, template_id: str, **kwargs: Any) -> Dict[str, Any]:
        return await self._client.patch(f"/api/v1/templates/{template_id}", json=kwargs)

    async def delete(self, template_id: str) -> Dict[str, Any]:
        return await self._client.delete(f"/api/v1/templates/{template_id}")

    async def render(self, template_id: str, variables: Dict[str, Any]) -> Dict[str, Any]:
        return await self._client.post(f"/api/v1/templates/{template_id}/render", json={"variables": variables})

    async def send(
        self,
        template_id: str,
        to: Union[str, List[str]],
        variables: Optional[Dict[str, Any]] = None,
        *,
        no_queue: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """As the sync ``templates.send`` (``no_queue`` included)."""
        return await self._client.post(f"/api/v1/templates/{template_id}/send", json=template_send_body(to, variables, no_queue))


class AsyncStorageService:
    """Async storage service — media file uploads and management."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    # Media — direct uploads

    async def upload_file(
        self,
        file_path: Union[str, Path],
        *,
        module: str,
        entity_id: str,
        category: Optional[str] = None,
        content_type: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """As the sync ``storage.upload_file``."""
        body = upload_body(file_path, module, entity_id, category, content_type, metadata)
        return await self._client.post(UPLOAD_PATH, json=body, **upload_call_options(self._client, idempotency_key))

    async def batch_upload(
        self,
        file_paths: Sequence[Union[str, Path]],
        *,
        module: str,
        entity_id: str,
        category: Optional[str] = None,
    ) -> Dict[str, Any]:
        """As the sync ``storage.batch_upload``."""
        body = batch_upload_body(file_paths, module, entity_id, category)
        return await self._client.post(BATCH_UPLOAD_PATH, json=body, **slow_once(self._client, BATCH_UPLOAD_SECONDS))

    # Media — signed upload flow

    async def sign_upload(
        self,
        filename: str,
        content_type: str,
        *,
        module: Optional[str] = None,
        entity_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """As the sync ``storage.sign_upload``."""
        return await self._client.post(SIGN_UPLOAD_PATH, json=sign_upload_body(filename, content_type, module, entity_id))

    async def register_url(
        self,
        url: str,
        filename: str,
        file_size: int,
        content_type: str,
        *,
        storage_path: Optional[str] = None,
        module: Optional[str] = None,
        entity_id: Optional[str] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        duration: Optional[float] = None,
        format: Optional[str] = None,
        source_probed: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """As the sync ``storage.register_url``."""
        return await self._client.post(REGISTER_PATH, json=register_body(
            url, filename, file_size, content_type, storage_path, module, entity_id, width, height, duration, format,
            source_probed,
        ), **register_call_options(self._client))

    async def list_files(self, module: str, entity_id: str) -> Dict[str, Any]:
        """As the sync ``storage.list_files``."""
        return await self._client.get(FILES_PATH, params={"module": module, "entityId": entity_id})

    async def get_file(self, file_id: str) -> Dict[str, Any]:
        return await self._client.get(fill_path(FILE_BY_ID_PATH, id=file_id))

    async def delete_file(self, file_id: str) -> Dict[str, Any]:
        return await self._client.delete(fill_path(FILE_BY_ID_PATH, id=file_id))

    async def reorder_files(self, file_ids: List[str]) -> Dict[str, Any]:
        """PATCH /api/v1/storage/media/files/reorder (the route takes PATCH only)."""
        return await self._client.patch("/api/v1/storage/media/files/reorder", json={"fileIds": file_ids})

    async def get_processor(self) -> Dict[str, Any]:
        """Get the storage processor configuration."""
        return await self._client.get("/api/v1/storage/processor")

    async def update_processor(self, enabled: Optional[bool] = None, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Update the storage processor configuration."""
        body: Dict[str, Any] = {}
        if enabled is not None:
            body["enabled"] = enabled
        if config is not None:
            body["config"] = config
        return await self._client.put("/api/v1/storage/processor", json=body)


class AsyncDocumentCategoriesService:
    """Async DocumentCategoriesService (documents.py): same calls and errors."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def list(self, include_inactive: bool = False) -> Dict[str, Any]:
        return await self._client.get(CATEGORIES_PATH, params=category_list_params(include_inactive))

    async def create(
        self,
        key: str,
        label: str,
        *,
        description: Optional[str] = None,
        sort_order: Optional[int] = None,
        color: Optional[str] = None,
        retention_type: Optional[str] = None,
        retention_days: Optional[int] = None,
        deletable_by: Optional[str] = None,
        requires_override: Optional[bool] = None,
        requires_witness: Optional[bool] = None,
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {"key": key}
        body.update(category_body({
            "label": label, "description": description, "sort_order": sort_order,
            "color": color, "retention_type": retention_type,
            "retention_days": retention_days, "deletable_by": deletable_by,
            "requires_override": requires_override, "requires_witness": requires_witness,
        }, send_none=False))
        return await self._client.post(CATEGORIES_PATH, json=body)

    async def update(
        self,
        key: str,
        *,
        label: Any = UNSET,
        description: Any = UNSET,
        sort_order: Any = UNSET,
        color: Any = UNSET,
        is_active: Any = UNSET,
        retention_type: Any = UNSET,
        retention_days: Any = UNSET,
        deletable_by: Any = UNSET,
        requires_override: Any = UNSET,
        requires_witness: Any = UNSET,
    ) -> Dict[str, Any]:
        body = category_body({
            "label": label, "description": description, "sort_order": sort_order,
            "color": color, "is_active": is_active, "retention_type": retention_type,
            "retention_days": retention_days, "deletable_by": deletable_by,
            "requires_override": requires_override, "requires_witness": requires_witness,
        }, send_none=True)
        return await self._client.patch(CATEGORIES_PATH, json=body, params=category_key_params(key))

    async def deactivate(self, key: str) -> Dict[str, Any]:
        return await self._client.delete(CATEGORIES_PATH, params=category_key_params(key))


class AsyncDocumentSettingsService:
    """Async DocumentSettingsService (documents.py)."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def get(self) -> Dict[str, Any]:
        return await self._client.get(SETTINGS_PATH)

    async def update(self, enforce_categories: bool) -> Dict[str, Any]:
        return await self._client.patch(SETTINGS_PATH, json={"enforceCategories": enforce_categories})


class AsyncDocumentsService:
    """Async documents service — fixed documents, folders, deletion overrides,
    and the category registry and settings."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client
        self.categories = AsyncDocumentCategoriesService(client)
        self.settings = AsyncDocumentSettingsService(client)

    async def list_documents(self, folder_id: Optional[str] = None, page: Optional[int] = None) -> Dict[str, Any]:
        params: Dict[str, str] = {}
        if folder_id:
            params["folderId"] = folder_id
        if page:
            params["page"] = str(page)
        return await self._client.get("/api/v1/storage/fixed/documents", params=params)

    async def get_document(self, document_id: str) -> Dict[str, Any]:
        return await self._client.get(f"/api/v1/storage/fixed/documents/{document_id}")

    async def create_document(self, **kwargs: Any) -> Dict[str, Any]:
        """Create a new fixed document."""
        return await self._client.post("/api/v1/storage/fixed/documents", json=kwargs)

    async def update_document(self, document_id: str, **kwargs: Any) -> Dict[str, Any]:
        """Update a fixed document."""
        return await self._client.patch(f"/api/v1/storage/fixed/documents/{document_id}", json=kwargs)

    async def delete_document(self, document_id: str) -> Dict[str, Any]:
        """Delete a fixed document. Retention-protected documents answer
        DELETE_BLOCKED — request and execute a deletion override instead."""
        return await self._client.delete(f"/api/v1/storage/fixed/documents/{document_id}")

    # Folders + overrides mirror DocumentsService (services/documents.py)
    # exactly and build their params/bodies with the SAME helpers, so the
    # sync and async clients cannot send different shapes.

    async def get_folder_by_owner(self, owner_type: str, owner_id: str) -> Dict[str, Any]:
        """Get the folder for a given owner (one folder per owner_type+owner_id)."""
        return await self._client.get(
            "/api/v1/storage/fixed/folders", params=folder_owner_params(owner_type, owner_id),
        )

    async def list_folders(self, owner_type: Optional[str] = None, owner_id: Optional[str] = None) -> Dict[str, Any]:
        """Deprecated — the API has no list-folders route. See DocumentsService.list_folders."""
        check_deprecated_list_folders(owner_type, owner_id)
        return await self.get_folder_by_owner(owner_type, owner_id)  # type: ignore[arg-type]

    async def get_folder(self, folder_id: str) -> Dict[str, Any]:
        return await self._client.get(f"/api/v1/storage/fixed/folders/{folder_id}")

    async def create_folder(self, owner_type: str, owner_id: str) -> Dict[str, Any]:
        """Create (or idempotently return) a storage folder for an owner.
        Returns {"folderId": "..."}."""
        return await self._client.post(
            "/api/v1/storage/fixed/folders", json=folder_owner_params(owner_type, owner_id),
        )

    async def request_override(
        self,
        document_id: Optional[str] = None,
        override_reason: Optional[str] = None,
        authority_reference: Optional[str] = None,
        authority_type: Optional[str] = None,
        authority_document: Optional[str] = None,
        operator_id: Optional[str] = None,
        **legacy_kwargs: Any,
    ) -> Dict[str, Any]:
        """Request a deletion override. See DocumentsService.request_override."""
        body = build_request_override_body(
            {
                "document_id": document_id,
                "override_reason": override_reason,
                "authority_reference": authority_reference,
                "authority_type": authority_type,
                "authority_document": authority_document,
                "operator_id": operator_id,
            },
            legacy_kwargs,
        )
        return await self._client.post("/api/v1/storage/fixed/overrides", json=body)

    async def process_override(
        self,
        override_id: str,
        action: Optional[str] = None,
        rejection_reason: Optional[str] = None,
        operator_id: Optional[str] = None,
        **legacy_kwargs: Any,
    ) -> Dict[str, Any]:
        """Approve, reject, witness, or execute an override. See DocumentsService.process_override."""
        body = build_process_override_body(
            {"action": action, "rejection_reason": rejection_reason, "operator_id": operator_id},
            legacy_kwargs,
        )
        return await self._client.patch(f"/api/v1/storage/fixed/overrides/{override_id}", json=body)


class AsyncWorkflowsService:
    """Async workflows service — event-driven automation."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def list(
        self,
        page: Optional[int] = None,
        limit: Optional[int] = None,
        is_active: Optional[bool] = None,
        trigger_type: Optional[str] = None,
        event_type: Optional[str] = None,
        *,
        code: Optional[str] = None,
        customer_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """A page of the caller's triggers, as WorkflowsService.list."""
        params = list_query_params(page, limit, is_active, trigger_type, event_type, code, customer_ref)
        return await self._client.get(WORKFLOWS_PATH, params=params)

    async def create(self, **kwargs: Any) -> Dict[str, Any]:
        return await self._client.post(WORKFLOWS_PATH, json=kwargs)

    async def get(self, workflow_id: str, *, customer_ref: Optional[str] = None) -> Dict[str, Any]:
        path = fill_path(WORKFLOW_BY_ID_PATH, id=require_workflow_id(workflow_id))
        return await self._client.get(path, params=customer_query_params(customer_ref))

    async def update(self, workflow_id: str, *, customer_ref: Optional[str] = None, **kwargs: Any) -> Dict[str, Any]:
        path = fill_path(WORKFLOW_BY_ID_PATH, id=require_workflow_id(workflow_id))
        return await self._client.patch(path, json=kwargs, params=customer_query_params(customer_ref))

    async def delete(self, workflow_id: str, *, customer_ref: Optional[str] = None) -> Dict[str, Any]:
        path = fill_path(WORKFLOW_BY_ID_PATH, id=require_workflow_id(workflow_id))
        return await self._client.delete(path, params=customer_query_params(customer_ref))

    async def put_bundle(
        self, revision: int, rules: Sequence[Dict[str, Any]], *, customer_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Register all of your app's rules, as WorkflowsService.put_bundle."""
        return await self._client.put(WORKFLOW_BUNDLE_PATH, **bundle_request(self._client, revision, rules, customer_ref))

    async def list_executions(
        self,
        *,
        status: Optional[str] = None,
        trigger_id: Optional[str] = None,
        event_id: Optional[str] = None,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
        customer_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Your runs, newest first, as WorkflowsService.list_executions."""
        params = execution_query_params(status, trigger_id, event_id, cursor, limit, customer_ref)
        return await self._client.get(WORKFLOW_EXECUTIONS_PATH, params=params)

    async def get_execution(self, execution_id: str, *, customer_ref: Optional[str] = None) -> Dict[str, Any]:
        """One run, as WorkflowsService.get_execution."""
        path = fill_path(WORKFLOW_EXECUTION_BY_ID_PATH, id=execution_id)
        return await self._client.get(path, params=customer_query_params(customer_ref))

    async def event_outcomes(self, *, days: Optional[int] = None, customer_ref: Optional[str] = None) -> Dict[str, Any]:
        """What became of the events you sent, as WorkflowsService.event_outcomes."""
        return await self._client.get(WORKFLOW_EVENT_OUTCOMES_PATH, params=event_outcome_query_params(days, customer_ref))

    async def retry_execution(self, execution_id: str, *, customer_ref: Optional[str] = None) -> Dict[str, Any]:
        """Retry a run, as WorkflowsService.retry_execution."""
        return await self._client.post(
            fill_path(WORKFLOW_EXECUTION_RETRY_PATH, id=execution_id),
            **slow_once(self._client), **customer_call(customer_ref))

    async def list_history(
        self, workflow_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None,
        customer_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """The changes to one trigger, as WorkflowsService.list_history."""
        path = fill_path(WORKFLOW_HISTORY_PATH, id=require_workflow_id(workflow_id))
        return await self._client.get(path, params=history_query_params(cursor, limit, customer_ref))

    async def evaluate(
        self,
        event_type: str,
        entity_data: Optional[Dict[str, Any]] = None,
        *,
        payload: Optional[Dict[str, Any]] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[str] = None,
        source_app: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        dry_run: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """As WorkflowsService.evaluate (the same body, evaluate_request_body)."""
        body = evaluate_request_body(
            event_type, entity_data, payload=payload, entity_type=entity_type, entity_id=entity_id,
            source_app=source_app, metadata=metadata, dry_run=dry_run,
        )
        return await self._client.post("/api/v1/workflows/evaluate", json=body)

    async def dry_run(
        self,
        workflow_id: str,
        context: Optional[Dict[str, Any]] = None,
        *,
        entity_data: Optional[Dict[str, Any]] = None,
        customer_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """As WorkflowsService.dry_run: POST /api/v1/workflows/{id} (dry_run_request_body)."""
        body = dry_run_request_body(context, entity_data)
        path = fill_path(WORKFLOW_BY_ID_PATH, id=require_workflow_id(workflow_id))
        return await self._client.post(path, json=body, **customer_call(customer_ref))


class AsyncDomainsService:
    """Async domains service — sending domain management."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def list(self) -> Dict[str, Any]:
        return await self._client.get(DOMAINS_PATH)

    async def add(self, domain: str, provider: str, from_name: Optional[str] = None) -> Dict[str, Any]:
        """Register a sending domain with an email provider (RESEND, SENDGRID or MAILGUN)."""
        return await self._client.post(DOMAINS_PATH, json=domain_body(domain, provider, from_name))

    async def register(self, domain: str, provider: str, from_name: Optional[str] = None) -> Dict[str, Any]:
        """The same call as add(), under the name the docs and the TypeScript SDK use."""
        return await self.add(domain, provider, from_name)

    async def get(self, domain_id: str) -> Dict[str, Any]:
        return await self._client.get(domain_path(DOMAIN_BY_ID_PATH, domain_id))

    async def delete(self, domain_id: str) -> Dict[str, Any]:
        return await self._client.delete(domain_path(DOMAIN_BY_ID_PATH, domain_id))

    async def verify(self, domain_id: str) -> Dict[str, Any]:
        return await self._client.post(domain_path(DOMAIN_VERIFY_PATH, domain_id))


class AsyncEventsService:
    """Async events service — ingest, log, subscriptions, replay."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def ingest(
        self,
        event_type: str,
        entity_type: Optional[str] = None,
        entity_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
        *,
        entity_data: Optional[Dict[str, Any]] = None,
        source_app: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Async twin of :meth:`EventsService.ingest` (same body)."""
        return await self._client.post(EVENTS_INGEST_PATH, json=build_ingest_body(
            event_type, entity_type, entity_id, payload,
            entity_data=entity_data, source_app=source_app, metadata=metadata,
            _stacklevel=3,
        ))

    async def log(
        self,
        event_type: Optional[str] = None,
        page: Optional[int] = None,
        limit: Optional[int] = None,
        *,
        event_types: Optional[List[str]] = None,
        from_: Optional[str] = None,
        to: Optional[str] = None,
    ) -> Dict[str, Any]:
        params = build_event_log_params(event_type, page, limit, event_types=event_types, from_=from_, to=to)
        return await self._client.get(EVENT_LOG_PATH, params=params)

    async def list_subscriptions(self) -> Dict[str, Any]:
        return await self._client.get(EVENT_SUBSCRIPTIONS_PATH)

    async def create_subscription(
        self,
        event_types: List[str],
        webhook_url: str,
        secret: Optional[str] = None,
        *,
        name: Optional[str] = None,
    ) -> Dict[str, Any]:
        del secret  # never read by the API (1.13.0: no longer sent)
        return await self._client.post(
            EVENT_SUBSCRIPTIONS_PATH, json=build_create_subscription_body(event_types, webhook_url, name)
        )

    async def get_subscription(self, subscription_id: str) -> Dict[str, Any]:
        return await self._client.get(subscription_path(EVENT_SUBSCRIPTION_BY_ID_PATH, subscription_id))

    async def update_subscription(self, subscription_id: str, **kwargs: Any) -> Dict[str, Any]:
        return await self._client.patch(subscription_path(EVENT_SUBSCRIPTION_BY_ID_PATH, subscription_id), json=kwargs)

    async def delete_subscription(self, subscription_id: str) -> Dict[str, Any]:
        return await self._client.delete(subscription_path(EVENT_SUBSCRIPTION_BY_ID_PATH, subscription_id))

    async def replay(
        self,
        subscription_id: str,
        from_date: str,
        to_date: Optional[str] = None,
        *,
        event_types: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        return await self._client.post(
            subscription_path(EVENT_SUBSCRIPTION_REPLAY_PATH, subscription_id),
            json=build_replay_body(from_date, to_date, event_types),
        )


class AsyncThreadsService:
    """Async contextual messaging (Threads) service — channels, threads, messages, flags, escalation."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    # ── Channels ──────────────────────────────────────────────────────────

    async def create_channel(
        self,
        slug: str,
        display_name: str,
        entity_type: str,
        participant_roles: List[str],
        default_visibility: List[str],
        lifecycle_rules: Optional[Dict[str, Any]] = None,
        escalation_config: Optional[Dict[str, Any]] = None,
        webhook_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        return await self._client.post("/api/v1/threads/channels", json={
            "slug": slug,
            "displayName": display_name,
            "entityType": entity_type,
            "participantRoles": participant_roles,
            "defaultVisibility": default_visibility,
            "lifecycleRules": lifecycle_rules,
            "escalationConfig": escalation_config,
            "webhookUrl": webhook_url,
        })

    async def list_channels(self) -> Dict[str, Any]:
        return await self._client.get("/api/v1/threads/channels")

    async def update_channel(self, channel_id: str, **kwargs: Any) -> Dict[str, Any]:
        return await self._client.patch(f"/api/v1/threads/channels/{channel_id}", json=kwargs)

    async def get_escalation_config(self, channel_id: str) -> Dict[str, Any]:
        return await self._client.get(f"/api/v1/threads/channels/{channel_id}/escalation")

    async def set_escalation_config(self, channel_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        return await self._client.put(f"/api/v1/threads/channels/{channel_id}/escalation", json=config)

    # ── Threads ───────────────────────────────────────────────────────────

    async def create_thread(
        self,
        channel_slug: str,
        entity_id: str,
        participants: List[Dict[str, str]],
        subject: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        return await self._client.post("/api/v1/threads", json={
            "channelSlug": channel_slug,
            "entityId": entity_id,
            "subject": subject,
            "metadata": metadata,
            "participants": participants,
        })

    async def list_threads(self, **params: Any) -> Dict[str, Any]:
        return await self._client.get("/api/v1/threads", params=params)

    async def get_thread(self, thread_id: str) -> Dict[str, Any]:
        return await self._client.get(f"/api/v1/threads/{thread_id}")

    async def close_thread(self, thread_id: str, reason: Optional[str] = None) -> Dict[str, Any]:
        return await self._client.post(f"/api/v1/threads/{thread_id}/close", json={"reason": reason})

    async def reopen_thread(self, thread_id: str) -> Dict[str, Any]:
        return await self._client.post(f"/api/v1/threads/{thread_id}/reopen")

    async def entity_event(
        self,
        channel_slug: str,
        entity_id: str,
        event: str,
        new_status: Optional[str] = None,
    ) -> Dict[str, Any]:
        return await self._client.post("/api/v1/threads/entity-event", json={
            "channelSlug": channel_slug,
            "entityId": entity_id,
            "event": event,
            "newStatus": new_status,
        })

    # ── Messages ──────────────────────────────────────────────────────────

    async def send_message(
        self,
        thread_id: str,
        sender_external_id: str,
        sender_role: str,
        content: str,
        visibility: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        return await self._client.post(f"/api/v1/threads/{thread_id}/messages", json={
            "senderExternalId": sender_external_id,
            "senderRole": sender_role,
            "content": content,
            "visibility": visibility,
        })

    async def list_messages(
        self,
        thread_id: str,
        role: str,
        page: int = 1,
        limit: int = 50,
    ) -> Dict[str, Any]:
        return await self._client.get(
            f"/api/v1/threads/{thread_id}/messages",
            params={"page": page, "limit": limit},
            headers={"x-participant-role": role},
        )

    async def list_attachments(self, thread_id: str, page: int = 1, limit: int = 20) -> Dict[str, Any]:
        """The files attached to a thread's messages, also once the thread is anonymized. Needs ``threads:admin``.

        ``fileId`` is ``None`` for a file that is not one of your organisation's files in PlatformXe storage.
        """
        return await self._client.get(f"/api/v1/threads/{thread_id}/attachments", params={"page": page, "limit": limit})

    async def send_system_message(
        self,
        thread_id: str,
        content: str,
        visibility: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        return await self._client.post(f"/api/v1/threads/{thread_id}/messages/system", json={
            "content": content,
            "visibility": visibility or ["ALL"],
        })

    async def edit_message(self, message_id: str, content: str) -> Dict[str, Any]:
        return await self._client.patch(f"/api/v1/threads/messages/{message_id}", json={"content": content})

    async def delete_message(self, message_id: str) -> Dict[str, Any]:
        return await self._client.delete(f"/api/v1/threads/messages/{message_id}")

    # ── Read State & Inbox ────────────────────────────────────────────────

    async def mark_read(
        self,
        thread_id: str,
        external_id: str,
        role: str,
        message_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return await self._client.post(f"/api/v1/threads/{thread_id}/read", json={
            "participantExternalId": external_id,
            "participantRole": role,
            "messageId": message_id,
        })

    async def get_read_states(self, thread_id: str) -> Dict[str, Any]:
        return await self._client.get(f"/api/v1/threads/{thread_id}/read-state")

    async def inbox(
        self,
        external_id: str,
        role: str,
        status: Optional[str] = None,
        page: int = 1,
        limit: int = 20,
    ) -> Dict[str, Any]:
        params: Dict[str, Any] = {"externalId": external_id, "role": role, "page": page, "limit": limit}
        if status:
            params["status"] = status
        return await self._client.get("/api/v1/threads/inbox", params=params)

    async def unread_count(self, external_id: str, role: str) -> Dict[str, Any]:
        return await self._client.get("/api/v1/threads/inbox/unread-count", params={
            "externalId": external_id,
            "role": role,
        })

    # ── Flags & Escalation ────────────────────────────────────────────────

    async def flag_message(
        self,
        thread_id: str,
        message_id: str,
        reason: str,
        flagged_by_external_id: str,
        flagged_by_role: str,
        note: Optional[str] = None,
    ) -> Dict[str, Any]:
        return await self._client.post(
            f"/api/v1/threads/{thread_id}/messages/{message_id}/flag",
            json={
                "reason": reason,
                "note": note,
                "flaggedByExternalId": flagged_by_external_id,
                "flaggedByRole": flagged_by_role,
            },
        )

    async def escalate_thread(
        self,
        thread_id: str,
        reason: str,
        escalated_by_external_id: str,
        escalated_by_role: str,
    ) -> Dict[str, Any]:
        return await self._client.post(f"/api/v1/threads/{thread_id}/escalate", json={
            "reason": reason,
            "escalatedByExternalId": escalated_by_external_id,
            "escalatedByRole": escalated_by_role,
        })

    async def review_flag(
        self,
        flag_id: str,
        status: str,
        reviewed_by_external_id: str,
        note: Optional[str] = None,
    ) -> Dict[str, Any]:
        return await self._client.patch(f"/api/v1/threads/flags/{flag_id}", json={
            "status": status,
            "reviewedByExternalId": reviewed_by_external_id,
            "note": note,
        })

    async def list_flags(self, thread_id: str, status: Optional[str] = None) -> Dict[str, Any]:
        params: Dict[str, Any] = {}
        if status:
            params["status"] = status
        return await self._client.get(f"/api/v1/threads/{thread_id}/flags", params=params)

    async def list_flags_across_threads(
        self,
        status: Optional[str] = None,
        channel_slug: Optional[str] = None,
        page: int = 1,
        limit: int = 20,
    ) -> Dict[str, Any]:
        params: Dict[str, Any] = {"page": page, "limit": limit}
        if status:
            params["status"] = status
        if channel_slug:
            params["channelSlug"] = channel_slug
        return await self._client.get("/api/v1/threads/flags", params=params)

    # ── Participants ─────────────────────────────────────────────────────

    async def add_participant(
        self,
        thread_id: str,
        role: str,
        external_id: str,
        display_name: str,
        avatar_url: Optional[str] = None,
        rejoin: bool = False,
    ) -> Dict[str, Any]:
        """Add a person to a thread. A participant who was removed is a 409, unless ``rejoin`` is True: then they come
        back as they were, still muted if they were. Send it only when someone means to undo the removal."""
        body: Dict[str, Any] = {
            "role": role,
            "externalId": external_id,
            "displayName": display_name,
        }
        if avatar_url is not None:
            body["avatarUrl"] = avatar_url
        if rejoin:
            body["rejoin"] = True
        return await self._client.post(f"/api/v1/threads/{thread_id}/participants", json=body)

    async def remove_participant(self, thread_id: str, participant_id: str) -> Dict[str, Any]:
        return await self._client.delete(f"/api/v1/threads/{thread_id}/participants/{participant_id}")

    async def update_participant(
        self,
        thread_id: str,
        participant_id: str,
        display_name: Optional[str] = None,
        avatar_url: Optional[str] = None,
        is_muted: Optional[bool] = None,
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {}
        if display_name is not None:
            body["displayName"] = display_name
        if avatar_url is not None:
            body["avatarUrl"] = avatar_url
        if is_muted is not None:
            body["isMuted"] = is_muted
        return await self._client.patch(
            f"/api/v1/threads/{thread_id}/participants/{participant_id}",
            json=body,
        )

    async def update_thread(
        self,
        thread_id: str,
        subject: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {}
        if subject is not None:
            body["subject"] = subject
        if metadata is not None:
            body["metadata"] = metadata
        return await self._client.patch(f"/api/v1/threads/{thread_id}", json=body)


class AsyncExportsService:
    """Async exports service — data export creation and retrieval."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def create_export(self, **kwargs: Any) -> Dict[str, Any]:
        return await self._client.post("/api/v1/exports", json=kwargs)

    async def get_export(self, export_id: str) -> Dict[str, Any]:
        return await self._client.get(f"/api/v1/exports/{export_id}")

    async def get_processor(self) -> Dict[str, Any]:
        """Get the exports processor configuration."""
        return await self._client.get("/api/v1/exports/processor")

    async def update_processor(self, enabled: Optional[bool] = None, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Update the exports processor configuration."""
        body: Dict[str, Any] = {}
        if enabled is not None:
            body["enabled"] = enabled
        if config is not None:
            body["config"] = config
        return await self._client.put("/api/v1/exports/processor", json=body)


class AsyncOcrService:
    """Async OCR service — identity document verification."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def verify_identity(self, document_url: Optional[str] = None, document_base64: Optional[str] = None, profile_name: Optional[Dict[str, str]] = None, expected_type: Optional[str] = None) -> Dict[str, Any]:
        body: Dict[str, Any] = {}
        if document_url:
            body["documentUrl"] = document_url
        if document_base64:
            body["documentBase64"] = document_base64
        if profile_name:
            body["profileName"] = profile_name
        if expected_type:
            body["expectedDocumentType"] = expected_type
        return await self._client.post("/api/v1/ocr/verify-identity", json=body)

    async def get_processor(self) -> Dict[str, Any]:
        """Get the OCR processor configuration."""
        return await self._client.get("/api/v1/ocr/processor")

    async def update_processor(self, enabled: Optional[bool] = None, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Update the OCR processor configuration."""
        body: Dict[str, Any] = {}
        if enabled is not None:
            body["enabled"] = enabled
        if config is not None:
            body["config"] = config
        return await self._client.put("/api/v1/ocr/processor", json=body)


class AsyncPdfService:
    """Async PDF service — document generation."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def generate(
        self,
        html: Optional[str] = None,
        *,
        template_id: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None,
        options: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Async twin of PdfService.generate (POST /api/v1/pdf/generate, scope pdf:generate)."""
        return await self._client.post(
            PDF_GENERATE_PATH,
            json=build_generate_body(html, template_id, data, options),
            headers=idempotency_headers(idempotency_key),
            **generation_call_options(idempotency_key),
        )

    async def generate_offer_letter(self, **kwargs: Any) -> Dict[str, Any]:
        """Generate an offer letter PDF."""
        return await self._client.post("/api/v1/pdf/offer-letter", json=kwargs)

    async def generate_property_flyer(self, **kwargs: Any) -> Dict[str, Any]:
        """Generate a property flyer PDF."""
        return await self._client.post("/api/v1/pdf/property-flyer", json=kwargs)

    async def rasterize(self, **kwargs: Any) -> Dict[str, Any]:
        """Rasterize one page of a base64-encoded PDF to a JPEG/PNG image.

        See PdfService.rasterize (pdf.py) for the expected kwargs and
        response shape — this sends the identical request.
        """
        body: Dict[str, Any] = dict(kwargs)
        if "pdf_base64" in body:
            body["pdfBase64"] = body.pop("pdf_base64")
        return await self._client.post("/api/v1/pdf/rasterize", json=body)

    async def get_processor(self) -> Dict[str, Any]:
        """Get the PDF processor configuration."""
        return await self._client.get("/api/v1/pdf/processor")

    async def update_processor(self, enabled: Optional[bool] = None, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Update the PDF processor configuration."""
        body: Dict[str, Any] = {}
        if enabled is not None:
            body["enabled"] = enabled
        if config is not None:
            body["config"] = config
        return await self._client.put("/api/v1/pdf/processor", json=body)


class AsyncQrService:
    """Async QR service — QR code generation."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def generate(self, data: str, size: Optional[int] = None, format: Optional[str] = None) -> Dict[str, Any]:
        body: Dict[str, Any] = {"data": data}
        if size:
            body["size"] = size
        if format:
            body["format"] = format
        return await self._client.post("/api/v1/qr", json=body)

    async def generate_batch(
        self,
        items: List[Dict[str, Any]],
        *,
        format: Optional[str] = None,
        zip: Optional[bool] = None,
        url_ttl_seconds: Optional[int] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Async twin of QrService.generate_batch (POST /api/v1/qr/batch, scope storage:upload)."""
        return await self._client.post(
            QR_BATCH_PATH,
            json=build_batch_body(items, format, zip, url_ttl_seconds),
            headers=idempotency_headers(idempotency_key),
            **generation_call_options(idempotency_key),
        )

    async def get_processor(self) -> Dict[str, Any]:
        """Get the QR processor configuration."""
        return await self._client.get("/api/v1/qr/processor")

    async def update_processor(self, enabled: Optional[bool] = None, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Update the QR processor configuration."""
        body: Dict[str, Any] = {}
        if enabled is not None:
            body["enabled"] = enabled
        if config is not None:
            body["config"] = config
        return await self._client.put("/api/v1/qr/processor", json=body)


class AsyncBillingService:
    """Async twin of BillingService (billing.py): the key's organisation's invoices."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def list_invoices(
        self,
        page: Optional[int] = None,
        limit: Optional[int] = None,
        status: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /api/v1/billing/invoices (see BillingService.list_invoices)."""
        return await self._client.get(INVOICES_PATH, params=build_invoice_list_params(page, limit, status))

    async def get_invoice(self, invoice_id: str) -> Dict[str, Any]:
        """GET /api/v1/billing/invoices/{id}, id URL-quoted (see BillingService.get_invoice)."""
        return await self._client.get(invoice_path(invoice_id))


class AsyncLicenseService:
    """Async twin of LicenseService (license.py): the key's organisation's Enterprise License."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def get(self) -> Dict[str, Any]:
        """GET /api/v1/license (see LicenseService.get)."""
        return await self._client.get(LICENSE_PATH)


class AsyncUsageService:
    """Async usage service — metering and usage summaries."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def summary(self, month: Optional[str] = None) -> Dict[str, Any]:
        params: Dict[str, str] = {"month": month} if month else {}
        return await self._client.get("/api/v1/usage/summary", params=params)


class AsyncAiService:
    """Async product AI gateway (scope ``ai:complete``) — see AiService (ai.py)."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def complete(
        self,
        feature_key: str,
        provider: str,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        tool_choice: Optional[Union[str, Dict[str, str]]] = None,
        toolsets: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Run one chat completion (optionally with tools or toolsets). See AiService.complete."""
        return await self._client.post(
            "/api/v1/ai/complete",
            json=build_complete_body(feature_key, provider, messages, model, tools, tool_choice, toolsets),
            **MODEL_CALL_OPTIONS,
        )

    async def messages(
        self,
        feature_key: str,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
        system: Optional[Union[str, List[Dict[str, Any]]]] = None,
        effort: Optional[str] = None,
        output_schema: Optional[Dict[str, Any]] = None,
        toolsets: Optional[List[str]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        tool_choice: Optional[str] = None,
        max_tokens: Optional[int] = None,
        actor: Optional[Dict[str, Any]] = None,
        actors: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """One native Claude Messages request. See AiService.messages."""
        return await self._client.post(
            "/api/v1/ai/messages",
            json=build_messages_body(
                feature_key, messages, model, system, effort, output_schema,
                toolsets, tools, tool_choice, max_tokens, actor, actors,
            ),
            **MODEL_CALL_OPTIONS,
        )

    async def extract(
        self,
        feature_key: str,
        system_prompt: str,
        user_prompt: str,
        output_json_schema: Dict[str, Any],
        model_tier: str,
        images: Optional[List[Dict[str, str]]] = None,
        temperature: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Structured extraction. See AiService.extract."""
        return await self._client.post(
            "/api/v1/ai/extract",
            json=build_extract_body(
                feature_key, system_prompt, user_prompt, output_json_schema,
                model_tier, images, temperature,
            ),
            **MODEL_CALL_OPTIONS,
        )

    async def profile(self, feature_key: str) -> Dict[str, Any]:
        """The calling service's own AI profile. See AiService.profile."""
        return await self._client.get("/api/v1/ai/profile", params={"featureKey": feature_key})

    async def usage(
        self,
        from_: Optional[str] = None,
        to: Optional[str] = None,
        feature_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """The calling service's own AI + vision usage. See AiService.usage."""
        return await self._client.get(
            "/api/v1/ai/usage",
            params=build_usage_params(from_, to, feature_key),
        )


class AsyncAiToolsService:
    """Async platform tools list (scope ``tools:platform.read``) — see AiToolsService (ai_tools.py)."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def list(self) -> Dict[str, Any]:
        """The platform tools this key may use. See AiToolsService.list."""
        return await self._client.get(AI_TOOLS_PATH)


class AsyncVisionService:
    """Async image analysis (scope ``vision:analyze``) — see VisionService (vision.py)."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def analyze_room(
        self,
        room_categories: List[str],
        want_alt_text: bool,
        image_url: Optional[str] = None,
        image_base64: Optional[str] = None,
        locale: Optional[str] = None,
        feature_key: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Classify a property photo. See VisionService.analyze_room."""
        return await self._client.post(
            "/api/v1/vision/analyze-room",
            json=build_analyze_room_body(
                room_categories, want_alt_text, image_url, image_base64, locale, feature_key,
            ),
            headers=idempotency_headers(idempotency_key),
            **analyze_room_call_options(idempotency_key),
        )


class AsyncKnowledgeService:
    """Async knowledge retrieval (scope ``ai:knowledge``) — see KnowledgeService (knowledge.py)."""

    def __init__(self, client: AsyncPlatformXeClient):
        self._client = client

    async def upsert_document(
        self,
        feature_key: str,
        collection: str,
        source_ref: str,
        title: str,
        text: str,
        url: Optional[str] = None,
        acl: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Create or replace one document. See KnowledgeService.upsert_document."""
        return await self._client.put(
            "/api/v1/ai/knowledge/documents",
            json=build_upsert_document_body(feature_key, collection, source_ref, title, text, url, acl),
            **UPSERT_CALL_OPTIONS,
        )

    async def delete_document(self, collection: str, source_ref: str) -> Dict[str, Any]:
        """Delete one document (idempotent). See KnowledgeService.delete_document."""
        return await self._client.delete(
            "/api/v1/ai/knowledge/documents",
            params=build_document_ref_params(collection, source_ref),
        )

    async def list_documents(
        self,
        collection: str,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> Dict[str, Any]:
        """One page of a collection's documents. See KnowledgeService.list_documents."""
        return await self._client.get(
            "/api/v1/ai/knowledge/documents",
            params=build_list_params(collection, cursor, limit),
        )

    async def search(
        self,
        feature_key: str,
        collections: List[str],
        query: str,
        acl_tags: List[str],
        k: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Hybrid search. See KnowledgeService.search."""
        return await self._client.post(
            "/api/v1/ai/knowledge/search",
            json=build_search_body(feature_key, collections, query, acl_tags, k),
            **SEARCH_CALL_OPTIONS,
        )
