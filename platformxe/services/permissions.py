# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-11-01  (pending release) create_override gains replace= (a GRANT over a
#   live DENY is refused 409 OVERRIDE_DENY_ACTIVE without it; the endpoint now
#   upserts onto (admin, path, action), 201 create / 200 update); resolve()
#   documents deniedCapabilities, which a local evaluator must apply.
# 2026-12-25  (pending release) check() and shadow_check() take actor=, and
#   shadow_check() resource=, which policy conditions read. update_policy()
#   sends is_active as isActive (it was ignored, and is now refused by the
#   API). list_change_logs() takes from_date / to_date. get_audit_logs() takes
#   action / allowed / from_date / to_date, and export_audit() limit / offset.
#   The federation list, pull and push are typed as the lists they answer.
#   list_roles(), get_role_capabilities(), get_role_module_permissions() and
#   list_overrides() too. The docstrings say what resolve() leaves out, how
#   relationships are paged and written, and what a push and an override refuse.
#   Every id in a path is quoted (fill_path): an empty id, "." and ".." raise
#   ValueError before anything is sent. So does an empty filter, which was
#   dropped, and everything was answered. A push is sent once.
# 2026-12-25  v1.24.0 (pending) accept_federation_membership(accepted_roles=),
#   get_ / set_federation_accepted_roles. A push replaces and takes back what
#   the group gave. list_ / get_ / set_ / delete_assignment(s): who holds
#   which role. A push waits at least 65 s (federation_call_options).
# =============================================================================

"""Permissions service — RBAC, ABAC, ReBAC, Federation."""

from __future__ import annotations
from typing import Any, Dict, List, Optional, Union, TYPE_CHECKING

from .paths import fill_path


# The least a federation push waits, of roles or of fraud rules.
FEDERATION_TIMEOUT_SECONDS = 65.0


def federation_call_options(client: Any) -> Dict[str, Any]:
    """A push to many members takes longer than the client's 10 s; a longer wait of the client is kept. A lost one is an error."""
    wait = client.timeout
    shorter = isinstance(wait, (int, float)) and wait < FEDERATION_TIMEOUT_SECONDS
    return {"timeout": FEDERATION_TIMEOUT_SECONDS if shorter else None, "fail_open": False}


def given_filters(filters: Dict[str, Any]) -> Dict[str, Any]:
    """The query to send: a filter left out or None is not sent, and an empty one raises ValueError (the API refuses it, 400)."""
    for name, value in filters.items():
        if value == "":
            raise ValueError(f"{name} is empty: leave it out for no filter")
    return {name: value for name, value in filters.items() if value is not None}


if TYPE_CHECKING:
    from ..client import PlatformXeClient


class PermissionsService:
    def __init__(self, client: PlatformXeClient):
        self._client = client

    def check(self, admin_id: str, path: str, action: str, resource: Optional[Dict] = None, context: Optional[Dict] = None, actor: Optional[Dict] = None) -> Dict[str, Any]:
        """``resource``, ``actor`` and ``context`` are what policy conditions read. ``actor.id`` is always ``admin_id``."""
        body: Dict[str, Any] = {
            "adminId": admin_id, "path": path, "action": action,
            "resource": resource, "context": context,
        }
        if actor is not None:
            body["actor"] = actor
        return self._client.post("/api/v1/permissions/check", json=body)

    def check_batch(self, checks: List[Dict]) -> List[Dict[str, Any]]:
        """The results in request order. The route answers a bare list, which
        this always returned; the annotation said a dict until v1.11.0."""
        return self._client.post("/api/v1/permissions/check-batch", json={"checks": checks})  # type: ignore[return-value]

    def resolve(self, admin_id: str) -> Dict[str, Any]:
        """Resolved capabilities for an admin.

        The result carries ``deniedCapabilities`` (``path:action`` of every live DENY override). A local
        evaluator MUST refuse any request one covers (same action, same path or a sub-path,
        case-insensitive, trailing '/' ignored; an entry with a ``*`` covers every path that starts with the
        text before it) before using ``capabilities``, which may still hold role
        wildcards a deny overrides.

        It holds no resource policies and no relationships, and a module entry in ``permissions`` may have
        ``conditions`` that limit it. Only ``check`` gives the full answer.
        """
        return self._client.get(fill_path("/api/v1/permissions/resolve/{adminId}", adminId=admin_id))

    def list_roles(self) -> List[Dict[str, Any]]:
        return self._client.get("/api/v1/permissions/roles")

    def create_role(self, name: str, description: Optional[str] = None, model: str = "SIMPLE") -> Dict[str, Any]:
        return self._client.post("/api/v1/permissions/roles", json={
            "name": name, "description": description, "model": model,
        })

    def get_role(self, role_id: str) -> Dict[str, Any]:
        return self._client.get(fill_path("/api/v1/permissions/roles/{id}", id=role_id))

    def update_role(self, role_id: str, name: Optional[str] = None, description: Optional[str] = None) -> Dict[str, Any]:
        body: Dict[str, Any] = {}
        if name is not None:
            body["name"] = name
        if description is not None:
            body["description"] = description
        return self._client.patch(fill_path("/api/v1/permissions/roles/{id}", id=role_id), json=body)

    def delete_role(self, role_id: str) -> Dict[str, Any]:
        return self._client.delete(fill_path("/api/v1/permissions/roles/{id}", id=role_id))

    def get_role_capabilities(self, role_id: str) -> List[str]:
        """The role's ``path:action`` strings."""
        return self._client.get(fill_path("/api/v1/permissions/roles/{id}/capabilities", id=role_id))

    def set_role_capabilities(self, role_id: str, capabilities: List[str]) -> Dict[str, Any]:
        """Replace the role's capabilities. The API answers ``{"success": True}`` alone."""
        return self._client.put(fill_path("/api/v1/permissions/roles/{id}/capabilities", id=role_id), json={"capabilities": capabilities})

    def get_role_module_permissions(self, role_id: str) -> List[Dict[str, Any]]:
        """One ``{moduleId, actions}`` for each module, without its conditions."""
        return self._client.get(fill_path("/api/v1/permissions/roles/{id}/modules", id=role_id))

    def set_role_module_permissions(self, role_id: str, modules: List[Dict]) -> Dict[str, Any]:
        """Replace the role's modules. Each entry is ``{moduleId, actions}``; any other field is refused (400).

        The API answers ``{"success": True}`` alone.
        """
        return self._client.put(fill_path("/api/v1/permissions/roles/{id}/modules", id=role_id), json={"modules": modules})

    def list_overrides(self, admin_id: str) -> List[Dict[str, Any]]:
        return self._client.get(fill_path("/api/v1/permissions/overrides/{adminId}", adminId=admin_id))

    def create_override(self, admin_id: str, path: str, action: str, effect: str, reason: str, expires_at: Optional[str] = None, replace: bool = False) -> Dict[str, Any]:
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
        return self._client.post("/api/v1/permissions/overrides", json=body)

    def delete_override(self, override_id: str) -> Dict[str, Any]:
        return self._client.delete(fill_path("/api/v1/permissions/overrides/remove/{id}", id=override_id))

    def list_assignments(self, role_id: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None) -> Dict[str, Any]:
        """A page of who holds a role in this organization, by person: ``{"assignments": [...], "pagination": {"limit", "offset", "hasMore", "nextOffset"}}``.

        ``role_id``: only those who hold this role. ``limit`` is 50 unless given and at most 200.
        """
        params = given_filters({"roleId": role_id, "limit": str(limit) if limit else None, "offset": str(offset) if offset else None})
        return self._client.get("/api/v1/permissions/assignments", params=params)

    def get_assignment(self, admin_id: str) -> Dict[str, Any]:
        """The role a person holds: ``{adminId, roleId, roleName, federationGroupId, createdAt, updatedAt}``. 404 when they hold none.

        ``federationGroupId`` is the federation group whose push gave it. None when this organization gave it itself, and
        for a role pushed before the group was recorded (up to December 2026), which only ``delete_assignment`` ends.
        """
        return self._client.get(fill_path("/api/v1/permissions/assignments/{adminId}", adminId=admin_id))

    def set_assignment(self, admin_id: str, role_id: str, reason: Optional[str] = None) -> Dict[str, Any]:
        """Give a person one of this organization's roles, in place of the one they hold: a person holds one.

        Sent again, it changes nothing. The role is this organization's own from then on, also when a federation group
        had given it: a push leaves it alone. When it could not be sent, PlatformXeError is raised, fail_open or not.
        """
        body = {"roleId": role_id} if reason is None else {"roleId": role_id, "reason": reason}
        return self._client.put(fill_path("/api/v1/permissions/assignments/{adminId}", adminId=admin_id), json=body, fail_open=False)

    def delete_assignment(self, admin_id: str, reason: Optional[str] = None) -> Dict[str, Any]:
        """Take a person's role away, whoever gave it: ``{"deleted": False}`` when they held none.

        One a federation group gave comes back with the next push that names the person: to keep it from them, give them
        a role of this organization's own. Taking it off the accepted roles takes it from everyone. When it could not be sent, PlatformXeError is raised, fail_open or not.
        """
        return self._client.delete(
            fill_path("/api/v1/permissions/assignments/{adminId}", adminId=admin_id), json=None if reason is None else {"reason": reason}, fail_open=False)

    def list_policies(self) -> Dict[str, Any]:
        return self._client.get("/api/v1/permissions/policies")

    def create_policy(self, path: str, action: str, condition: Dict, effect: str, priority: int = 0, description: Optional[str] = None) -> Dict[str, Any]:
        return self._client.post("/api/v1/permissions/policies", json={
            "path": path, "action": action, "condition": condition,
            "effect": effect, "priority": priority, "description": description,
        })

    def update_policy(self, policy_id: str, **kwargs: Any) -> Dict[str, Any]:
        """Change any of path, action, condition, effect, priority, description and is_active; another name is refused (400)."""
        if "is_active" in kwargs:
            kwargs["isActive"] = kwargs.pop("is_active")
        return self._client.patch(fill_path("/api/v1/permissions/policies/{id}", id=policy_id), json=kwargs)

    def delete_policy(self, policy_id: str) -> Dict[str, Any]:
        return self._client.delete(fill_path("/api/v1/permissions/policies/{id}", id=policy_id))

    def list_relationships(self, **params: Any) -> Dict[str, Any]:
        """A page of tuples, newest first: ``{"relationships": [...], "pagination": {"limit", "offset", "hasMore", "nextOffset"}}``.

        Filters: ``objectNamespace``, ``objectId``, ``relation``, ``subjectNamespace``, ``subjectId``. ``limit`` is 50
        unless given and at most 100.
        """
        return self._client.get("/api/v1/permissions/relationships", params=given_filters(params))

    def update_relationships(self, operations: List[Dict]) -> Dict[str, Any]:
        """Apply a batch, all or nothing. Each operation is ``{"action": "WRITE" or "DELETE", "tuple": {...}}``.

        A tuple has ``objectNamespace``, ``objectId``, ``relation``, ``subjectNamespace``, ``subjectId`` and, optionally,
        ``subjectRelation``.
        """
        return self._client.post("/api/v1/permissions/relationships", json=operations)

    def register_module(self, id: str, app: str, name: str, paths: List[str], description: Optional[str] = None) -> Dict[str, Any]:
        """Register a module, or update one your organization registered. The ``id`` is kept as sent; a new one
        that differs only in case from another of yours is refused (409).
        A check on a FULL role matches the ``id`` as registered, or all in lower case."""
        return self._client.post("/api/v1/permissions/modules", json={
            "id": id, "app": app, "name": name, "paths": paths, "description": description,
        })

    def list_modules(self) -> Dict[str, Any]:
        """``{"modules": [...]}``. ``actions`` are what a role can be given on the module, ``paths`` what it was registered with."""
        return self._client.get("/api/v1/permissions/modules")

    def get_audit_logs(self, admin_id: Optional[str] = None, path: Optional[str] = None, page: Optional[int] = None, limit: Optional[int] = None, action: Optional[str] = None, allowed: Optional[bool] = None, from_date: Optional[str] = None, to_date: Optional[str] = None) -> Dict[str, Any]:
        """A page of permission decisions, newest first: ``{"logs": [...], "pagination": {"page", "limit", "hasMore"}}``.

        ``limit`` is 20 unless given and at most 200. ``from_date`` and ``to_date`` are ISO 8601.
        """
        params = given_filters({
            "adminId": admin_id, "path": path, "action": action,
            "allowed": None if allowed is None else "true" if allowed else "false",
            "from": from_date, "to": to_date, "page": str(page) if page else None, "limit": str(limit) if limit else None,
        })
        return self._client.get("/api/v1/permissions/audit", params=params)

    def list_change_logs(self, entity_type: Optional[str] = None, entity_id: Optional[str] = None, changed_by: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None, from_date: Optional[str] = None, to_date: Optional[str] = None) -> Dict[str, Any]:
        """A page of the change log, newest first: ``{"logs": [...], "pagination": {"limit", "offset", "hasMore", "nextOffset"}}``.

        ``entity_type`` is role, capability, module, override, policy, assignment, relationship,
        module_registration or federation_membership.
        ``limit`` is 50 unless given and at most 200. ``from_date`` and ``to_date`` are ISO 8601.
        """
        params = given_filters({
            "entityType": entity_type, "entityId": entity_id, "changedBy": changed_by, "from": from_date, "to": to_date,
            "limit": str(limit) if limit else None, "offset": str(offset) if offset else None,
        })
        return self._client.get("/api/v1/permissions/audit/changes", params=params)

    def export_audit(self, from_date: Optional[str] = None, to_date: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None) -> Dict[str, Any]:
        """Decisions and changes together: ``{"decisions": [...], "changes": [...], "pagination": {"hasMore", "nextOffset", ...}}``.

        ``limit`` counts each list and is 10,000 unless given, the most there is.
        """
        params = given_filters({
            "from": from_date, "to": to_date,
            "limit": str(limit) if limit else None, "offset": str(offset) if offset else None,
        })
        return self._client.get("/api/v1/permissions/audit/export", params=params)

    def shadow_check(self, admin_id: str, path: str, action: str, local_decision: bool, context: Optional[Dict] = None, resource: Optional[Dict] = None, actor: Optional[Dict] = None) -> Dict[str, Any]:
        """Compares ``local_decision`` with the server's. Send the attributes ``check`` would be sent, or policies are read without them."""
        body: Dict[str, Any] = {
            "adminId": admin_id, "path": path, "action": action,
            "localDecision": local_decision, "context": context,
        }
        if resource is not None:
            body["resource"] = resource
        if actor is not None:
            body["actor"] = actor
        return self._client.post("/api/v1/permissions/shadow-check", json=body)

    # Federation

    def create_federation_group(self, name: str) -> Dict[str, Any]:
        return self._client.post("/api/v1/permissions/federation/groups", json={"name": name})

    def list_federation_groups(self) -> List[Dict[str, Any]]:
        """The groups this organization owns, without their members (``get_federation_group`` has them)."""
        return self._client.get("/api/v1/permissions/federation/groups")

    def get_federation_group(self, group_id: str) -> Dict[str, Any]:
        return self._client.get(fill_path("/api/v1/permissions/federation/groups/{id}", id=group_id))

    def delete_federation_group(self, group_id: str) -> Dict[str, Any]:
        return self._client.delete(fill_path("/api/v1/permissions/federation/groups/{id}", id=group_id))

    def add_federation_member(self, group_id: str, organization_id: str, prefix: str) -> Dict[str, Any]:
        """Invite an organization into the group (owner only).

        The membership is created with status ``INVITED``; the invited
        organization must call :meth:`accept_federation_membership` with its own
        API key before any pull or push reaches it.
        """
        return self._client.post(fill_path("/api/v1/permissions/federation/groups/{id}/members", id=group_id), json={
            "organizationId": organization_id, "prefix": prefix,
        })

    def accept_federation_membership(
        self, group_id: str, accepted_roles: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Accept this organization's invitation to a federation group.

        Call with the invited organization's own API key: the caller's
        organization is the one accepted. Returns the ``ACTIVE`` membership.
        ``accepted_roles`` names the roles the group may give in it, compared
        exactly: None for any role, ``[]`` for none.
        """
        body: Dict[str, Any] = {} if accepted_roles is None else {"acceptedRoles": accepted_roles}
        return self._client.post(fill_path("/api/v1/permissions/federation/groups/{id}/members/accept", id=group_id), json=body, fail_open=False)

    def get_federation_accepted_roles(self, group_id: str) -> Dict[str, Any]:
        """The roles this organization accepts from the group: ``{groupId, status, acceptedRoles}`` (None: any role, ``[]``: none).

        When it could not be read, PlatformXeError is raised, fail_open or not.
        """
        return self._client.get(fill_path("/api/v1/permissions/federation/groups/{id}/members/accepted-roles", id=group_id), fail_open=False)

    def set_federation_accepted_roles(self, group_id: str, accepted_roles: Optional[List[str]]) -> Dict[str, Any]:
        """Choose the roles this organization accepts from the group: their names, None for any role, or ``[]`` for none.

        Only the member itself can choose, never the owner. A role the group gave that is no longer accepted is taken
        back at once: ``takenBack`` says from how many people. One that becomes accepted is given by the next push. When
        it could not be sent, PlatformXeError is raised, fail_open or not: the choice may not have changed.
        """
        return self._client.put(fill_path("/api/v1/permissions/federation/groups/{id}/members/accepted-roles", id=group_id), json={
            "acceptedRoles": accepted_roles,
        }, fail_open=False)

    def remove_federation_member(self, group_id: str, organization_id: str) -> Dict[str, Any]:
        """Remove a membership.

        The owner may remove any member; any other organization may pass its own
        ``organization_id`` to leave the group or decline an invitation.
        """
        return self._client.delete(fill_path("/api/v1/permissions/federation/groups/{id}/members", id=group_id), params={"organizationId": organization_id})

    def pull_federation_modules(
        self, group_id: str, target_org_id: Optional[str] = None
    ) -> Union[Dict[str, Any], List[Dict[str, Any]]]:
        """Count and log the modules a member has registered; nothing is copied.

        With ``target_org_id`` the answer is one ``{targetOrgId, modulesCount, durationMs}``. Without it, a list with
        one for each accepted member; a member that failed has ``error``.
        """
        return self._client.post(fill_path("/api/v1/permissions/federation/groups/{id}/pull", id=group_id), json={"targetOrgId": target_org_id})

    def push_federation_permissions(self, group_id: str, admin_ids: List[str], target_org_id: Optional[str] = None) -> List[Dict[str, Any]]:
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
        return self._client.post(fill_path("/api/v1/permissions/federation/groups/{id}/push", id=group_id), json={
            "adminIds": admin_ids, "targetOrgId": target_org_id,
        }, retries=0, **federation_call_options(self._client))

    def get_federation_status(self, group_id: str) -> Dict[str, Any]:
        """The group, its members and its 20 latest pulls and pushes: ``{group, members, recentSyncs}``."""
        return self._client.get(fill_path("/api/v1/permissions/federation/groups/{id}/status", id=group_id))
