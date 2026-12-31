# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
#
# CHANGELOG:
# 2026-11-19  v1.13.0  Event log and subscriptions match the routes: replay
#   sends fromTimestamp / toTimestamp (it sent from / to, never read: every
#   replay was a 400) and takes event_types; log sends eventTypes (it sent
#   eventType, never read), from_ and to; create takes name (required by the
#   API) and no longer sends secret (never read). The paths are constants
#   (EVENT_SUBSCRIPTION_BY_ID_PATH, ...) shared with the async service. Docs:
#   RESTRICTED_EVENT_TYPE (400), restrictedEventTypes, the PATCH checks.
# 2026-11-20  (1.13.0, pending)  Fidelity W2: ingest sent the event data as
#   payload, which POST /api/v1/events does not read, so no trigger saw it.
#   It now sends entityData (entity_data=), plus sourceApp and metadata when
#   given; entity_type and entity_id are optional; payload is a deprecated
#   alias sent as entityData when entity_data is absent (build_ingest_body,
#   shared with the async client; as the TypeScript SDK 1.16.2 ingest).
#   Review round 1 (N3): build_ingest_body takes _stacklevel (2 when called
#   directly, so the warning names the caller's line; ingest passes 3).
# 2026-11-20  v1.13.0  Re-review R4: the private _fill is gone; its callers and
#   subscription_path fill through paths.fill_path (one copy). An empty id,
#   '.' or '..' now raises ValueError before any request (it was sent, and
#   reached another route).
# 2026-11-22  (1.14.1, pending)  Docs only: ingest's entity_data is your own
#   parameters for the event (the custom-parameters object); for a business
#   event type PlatformXe defines no fields. {} is sent as {}, None is omitted
#   (the route also accepts null). The 400 for an event or entity type that is
#   not accepted never lists the values.
# 2026-12-20  v1.29.0 (pending)  Tenured and ephemeral registrations
#   (NO-DRIFT): custom.register takes expires_at= (an ISO 8601 string with an
#   offset, or a timezone-aware datetime; sent as expiresAt; a naive datetime
#   raises ValueError before any request); custom.list takes lifetime=
#   ("tenured" / "ephemeral"); every registration answer carries lifetime and
#   expiresAt. A lifetime cannot be changed after registration.
# 2026-12-20  (1.29.0, pending)  Lifetime review: custom.dry_run takes
#   expires_at= as register does (sent as expiresAt through expires_at_value);
#   the docstrings say an expired registration is kept archived while a
#   marketplace listing or an active federation push still uses it.
# 2026-12-11  (1.29.0, pending)  Owner decisions 2026-12-11 (docstrings only):
#   on Basic an ephemeral publish over a live tenured version is 409
#   ephemeral_publish_would_supersede_tenured; archiving or expiry stops the
#   registration's federation pushes.
# 2026-12-30  v1.30.0 (pending)  platformxe#37: your customers are kept apart.
#   custom.register and custom.dry_run take customer_required=, custom.emit and
#   custom.dry_run_emit customer_ref= (sent as given, an empty one too: the API
#   refuses it).
# =============================================================================

"""Events service — ingest, log, subscriptions, replay, plus the
tenant custom events surface accessible at ``client.events.custom``."""

from __future__ import annotations
import warnings
from datetime import datetime
from typing import Any, Dict, List, Optional, TYPE_CHECKING, Union
from .paths import fill_path

if TYPE_CHECKING:
    from ..client import PlatformXeClient


CUSTOM_EVENT_PATH = "/api/v1/events/custom/{id}"

# Event log and subscriptions (1.13.0). One copy of each path and body for the
# sync and async services.
EVENT_LOG_PATH = "/api/v1/event-log"
EVENT_SUBSCRIPTIONS_PATH = "/api/v1/event-subscriptions"
EVENT_SUBSCRIPTION_BY_ID_PATH = "/api/v1/event-subscriptions/{id}"
EVENT_SUBSCRIPTION_REPLAY_PATH = "/api/v1/event-subscriptions/{id}/replay"

# A registration's lifetime (1.29.0): tenured (no expiry, kept until archived)
# or ephemeral (registered with expires_at; archived from that instant and
# deleted 30 days later, unless a marketplace listing, a fork or a workflow run
# still names it: then it is kept archived).
CUSTOM_EVENT_LIFETIMES = ("tenured", "ephemeral")


def expires_at_value(expires_at: Union[str, datetime]) -> str:
    """The wire value of a registration's expiry: a string is sent as given
    (ISO 8601 with seconds and an offset, e.g. ``2027-01-31T00:00:00Z``); a
    datetime must be timezone-aware (the API needs the offset) and is sent as
    its ISO 8601 form."""
    if isinstance(expires_at, datetime):
        if expires_at.tzinfo is None or expires_at.tzinfo.utcoffset(expires_at) is None:
            raise ValueError("expires_at must be timezone-aware (for example datetime(..., tzinfo=timezone.utc))")
        return expires_at.isoformat()
    if isinstance(expires_at, str):
        return expires_at
    raise TypeError("expires_at must be an ISO 8601 string or a timezone-aware datetime")


def subscription_path(template: str, subscription_id: str) -> str:
    """An event-subscription path with its ``{id}`` filled (paths.fill_path)."""
    return fill_path(template, id=subscription_id)


def build_event_log_params(
    event_type: Optional[str] = None,
    page: Optional[int] = None,
    limit: Optional[int] = None,
    *,
    event_types: Optional[List[str]] = None,
    from_: Optional[str] = None,
    to: Optional[str] = None,
) -> Dict[str, str]:
    """GET /api/v1/event-log query: the route reads ``eventTypes`` (comma
    separated), ``from``, ``to``, ``page`` and ``limit``. ``event_type`` is one
    type (before 1.13.0 it was sent as ``eventType``, which the route never
    read); ``event_types`` is a list. Fraud and compliance types are never
    returned (the deliverable operational ones come back with their listed
    fields only)."""
    params: Dict[str, str] = {}
    types = list(event_types or [])
    if event_type:
        types.insert(0, event_type)
    if types:
        params["eventTypes"] = ",".join(types)
    if from_:
        params["from"] = from_
    if to:
        params["to"] = to
    if page:
        params["page"] = str(page)
    if limit:
        params["limit"] = str(limit)
    return params


def build_create_subscription_body(
    event_types: List[str], webhook_url: str, name: Optional[str] = None
) -> Dict[str, Any]:
    """POST /api/v1/event-subscriptions body. ``name`` is required by the API
    (3 characters or more after trimming; 400 ``VALIDATION_ERROR`` otherwise).
    An entry naming a fraud or compliance event that is never delivered is 400
    ``RESTRICTED_EVENT_TYPE``. The signing secret is generated by the API and
    returned once, in the create answer."""
    body: Dict[str, Any] = {"eventTypes": event_types, "webhookUrl": webhook_url}
    if name is not None:
        body["name"] = name
    return body


def build_replay_body(
    from_date: str, to_date: Optional[str] = None, event_types: Optional[List[str]] = None
) -> Dict[str, Any]:
    """POST /api/v1/event-subscriptions/{id}/replay body: ``fromTimestamp``
    (required), ``toTimestamp`` and ``eventTypes`` (a non-empty list of
    non-blank strings, else 400 ``VALIDATION_ERROR``). Before 1.13.0 the SDK
    sent ``from`` / ``to``, which the route does not read (every replay was a
    400)."""
    body: Dict[str, Any] = {"fromTimestamp": from_date}
    if to_date:
        body["toTimestamp"] = to_date
    if event_types is not None:
        body["eventTypes"] = event_types
    return body


EVENTS_INGEST_PATH = "/api/v1/events"


def build_ingest_body(
    event_type: str,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
    *,
    entity_data: Optional[Dict[str, Any]] = None,
    source_app: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    _stacklevel: int = 2,
) -> Dict[str, Any]:
    """POST /api/v1/events body: ``eventType`` (one of the values on
    https://docs.platformxe.com/services/workflows/event-types), ``entityType``
    (an ``entity_type`` value), ``entityId``, ``entityData`` (your own
    parameters for the event, what the triggers' conditions and templates read;
    for a business event type PlatformXe defines no fields; ``{}`` is sent as
    ``{}``, ``None`` is omitted), ``sourceApp`` (the key's caller service when
    absent) and ``metadata``. Any other event type, or an unknown entity type,
    is 400 ``VALIDATION_ERROR`` (the message links the docs, never lists).

    ``payload`` is deprecated: the route does not read a ``payload`` field, so
    before 1.13.0 the event data never reached a trigger. It is sent as
    ``entityData`` when ``entity_data`` is not given (as the TypeScript SDK's
    ``ingest`` does) and dropped when it is. ``_stacklevel`` points the
    warning at the caller's frame: 2 for a direct call, 3 from ``ingest``."""
    if payload is not None:
        warnings.warn(
            "events.ingest(payload=...) is deprecated; pass entity_data (sent as entityData)",
            DeprecationWarning,
            stacklevel=_stacklevel,
        )
        if entity_data is None:
            entity_data = payload
    body: Dict[str, Any] = {"eventType": event_type}
    optional = {
        "entityType": entity_type,
        "entityId": entity_id,
        "entityData": entity_data,
        "sourceApp": source_app,
        "metadata": metadata,
    }
    body.update({k: v for k, v in optional.items() if v is not None})
    return body


class CustomEventsService:
    """Tenant-defined events — register, emit, list, update, archive, dry-run, health.

    Available at ``client.events.custom``. Free-tier tenants can call
    :meth:`emit` against the platform-provided ``platformxe.generic``
    catch-all event without any additional configuration.

    Schema patterns run on RE2 (no lookaround, no backreferences). Schemas are
    capped: depth 5, 50 properties, 64 KiB, enums of 500 values, no ``$async``.
    """

    def __init__(self, client: "PlatformXeClient"):
        self._client = client

    # -- Register / list / archive ------------------------------------------------

    def register(
        self,
        namespace: str,
        name: str,
        version: str,
        payload_schema: Dict[str, Any],
        *,
        status: Optional[str] = None,
        description: Optional[str] = None,
        payload_example: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
        expires_at: Optional[Union[str, datetime]] = None,
        stop_rules: bool = False,
        customer_required: bool = False,
    ) -> Dict[str, Any]:
        """Register a new custom event (or a new version of an existing one).

        Re-registering an identical version (same schema, same lifetime) is a
        no-op that answers 200 with the stored row; another schema or another
        lifetime at that version is 409 ``version_already_exists``. On Basic
        (latest version only) a published version archives the event's other
        live versions (and stops their federation pushes); an ephemeral
        version registered published while a tenured version of the event is
        live is 409 ``ephemeral_publish_would_supersede_tenured``, nothing
        written (register it as a draft or tenured, or upgrade). Limits: 60 registers / hour per key, a daily cap per
        plan (429 ``daily_registration_cap_exceeded``).

        Without ``expires_at`` the registration is tenured (kept until it is
        archived). With it (1.29.0: an ISO 8601 string with an offset, or a
        timezone-aware datetime; strictly in the future, at most 365 days
        ahead, else 400 ``VALIDATION_ERROR`` naming ``expiresAt``) it is
        ephemeral: from that instant it is archived (emits refused, never the
        latest version) and its federation pushes stop; it is deleted 30 days
        later, but kept archived while a marketplace listing, a fork or a
        workflow run still names it. A lifetime cannot be changed after registration; register a new
        version. The answer carries ``lifetime`` and ``expiresAt``.

        Publishing a version that running workflow triggers do not fit is 409
        ``rules_would_stop``, nothing written; the error's
        ``details["rules"]`` names them. ``stop_rules=True`` (1.29.0)
        publishes it all the same, and ``rulesStopped`` in the answer lists
        them.

        With ``customer_required=True`` (1.30.0) every emit of the version must
        name the customer it is of. It cannot be changed after registration: the
        same version with another value is 409 ``version_already_exists``, and
        only a new major version turns it on. The answer carries
        ``customerRequired``.
        """
        body: Dict[str, Any] = {
            "namespace": namespace,
            "name": name,
            "version": version,
            "payloadSchema": payload_schema,
        }
        if status is not None:
            body["status"] = status
        if description is not None:
            body["description"] = description
        if payload_example is not None:
            body["payloadExample"] = payload_example
        if expires_at is not None:
            body["expiresAt"] = expires_at_value(expires_at)
        if stop_rules:
            body["stopRules"] = True
        if customer_required:
            body["customerRequired"] = True
        headers: Optional[Dict[str, str]] = None
        if idempotency_key is not None:
            headers = {"Idempotency-Key": idempotency_key}
        return self._client.post("/api/v1/events/custom", json=body, headers=headers)

    def list(
        self,
        namespace: Optional[str] = None,
        status: Optional[str] = None,
        *,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        lifetime: Optional[str] = None,
    ) -> Dict[str, Any]:
        """List the caller's registrations, one page (``limit`` 1..200,
        default 100). The answer carries ``pagination`` with ``hasMore``.

        ``lifetime`` (1.29.0) is ``"tenured"`` or ``"ephemeral"`` (any other
        value is 400 ``VALIDATION_ERROR``). Each item carries ``lifetime``
        and ``expiresAt``; an expired ephemeral registration reads
        ``status: "archived"`` (``status="archived"`` includes it)."""
        params: Dict[str, str] = {}
        if namespace:
            params["namespace"] = namespace
        if status:
            params["status"] = status
        if lifetime:
            params["lifetime"] = lifetime
        if limit is not None:
            params["limit"] = str(limit)
        if offset is not None:
            params["offset"] = str(offset)
        return self._client.get("/api/v1/events/custom", params=params)

    def get(self, registration_id: str) -> Dict[str, Any]:
        """Fetch the full row for a single registration, with ``lifetime``
        and ``expiresAt`` (an expired one reads archived, ``archivedAt`` its
        expiry until it is swept)."""
        return self._client.get(fill_path(CUSTOM_EVENT_PATH, id=registration_id))

    def update(
        self,
        registration_id: str,
        *,
        status: Optional[str] = None,
        description: Any = ...,
        stop_rules: bool = False,
    ) -> Dict[str, Any]:
        """Publish a draft (``status="published"``) and/or change the
        description (``None`` clears it). On Basic, publishing archives the
        event's other live versions (their federation pushes stop), and
        publishing an ephemeral draft while a tenured version is live is 409
        ``ephemeral_publish_would_supersede_tenured``. An expired registration
        is archived (409). The lifetime cannot be changed here (not in this release).

        ``stop_rules`` (1.29.0) is as in :meth:`register`."""
        body: Dict[str, Any] = {}
        if status is not None:
            body["status"] = status
        if description is not ...:
            body["description"] = description
        if stop_rules:
            body["stopRules"] = True
        return self._client.patch(fill_path(CUSTOM_EVENT_PATH, id=registration_id), json=body)

    def publish(self, registration_id: str, *, stop_rules: bool = False) -> Dict[str, Any]:
        """Publish a draft registration (shorthand for :meth:`update`)."""
        return self.update(registration_id, status="published", stop_rules=stop_rules)

    def archive(self, registration_id: str) -> Dict[str, Any]:
        """Soft-delete a registration. Its active federation pushes stop
        with it (``unpushedBy`` ``system:source_archived``). The
        platform-provided generic event cannot be archived by tenants.
        ``rulesStopped`` lists the running workflow triggers it stopped."""
        return self._client.delete(fill_path(CUSTOM_EVENT_PATH, id=registration_id))

    # -- Emit / dry-run / health -------------------------------------------------

    def emit(
        self,
        name: str,
        payload: Dict[str, Any],
        *,
        version: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        subject: Optional[Dict[str, str]] = None,
        caused_by: Optional[str] = None,
        customer_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Emit a payload against a registered event. Answers 202
        ``status: queued`` once the emit is stored and handed to durable
        delivery; subscriber webhooks and federation peers are called after.

        ``idempotency_key`` is unique per (organisation, event) for as long as
        the emit is kept: a retry answers the original ``emitId`` and
        re-hands an emit that never reached delivery (after a 502
        ``bus_relay_failed``); another payload, subject or customer under the
        same key is 422 ``idempotency_key_reused``.

        ``subject`` (1.28.0) is what the event is about:
        ``{"entityType": "booking", "entityId": "bk_1"}``. A workflow trigger's
        cooldown counts by it, and your webhook subscriptions receive it.

        ``caused_by`` (1.28.0) is the ``deliveryId`` of the ``APP_ACTION`` that
        made your app emit this event. The two then count as one chain, which
        ends after 10 steps (422 ``chain_depth_exceeded``).

        ``customer_ref`` (1.30.0) is your own id of the customer the event is of:
        1 to 128 printable ASCII characters, never a name or an email address.
        That customer's workflow triggers run, and those for all customers.
        Without it, those that name no customer run; an event registered with
        ``customer_required`` refuses that (400 ``customer_required``). With
        ``caused_by`` it is filled in from the action when left out.

        Free-tier tenants may emit ``platformxe.generic`` without prior
        registration; everything else requires Basic+.
        """
        body: Dict[str, Any] = {"name": name, "payload": payload}
        if version is not None:
            body["version"] = version
        if idempotency_key is not None:
            body["idempotencyKey"] = idempotency_key
        if subject is not None:
            body["subject"] = subject
        if caused_by is not None:
            body["causedBy"] = caused_by
        if customer_ref is not None:
            body["customerRef"] = customer_ref
        headers: Optional[Dict[str, str]] = None
        if idempotency_key is not None:
            headers = {"Idempotency-Key": idempotency_key}
        return self._client.post("/api/v1/events/custom/emit", json=body, headers=headers)

    def dry_run(
        self,
        namespace: str,
        name: str,
        version: str,
        payload_schema: Dict[str, Any],
        *,
        description: Optional[str] = None,
        payload_example: Optional[Dict[str, Any]] = None,
        expires_at: Optional[Union[str, datetime]] = None,
        status: Optional[str] = None,
        stop_rules: bool = False,
        customer_required: bool = False,
    ) -> Dict[str, Any]:
        """Validate a registration template without persisting. Mirrors the
        first stage of :meth:`register` — useful from ``terraform plan``
        previews and SDK type-generation workflows.

        ``expires_at`` (1.29.0) takes the same forms as in :meth:`register`
        (an ISO 8601 string with an offset, or a timezone-aware datetime; a
        naive one raises ``ValueError`` before any request). The API checks
        its window (strictly in the future, at most 365 days ahead) only for a
        version the organisation does not hold yet, as it does for a
        register.

        With ``status="published"`` (1.29.0) it also says which running
        workflow triggers the version would stop: 409 ``rules_would_stop``,
        or ``rulesStopped`` in the answer with ``stop_rules=True``.
        ``customer_required`` (1.30.0) is as in :meth:`register`."""
        body: Dict[str, Any] = {
            "namespace": namespace,
            "name": name,
            "version": version,
            "payloadSchema": payload_schema,
        }
        if description is not None:
            body["description"] = description
        if payload_example is not None:
            body["payloadExample"] = payload_example
        if expires_at is not None:
            body["expiresAt"] = expires_at_value(expires_at)
        if status is not None:
            body["status"] = status
        if stop_rules:
            body["stopRules"] = True
        if customer_required:
            body["customerRequired"] = True
        return self._client.post("/api/v1/events/custom/dry-run", json=body)

    def dry_run_emit(
        self,
        name: str,
        payload: Dict[str, Any],
        *,
        version: Optional[str] = None,
        subject: Optional[Dict[str, str]] = None,
        customer_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Check an emit without sending it: the emit's own checks, nothing
        written, counted or relayed. Answers ``{valid: True, canonicalName,
        version}``, or the error the emit would answer (400 ``payload_invalid``
        with every schema error, 404, 409, 402, 413)."""
        body: Dict[str, Any] = {"mode": "emit", "name": name, "payload": payload}
        if version is not None:
            body["version"] = version
        if subject is not None:
            body["subject"] = subject
        if customer_ref is not None:
            body["customerRef"] = customer_ref
        return self._client.post("/api/v1/events/custom/dry-run", json=body)

    def health(self) -> Dict[str, Any]:
        """Usage diagnostics for the caller's organisation: plan, registration
        counts (active and today) and monthly emits vs caps, recent failed
        emits, and the health of its custom-event webhook subscriptions."""
        return self._client.get("/api/v1/events/custom/health")

    # -- Subscribe (Phase 9B.4) --------------------------------------------------

    def subscribe(
        self,
        name: str,
        webhook_url: str,
        *,
        version: Optional[str] = None,
        display_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Subscribe a webhook to a registered custom event.

        :param name: ``<namespace>.<name>`` (e.g. ``"lettings.property.favorited"``).
        :param webhook_url: HTTPS URL the platform will POST events to.
        :param version: exact semver to subscribe to, ``"*"`` for all versions, or
                        omitted for "all versions" (same as ``"*"``).
        :param display_name: optional friendly label for the subscription.

        Returns a payload containing ``subscriptionId``, ``canonicalName``,
        ``secret`` (returned ONCE — used to verify ``X-Event-Signature`` on
        deliveries), and ``webhookUrl``.

        The platform resolves the canonical bus name from the calling org's
        api-key — tenants don't need to construct ``TENANT_CUSTOM:org:…@v``
        strings by hand.
        """
        body: Dict[str, Any] = {"name": name, "webhookUrl": webhook_url}
        if version is not None:
            body["version"] = version
        if display_name is not None:
            body["displayName"] = display_name
        return self._client.post("/api/v1/events/custom/subscribe", json=body)

    @property
    def marketplace(self) -> "MarketplaceService":
        """Lazy-init marketplace sub-resource. Mirrors TS SDK's
        ``client.events.custom.marketplace``.
        """
        if not hasattr(self, "_marketplace"):
            self._marketplace = MarketplaceService(self._client)
        return self._marketplace

    @property
    def federation(self) -> "EventFederationService":
        """Lazy-init federation sub-resource. Mirrors TS SDK's
        ``client.events.custom.federation``. ENTERPRISE-only on both
        sides — owners and members must be on the Enterprise plan.
        """
        if not hasattr(self, "_federation"):
            self._federation = EventFederationService(self._client)
        return self._federation


MARKETPLACE_PATH = "/api/v1/events/custom/marketplace"
MARKETPLACE_PUBLISH_PATH = "/api/v1/events/custom/marketplace/publish"
MARKETPLACE_LISTING_PATH = "/api/v1/events/custom/marketplace/{id}"
MARKETPLACE_REPUBLISH_PATH = "/api/v1/events/custom/marketplace/{id}/republish"
MARKETPLACE_FORK_PATH = "/api/v1/events/custom/marketplace/{id}/fork"

FEDERATION_GROUPS_PATH = "/api/v1/events/custom/federation/groups"
FEDERATION_GROUP_PATH = "/api/v1/events/custom/federation/groups/{id}"
FEDERATION_INVITE_PATH = "/api/v1/events/custom/federation/groups/{id}/invite"
FEDERATION_ACCEPT_PATH = "/api/v1/events/custom/federation/groups/{id}/accept"
FEDERATION_LEAVE_PATH = "/api/v1/events/custom/federation/groups/{id}/leave"
FEDERATION_PUSHES_PATH = "/api/v1/events/custom/federation/groups/{id}/pushes"
FEDERATION_EXTERNAL_PEERS_PATH = "/api/v1/events/custom/federation/groups/{id}/external-peers"
FEDERATION_MEMBER_PATH = "/api/v1/events/custom/federation/groups/{id}/members/{orgId}"
FEDERATION_MEMBER_PAUSE_PATH = "/api/v1/events/custom/federation/groups/{id}/members/{orgId}/pause"
FEDERATION_MEMBER_RESUME_PATH = "/api/v1/events/custom/federation/groups/{id}/members/{orgId}/resume"
FEDERATION_PUSH_PATH = "/api/v1/events/custom/federation/pushes/{id}"
FEDERATION_PUSH_RELAYS_PATH = "/api/v1/events/custom/federation/pushes/{id}/relays"
FEDERATION_EXTERNAL_PEER_PATH = "/api/v1/events/custom/federation/external-peers/{id}"
FEDERATION_EXTERNAL_PEER_PAUSE_PATH = "/api/v1/events/custom/federation/external-peers/{id}/pause"
FEDERATION_EXTERNAL_PEER_RESUME_PATH = "/api/v1/events/custom/federation/external-peers/{id}/resume"


class MarketplaceService:
    """Tenant Custom Events Marketplace (Phase 9C). PRO+ tenants publish a
    registered event so other PRO+ tenants can fork the schema into their
    own org. Forks copy the schema verbatim — independent of source
    thereafter — and go through the same checks as a registration.

    Another tenant's listing names its publisher (``publisherName``), never
    its organisation id or caller label. An unpublished listing is hidden
    from every other tenant.

    Available at ``client.events.custom.marketplace``. Error codes are
    SCREAMING_SNAKE (since 2026-11-17; they were lowercase before).
    """

    def __init__(self, client: "PlatformXeClient"):
        self._client = client

    def publish(
        self,
        registration_id: str,
        title: str,
        *,
        description: Optional[str] = None,
        tags: Optional[List[str]] = None,
        payload_example: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Publish a registered event to the marketplace. PRO+ only.

        The registration's own example is never copied (it is often a real
        captured payload): ``payload_example`` is opt-in, must match the
        schema and is at most 16 KB. Title 3..120 characters, description at
        most 2,000, at most 10 tags of at most 32 characters.
        """
        body: Dict[str, Any] = {"registrationId": registration_id, "title": title}
        if description is not None:
            body["description"] = description
        if tags is not None:
            body["tags"] = tags
        if payload_example is not None:
            body["payloadExample"] = payload_example
        return self._client.post(MARKETPLACE_PUBLISH_PATH, json=body)

    def list(
        self,
        *,
        namespace: Optional[str] = None,
        mine: Optional[bool] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Browse the marketplace. Open to all plans.

        Without ``mine``: published listings of every publisher. ``mine=True``
        lists the caller's own listings in any status; ``status`` other than
        ``"published"`` needs ``mine=True`` (400 otherwise).
        """
        params: Dict[str, str] = {}
        if namespace:
            params["namespace"] = namespace
        if mine is not None:
            params["mine"] = "true" if mine else "false"
        if status:
            params["status"] = status
        if search:
            params["search"] = search
        if limit is not None:
            params["limit"] = str(limit)
        if offset is not None:
            params["offset"] = str(offset)
        return self._client.get(MARKETPLACE_PATH, params=params)

    def get(self, listing_id: str) -> Dict[str, Any]:
        """Fetch full detail (incl. payloadSchema) for a listing. Another
        publisher's withdrawn listing answers 404 LISTING_NOT_FOUND."""
        return self._client.get(fill_path(MARKETPLACE_LISTING_PATH, id=listing_id))

    def unpublish(self, listing_id: str) -> Dict[str, Any]:
        """Unpublish a listing the caller's org owns. Existing forks unaffected."""
        return self._client.delete(fill_path(MARKETPLACE_LISTING_PATH, id=listing_id))

    def republish(self, listing_id: str) -> Dict[str, Any]:
        """Re-activate a previously unpublished listing the caller's org owns.
        PRO+ (republishing is publishing)."""
        return self._client.post(fill_path(MARKETPLACE_REPUBLISH_PATH, id=listing_id))

    def fork(
        self,
        listing_id: str,
        namespace: str,
        name: str,
        *,
        version: Optional[str] = None,
        description: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Fork a listing into the caller's org under a chosen destination
        ``namespace``/``name``. PRO+ only.

        The fork is a registration: naming, the namespace allowlist, the
        schema rules, semver and backward compatibility against your own
        priors of the same name, and your plan's registration cap all apply
        (400 VALIDATION_FAILED, 402 REGISTRATION_QUOTA_EXCEEDED).

        :param version: MAJOR.MINOR.PATCH; defaults to ``"1.0.0"``.
        :param status: ``"draft"`` (default) or ``"published"``.
        """
        body: Dict[str, Any] = {"namespace": namespace, "name": name}
        if version is not None:
            body["version"] = version
        if description is not None:
            body["description"] = description
        if status is not None:
            body["status"] = status
        return self._client.post(fill_path(MARKETPLACE_FORK_PATH, id=listing_id), json=body)


class EventFederationService:
    """Tenant Custom Events Federation Push (Phase 9D, ENTERPRISE-only).

    Owner organisations create federation groups, invite peer Enterprise
    orgs, and declare per-version event-pushes. When the owner emits a
    pushed event, every accepted member receives it as the federated type
    ``fed-<ownerOrg>.<namespace>.<name>`` (``federatedTypeName`` on each
    push) — never on the member's own ``<namespace>.<name>`` channel — and
    subscribes to that name. Changes need the ``events:federate`` scope.

    Available at ``client.events.custom.federation``. Error codes are
    SCREAMING_SNAKE (since 2026-11-17; they were lowercase before).

    Naming distinguishes this *Custom Event Federation* from the
    ``client.permissions.federation`` *Permission Federation* surface
    (cross-app admin permissions sync, v1.x.x).
    """

    def __init__(self, client: "PlatformXeClient"):
        self._client = client

    def create_group(
        self,
        name: str,
        *,
        description: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a new federation group owned by the calling org."""
        body: Dict[str, Any] = {"name": name}
        if description is not None:
            body["description"] = description
        return self._client.post(FEDERATION_GROUPS_PATH, json=body)

    def list_groups(
        self,
        *,
        include_archived: Optional[bool] = None,
        include_removed: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """List groups the caller owns or is a live member of.

        :param include_archived: also archived groups.
        :param include_removed: also groups the caller left or was removed from.
        """
        params: Dict[str, str] = {}
        if include_archived is not None:
            params["includeArchived"] = "true" if include_archived else "false"
        if include_removed is not None:
            params["includeRemoved"] = "true" if include_removed else "false"
        return self._client.get(FEDERATION_GROUPS_PATH, params=params)

    def get_group(self, group_id: str) -> Dict[str, Any]:
        """Fetch a group as the caller's role sees it: the owner reads every
        member (external peers with URL and header names); a member the live
        members (external peers by label only) and the pushes; a pending
        invitee the group and its pushes. Others (removed included): 404."""
        return self._client.get(fill_path(FEDERATION_GROUP_PATH, id=group_id))

    def archive_group(self, group_id: str) -> Dict[str, Any]:
        """Archive a group the caller's org owns. Stops fan-out;
        preserves history."""
        return self._client.delete(fill_path(FEDERATION_GROUP_PATH, id=group_id))

    def invite(self, group_id: str, member_organization_id: str) -> Dict[str, Any]:
        """Invite a peer ENTERPRISE org into the group. Owner-only. The
        invitee receives CUSTOM_EVENT_FEDERATION_MEMBER_INVITED."""
        return self._client.post(
            fill_path(FEDERATION_INVITE_PATH, id=group_id),
            json={"memberOrganizationId": member_organization_id},
        )

    def accept(self, group_id: str) -> Dict[str, Any]:
        """Accept a pending invitation. Caller must be the invited org. Every
        active push is registered on the caller as its federated type."""
        return self._client.post(fill_path(FEDERATION_ACCEPT_PATH, id=group_id))

    def leave(self, group_id: str) -> Dict[str, Any]:
        """Voluntarily leave a group the caller is a member of."""
        return self._client.post(fill_path(FEDERATION_LEAVE_PATH, id=group_id))

    def remove_member(self, group_id: str, member_organization_id: str) -> Dict[str, Any]:
        """Owner-only: remove a member, or revoke a pending invitation."""
        return self._client.delete(
            fill_path(FEDERATION_MEMBER_PATH, id=group_id, orgId=member_organization_id)
        )

    def pause_member(self, group_id: str, member_organization_id: str) -> Dict[str, Any]:
        """Pause an accepted membership (the owner, or the member itself).
        Relays stop until the same side resumes it."""
        return self._client.post(
            fill_path(FEDERATION_MEMBER_PAUSE_PATH, id=group_id, orgId=member_organization_id)
        )

    def resume_member(self, group_id: str, member_organization_id: str) -> Dict[str, Any]:
        """Resume a paused membership. The side that paused resumes; a plan
        pause resumes on its own when both sides are Enterprise again."""
        return self._client.post(
            fill_path(FEDERATION_MEMBER_RESUME_PATH, id=group_id, orgId=member_organization_id)
        )

    def declare_push(self, group_id: str, registration_id: str) -> Dict[str, Any]:
        """Declare a per-version push of one of the owner's
        registrations. Owner-only. The generic event and federated types
        cannot be pushed (400 EVENT_NOT_PUSHABLE)."""
        return self._client.post(
            fill_path(FEDERATION_PUSHES_PATH, id=group_id),
            json={"registrationId": registration_id},
        )

    def list_pushes(
        self,
        group_id: str,
        *,
        include_inactive: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """List pushes declared in a group."""
        params: Dict[str, str] = {}
        if include_inactive is not None:
            params["includeInactive"] = "true" if include_inactive else "false"
        return self._client.get(fill_path(FEDERATION_PUSHES_PATH, id=group_id), params=params)

    def undeclare_push(self, push_id: str) -> Dict[str, Any]:
        """Stop pushing a previously-declared per-version push. Owner-only."""
        return self._client.delete(fill_path(FEDERATION_PUSH_PATH, id=push_id))

    def list_relays(
        self,
        push_id: str,
        *,
        status: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Owner-only: the relay log of a push, newest first (one row per
        emit and peer, the latest attempt; kept 90 days).

        :param status: ``"queued"``, ``"relayed"`` or ``"failed"``.
        """
        params: Dict[str, str] = {}
        if status:
            params["status"] = status
        if limit is not None:
            params["limit"] = str(limit)
        if offset is not None:
            params["offset"] = str(offset)
        return self._client.get(fill_path(FEDERATION_PUSH_RELAYS_PATH, id=push_id), params=params)

    # ─── Pattern 3 — external webhook peers (added in 1.5.0) ──────────

    def add_external_peer(
        self,
        group_id: str,
        *,
        label: str,
        webhook_url: str,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Add an external (non-tenant) peer to a federation group, addressed
        by webhook URL. Returns ``{"peer": {...}, "secret": "whsec_..."}``.

        The ``secret`` is shown ONCE (it is never stored for an idempotent
        replay) — store it immediately. Each relay POST carries
        ``X-Caldera-Signature-V2: sha256=<hex>`` = HMAC-SHA256(secret,
        ``f"{X-Caldera-Timestamp}.{raw_body}"``) with ``X-Caldera-Timestamp``
        (reject beyond 5 minutes) and ``X-Caldera-Delivery-Id`` (de-duplicate
        on it). Until 2027-04-30 it also carries the legacy body-only
        ``X-Caldera-Signature: sha256=<hex>`` = HMAC-SHA256(secret, raw_body).

        ``headers`` (e.g. a partner bearer token) are stored sealed under the
        key-management envelope and wiped when the peer is removed; at most
        10, no hop-by-hop or ``X-Caldera-*`` names, no CR/LF, at most 1 KiB.
        Owner-only. ENTERPRISE-plan group required.
        """
        body: Dict[str, Any] = {"label": label, "webhookUrl": webhook_url}
        if headers is not None:
            body["headers"] = headers
        return self._client.post(fill_path(FEDERATION_EXTERNAL_PEERS_PATH, id=group_id), json=body)

    def remove_external_peer(self, member_id: str) -> Dict[str, Any]:
        """Remove an external webhook peer (status ``removed``). Relays and
        in-flight retries stop; the sealed secret and headers are wiped (only
        the secret's hash is kept, for diagnostics). Owner-only.
        """
        return self._client.delete(fill_path(FEDERATION_EXTERNAL_PEER_PATH, id=member_id))

    def pause_external_peer(self, member_id: str) -> Dict[str, Any]:
        """Owner-only: pause an external webhook peer. Relays (and in-flight
        retries) stop; the sealed secret and headers are kept. Works after a
        plan drop (an exit action)."""
        return self._client.post(fill_path(FEDERATION_EXTERNAL_PEER_PAUSE_PATH, id=member_id))

    def resume_external_peer(self, member_id: str) -> Dict[str, Any]:
        """Owner-only: resume a paused external webhook peer (a plan pause
        resumes only when the owner is Enterprise again)."""
        return self._client.post(fill_path(FEDERATION_EXTERNAL_PEER_RESUME_PATH, id=member_id))


class EventsService:
    def __init__(self, client: "PlatformXeClient"):
        self._client = client
        self.custom = CustomEventsService(client)

    def ingest(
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
        """POST /api/v1/events: evaluate the event against your workflow
        triggers (the key's organisation and caller service decide which run).
        Answers ``eventType``, ``entityType``, ``entityId``, ``sourceApp``,
        ``triggersEvaluated``, ``triggersMatched``, ``triggersExecuted`` and
        one ``results`` item per trigger. ``entity_data`` is your own
        parameters for the event (optional; ``{}`` is sent, ``None`` omitted).
        ``payload`` is a deprecated alias of ``entity_data`` (see
        :func:`build_ingest_body`)."""
        return self._client.post(EVENTS_INGEST_PATH, json=build_ingest_body(
            event_type, entity_type, entity_id, payload,
            entity_data=entity_data, source_app=source_app, metadata=metadata,
            _stacklevel=3,
        ))

    def log(
        self,
        event_type: Optional[str] = None,
        page: Optional[int] = None,
        limit: Optional[int] = None,
        *,
        event_types: Optional[List[str]] = None,
        from_: Optional[str] = None,
        to: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /api/v1/event-log: ``{items, total, page, limit}``. Fraud and
        compliance events are left out, except the operational ones on the
        deliverable list, which carry only their listed fields."""
        params = build_event_log_params(event_type, page, limit, event_types=event_types, from_=from_, to=to)
        return self._client.get(EVENT_LOG_PATH, params=params)

    def list_subscriptions(self) -> Dict[str, Any]:
        """``{items, total}``; each item carries ``restrictedEventTypes``."""
        return self._client.get(EVENT_SUBSCRIPTIONS_PATH)

    def create_subscription(
        self,
        event_types: List[str],
        webhook_url: str,
        secret: Optional[str] = None,
        *,
        name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a subscription; answers ``{subscription, secret}``.

        ``name`` is required by the API (3+ characters). ``secret`` is ignored
        by the API (it generates the secret) and is no longer sent (1.13.0).
        400 ``RESTRICTED_EVENT_TYPE`` when ``event_types`` names a fraud or
        compliance event that is never delivered.
        """
        del secret  # never read by the API
        return self._client.post(
            EVENT_SUBSCRIPTIONS_PATH, json=build_create_subscription_body(event_types, webhook_url, name)
        )

    def get_subscription(self, subscription_id: str) -> Dict[str, Any]:
        """The subscription, with ``restrictedEventTypes``: its stored entries
        that name a restricted type (never delivered; remove them)."""
        return self._client.get(subscription_path(EVENT_SUBSCRIPTION_BY_ID_PATH, subscription_id))

    def update_subscription(self, subscription_id: str, **kwargs: Any) -> Dict[str, Any]:
        """PATCH with create's checks: a ``name`` that is not a string or is
        under 3 characters, a malformed ``eventTypes``, an unknown ``status``
        or an unsafe ``webhookUrl`` is 400 ``VALIDATION_ERROR``; a restricted
        entry is 400 ``RESTRICTED_EVENT_TYPE``. ``status="ACTIVE"`` also
        resets the failure count. Answers the subscription with
        ``restrictedEventTypes``."""
        return self._client.patch(subscription_path(EVENT_SUBSCRIPTION_BY_ID_PATH, subscription_id), json=kwargs)

    def delete_subscription(self, subscription_id: str) -> Dict[str, Any]:
        return self._client.delete(subscription_path(EVENT_SUBSCRIPTION_BY_ID_PATH, subscription_id))

    def replay(
        self,
        subscription_id: str,
        from_date: str,
        to_date: Optional[str] = None,
        *,
        event_types: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Re-send a window of the log to the subscription; answers
        ``{replayed}``. Restricted types are never replayed (not counted).
        409 ``CONFLICT`` while another replay of the subscription runs; 503
        ``SERVICE_UNAVAILABLE`` when it could not be started (nothing was
        replayed)."""
        return self._client.post(
            subscription_path(EVENT_SUBSCRIPTION_REPLAY_PATH, subscription_id),
            json=build_replay_body(from_date, to_date, event_types),
        )
