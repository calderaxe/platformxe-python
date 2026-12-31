# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================

"""Workflows service — event-driven automation.

CHANGELOG:
2026-11-12  (pending)  Task 4 fix round 3 (I-1, NO-DRIFT): the step statuses.
  An evaluate result's actionsExecuted[].status is one of
  WORKFLOW_ACTION_STATUSES; a recorded execution's actionsExecuted[].status is
  one of WORKFLOW_STEP_STATUSES. DEFERRED / deferred: an email declined for
  capacity (not retried, never counted toward auto-disable). An evaluate result
  item has no executionId when no execution could be recorded (error is set).
2026-11-12  (pending)  Task 4 fix round 4 (N3-I1): a recorded execution's steps
  are in the spelling of the engine that ran it (upper case for /evaluate and
  the event relay, lower case for event and scheduled runs), so
  WORKFLOW_STEP_STATUSES holds both and normalize_workflow_status() upper-cases
  either. evaluate() sends entityData, the field the route reads (it sent
  payload, which the route ignored, so no trigger saw the event data); payload
  stays a deprecated keyword alias. It also sends entityType, entityId,
  sourceApp, metadata and dryRun when given (evaluate_request_body, shared with
  the async client).
2026-11-20  (1.13.0, pending)  Fidelity register fix: dry_run posted to
  /api/v1/workflows/{id}/dry-run, which does not exist (every call was a 404).
  The dry run is POST /api/v1/workflows/{id} with {entityData}; dry_run now
  posts there (dry_run_request_body, shared with the async client) and takes
  entity_data=. A context dict is still accepted: its entityData (or the
  documented payload) is sent as entityData, or the whole dict when it has
  neither. The route ignores eventType. The answer is {"dryRun": {...}}.
2026-11-20  (1.13.0, pending)  Fix round (review L1, L2): a context is the
  entity data except in two shapes: the old {eventType, payload} context
  sends payload, and a dict whose only key (besides eventType) is entityData
  sends entityData (any payload key was unwrapped before, dropping the rest
  of raw entity data). The Go SDK reads it the same way. The trigger id is
  URL-quoted (workflow_path) for get / update / delete / dry_run, and an
  empty id raises ValueError before any request.
2026-11-20  (1.13.0, pending)  Re-review (R2, R4): a context is unwrapped when
  every key is a trigger-context key (TRIGGER_CONTEXT_KEYS: the route's
  TriggerContext fields plus payload, sourceApp and dryRun) and it carries an
  entityData or payload object; the {eventType, entityType, entityId,
  entityData} shape was nested by the narrower rule. The id is filled by
  events.py's _fill (the hand-written workflow_path copy is gone);
  require_workflow_id refuses an empty id.
2026-11-20  (1.13.0, pending)  Re-review R4, R5, N-R1: the id is filled by
  paths.fill_path (events.py's private _fill is gone), which also refuses '.'
  and '..'. list() takes page, limit, is_active, trigger_type and event_type
  (the GET route's query; list_query_params, shared with the async client): it
  could only reach the first page. update() documents what the PATCH route now
  takes (code, triggerType, eventType, entityType; None-valued keys clear).
2026-11-22  (1.14.1, pending)  Docs only: evaluate()'s entity_data is your own
  parameters for the event (the custom-parameters object the triggers'
  conditions and templates read); for a business event type PlatformXe
  defines no fields. Optional: {} is sent as {}, None is omitted (the route
  also accepts null). event_type is one of the values on
  https://docs.platformxe.com/services/workflows/event-types.
2026-12-28  (1.28.0, pending)  platformxe#37: list_executions() and
  get_execution() (GET /api/v1/workflows/executions, and with an id): your
  runs, and why one did not complete. WORKFLOW_RUN_REASONS and
  WORKFLOW_ACTION_REASONS are the codes a run and its actions answer.
2026-12-29  (1.28.0, pending)  platformxe#37: retry_execution() (POST
  /api/v1/workflows/executions/{id}/retry), and WORKFLOW_RETRY_REFUSALS, the
  codes of the 409 when nothing ran.
2026-12-29  (1.28.0, pending)  platformxe#37: list_history() (GET
  /api/v1/workflows/{id}/history): what changed on a trigger, and who.
2026-12-29  (1.28.0, pending)  platformxe#37: the reason codes of an
  APP_ACTION, and APP_ACTION_OUTCOMES, what an app answers to one.
2026-12-29  (1.28.0, pending)  platformxe#37: put_bundle() (PUT
  /api/v1/workflows/bundle): your app registers all its rules from its code.
2026-12-30  (1.30.0, pending)  platformxe#37: your customers are kept apart.
  customer_ref= on every method of a trigger or a run, and on put_bundle();
  list() takes code=. An empty customer_ref raises ValueError before any
  request: left out, it would answer every customer's.
2026-12-30  (1.33.0, pending)  platformxe#37: event_outcomes() (GET
  /api/v1/workflows/event-outcomes): what became of the events you sent.
"""

from __future__ import annotations
import warnings
from typing import Any, Dict, FrozenSet, Optional, Sequence, Tuple, TYPE_CHECKING

from .call_options import slow_call_timeout, slow_once
from .paths import fill_path

if TYPE_CHECKING:
    from ..client import PlatformXeClient

#: actionsExecuted[].status in a POST /api/v1/workflows/evaluate result.
WORKFLOW_ACTION_STATUSES: Tuple[str, ...] = ("SUCCESS", "FAILED", "SKIPPED", "DEFERRED")

#: actionsExecuted[].status in a recorded workflow execution: lower case for an
#: event or scheduled run, upper case for a run recorded by /evaluate or the relay.
WORKFLOW_STEP_STATUSES: Tuple[str, ...] = (
    "success", "failed", "skipped", "deferred",
    "SUCCESS", "FAILED", "SKIPPED", "DEFERRED",
)


#: status of a run in list_executions() and get_execution(). SKIPPED: your plan's
#: runs for the month were used, so it did not run.
WORKFLOW_RUN_STATUSES: Tuple[str, ...] = ("PENDING", "RUNNING", "COMPLETED", "PARTIAL", "FAILED", "SKIPPED")

#: actions[].status of a run. NOT_REACHED: the run stopped before the action.
WORKFLOW_RUN_ACTION_STATUSES: Tuple[str, ...] = ("SUCCESS", "FAILED", "SKIPPED", "DEFERRED", "NOT_REACHED")

#: The counts of an event in event_outcomes(): each event is in one, so they add up to sent.
WORKFLOW_EVENT_OUTCOMES: Tuple[str, ...] = (
    "actedOn", "conditionsNotMet", "noTrigger", "heldBack", "refused", "failed", "waiting",
)

#: reason.code of a run that did not complete. A later API may answer others.
WORKFLOW_RUN_REASONS: Tuple[str, ...] = (
    "NOT_STARTED", "PLAN_LIMIT", "TIMED_OUT", "NO_ACTION_COMPLETED",
    "SOME_ACTIONS_NOT_COMPLETED", "RESULT_NOT_RECORDED", "STOPPED", "OUR_SIDE",
)

#: actions[].reason.code of an action that did not complete. A later API may answer others.
WORKFLOW_ACTION_REASONS: Tuple[str, ...] = (
    "NO_RECIPIENT", "NO_RECORD", "ACTION_INCOMPLETE", "UNKNOWN_ACTION", "FIELD_NOT_ALLOWED",
    "ADDRESS_REFUSED", "PLATFORM_ADDRESS_REFUSED", "NOT_SIGNED", "RECEIVER_ERROR",
    "RECEIVER_REDIRECTED", "RECEIVER_TIMED_OUT", "RECEIVER_UNREACHABLE", "MESSAGE_REFUSED",
    "NOT_SENT_CAPACITY", "ENDPOINT_NOT_FOUND", "ENDPOINT_PAUSED", "REFUSED_BY_APP",
    "NOT_NEEDED", "REACHED_NOBODY", "UNREADABLE_ANSWER", "EVENT_REFUSED", "CHAIN_TOO_LONG",
    "NO_ENDPOINT", "TIMED_OUT", "STOPPED", "OUR_SIDE",
)

#: data.outcome of your app's answer to an APP_ACTION, and actions[].outcome of the run.
APP_ACTION_OUTCOMES: Tuple[str, ...] = ("done", "already_done", "practised", "refused", "not_needed")

#: The code of the 409 when retry_execution() runs nothing. A later API may answer others.
WORKFLOW_RETRY_REFUSALS: Tuple[str, ...] = (
    "NOT_FAILED", "RUN_IN_PROGRESS", "RUN_STEPS_UNKNOWN", "TRIGGER_OFF",
    "TRIGGER_CHANGED", "EVENT_GONE", "TRIGGER_LIMIT", "ALREADY_RUN",
)


def normalize_workflow_status(status: str) -> str:
    """A step status in either spelling, as one of WORKFLOW_ACTION_STATUSES."""
    return status.upper()


def evaluate_request_body(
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
    """The POST /api/v1/workflows/evaluate body. payload is the deprecated name of entity_data."""
    if payload is not None:
        if entity_data is not None:
            raise TypeError("pass entity_data or payload (deprecated), not both")
        warnings.warn(
            "workflows.evaluate(payload=...) is deprecated; pass entity_data (sent as entityData)",
            DeprecationWarning,
            stacklevel=3,
        )
        entity_data = payload
    body: Dict[str, Any] = {"eventType": event_type}
    optional = {
        "entityData": entity_data,
        "entityType": entity_type,
        "entityId": entity_id,
        "sourceApp": source_app,
        "metadata": metadata,
        "dryRun": dry_run,
    }
    body.update({k: v for k, v in optional.items() if v is not None})
    return body


#: A trigger's route; paths.fill_path fills {id} (URL-quoted).
WORKFLOW_BY_ID_PATH = "/api/v1/workflows/{id}"

#: The keys of a trigger context: the route's TriggerContext fields
#: (src/lib/services/workflow/types.ts) plus payload (the old name of
#: entityData), sourceApp and dryRun (evaluate request fields). The Go SDK's
#: triggerContextKeys is the same set.
TRIGGER_CONTEXT_KEYS: FrozenSet[str] = frozenset({
    "eventType", "entityType", "entityId", "entityData", "metadata",
    "organizationId", "callerService", "payload", "sourceApp", "dryRun",
})


def require_workflow_id(workflow_id: str) -> str:
    """The id as given; an empty id raises ValueError before any request."""
    if not workflow_id:
        raise ValueError("workflow_id is required")
    return workflow_id


def customer_query_params(customer_ref: Optional[str]) -> Optional[Dict[str, str]]:
    """The customerRef query of a trigger's and a run's routes: your own id of one of your
    customers. None is every customer, and no query. An empty one raises ValueError: it is
    an id that was not filled in, never every customer."""
    if customer_ref is None:
        return None
    if customer_ref == "":
        raise ValueError("customer_ref is empty: name the customer, or leave it out for all of them")
    return {"customerRef": customer_ref}


def customer_call(customer_ref: Optional[str]) -> Dict[str, Any]:
    """The same as keyword arguments of the client's post(), which has no params of its own."""
    params = customer_query_params(customer_ref)
    return {"params": params} if params else {}


#: The workflow trigger list route (GET; POST creates).
WORKFLOWS_PATH = "/api/v1/workflows"


def list_query_params(
    page: Optional[int] = None,
    limit: Optional[int] = None,
    is_active: Optional[bool] = None,
    trigger_type: Optional[str] = None,
    event_type: Optional[str] = None,
    code: Optional[str] = None,
    customer_ref: Optional[str] = None,
) -> Optional[Dict[str, str]]:
    """The GET /api/v1/workflows query: page and limit (each from 1; the route
    caps limit at 100) when > 0, isActive as "true" / "false", triggerType
    (EVENT or SCHEDULE), eventType, code and customerRef when given. An empty code
    raises ValueError: the route reads it as no filter. None when nothing is set
    (the route answers page 1, 50 per page). The route answers 400
    VALIDATION_ERROR for an unknown trigger or event type."""
    params: Dict[str, str] = {}
    if page is not None and page > 0:
        params["page"] = str(page)
    if limit is not None and limit > 0:
        params["limit"] = str(limit)
    if is_active is not None:
        params["isActive"] = "true" if is_active else "false"
    if trigger_type:
        params["triggerType"] = trigger_type
    if event_type:
        params["eventType"] = event_type
    if code == "":
        raise ValueError("code is empty: leave it out to list without it")
    if code is not None:
        params["code"] = code
    params.update(customer_query_params(customer_ref) or {})
    return params or None


WORKFLOW_EVENT_OUTCOMES_PATH = "/api/v1/workflows/event-outcomes"
#: Your runs (GET), and one of them.
WORKFLOW_EXECUTIONS_PATH = "/api/v1/workflows/executions"
WORKFLOW_EXECUTION_BY_ID_PATH = "/api/v1/workflows/executions/{id}"
WORKFLOW_EXECUTION_RETRY_PATH = "/api/v1/workflows/executions/{id}/retry"
#: What changed on a trigger.
WORKFLOW_HISTORY_PATH = "/api/v1/workflows/{id}/history"
#: All of an app's rules.
WORKFLOW_BUNDLE_PATH = "/api/v1/workflows/bundle"


def bundle_request(
    client: Any, revision: int, rules: Sequence[Dict[str, Any]], customer_ref: Optional[str] = None,
) -> Dict[str, Any]:
    """The arguments of the PUT, shared with the async client. Sent again it changes nothing more, so it may be retried."""
    return {
        "json": {
            "contractVersion": 1, "revision": revision, "rules": [*rules], **(customer_query_params(customer_ref) or {}),
        },
        "timeout": slow_call_timeout(client),
        "fail_open": False,
    }


def event_outcome_query_params(days: Optional[int] = None, customer_ref: Optional[str] = None) -> Optional[Dict[str, str]]:
    """The GET /api/v1/workflows/event-outcomes query; None when nothing is set."""
    params = {} if days is None else {"days": str(days)}
    params.update(customer_query_params(customer_ref) or {})
    return params or None


def execution_query_params(
    status: Optional[str] = None,
    trigger_id: Optional[str] = None,
    event_id: Optional[str] = None,
    cursor: Optional[str] = None,
    limit: Optional[int] = None,
    customer_ref: Optional[str] = None,
) -> Optional[Dict[str, str]]:
    """The GET /api/v1/workflows/executions query; None when nothing is set.
    An empty string raises ValueError: the route reads it as no filter, so it
    would answer every run."""
    given = {"status": status, "triggerId": trigger_id, "eventId": event_id, "cursor": cursor}
    for name, value in given.items():
        if value == "":
            raise ValueError(f"{name} is empty: leave it out to list without it")
    params = {name: value for name, value in given.items() if value is not None}
    if limit is not None:
        params["limit"] = str(limit)
    params.update(customer_query_params(customer_ref) or {})
    return params or None


def history_query_params(
    cursor: Optional[str] = None, limit: Optional[int] = None, customer_ref: Optional[str] = None,
) -> Optional[Dict[str, str]]:
    """The GET /api/v1/workflows/{id}/history query; None when nothing is set. An
    empty cursor raises ValueError: the route reads it as the first page."""
    if cursor == "":
        raise ValueError("cursor is empty: leave it out for the first page")
    params: Dict[str, str] = {}
    if cursor is not None:
        params["cursor"] = cursor
    if limit is not None:
        params["limit"] = str(limit)
    params.update(customer_query_params(customer_ref) or {})
    return params or None


def dry_run_request_body(
    context: Optional[Dict[str, Any]] = None,
    entity_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """The POST /api/v1/workflows/{id} (dry run) body: {"entityData": ...}.

    entity_data is sent as it is. A context dict (the earlier signature) is a
    trigger context when every key is in TRIGGER_CONTEXT_KEYS and it carries an
    entityData (else payload) dict: that dict is sent. Any other dict is the
    entity data, sent whole (raw data with its own payload field included).
    The route does not read eventType. The Go SDK's DryRun reads a context the
    same way."""
    if entity_data is not None:
        if context is not None:
            raise TypeError("pass entity_data or context, not both")
        return {"entityData": entity_data}
    if context is None:
        return {"entityData": {}}
    if set(context) <= TRIGGER_CONTEXT_KEYS:
        for key in ("entityData", "payload"):
            if isinstance(context.get(key), dict):
                return {"entityData": context[key]}
    return {"entityData": context}


class WorkflowsService:
    """Workflow triggers, and their runs.

    ``customer_ref``, on the methods below, is your own id of one of your customers. With it a
    method sees only what is of that customer: another's trigger or run is answered as a missing
    one. None is every customer; an empty one raises ValueError before any request."""

    def __init__(self, client: PlatformXeClient):
        self._client = client

    def list(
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
        """A page of the caller's triggers: {"triggers": [...], "pagination":
        {"page", "limit", "total"}}. With no arguments, the first page of every
        trigger; total counts every match, so page on until page * limit >= total.
        Each customer of yours can have a trigger of the same code."""
        params = list_query_params(page, limit, is_active, trigger_type, event_type, code, customer_ref)
        return self._client.get(WORKFLOWS_PATH, params=params)

    def create(self, **kwargs: Any) -> Dict[str, Any]:
        """POST /api/v1/workflows with the given fields (camelCase, as the route
        reads them). An EVENT trigger names an ``eventType``, or an event of your
        own: ``event={"name": "acme.order_paid", "major": 1}``. For one on your
        own event the answer has ``warnings`` beside ``trigger``: what to check in
        it. The trigger is saved all the same.

        One on your own event can be for one customer of yours (``customerRef="cus_1"``:
        1 to 128 printable ASCII characters, never a name or an email address; it
        cannot be changed) or for all of them (``allCustomers=True``). With neither it
        runs on the events that name no customer."""
        return self._client.post(WORKFLOWS_PATH, json=kwargs)

    def get(self, workflow_id: str, *, customer_ref: Optional[str] = None) -> Dict[str, Any]:
        """One trigger and its latest runs: {"trigger", "recentExecutions"}. With customer_ref,
        only if it is of that customer of yours, else 404 NOT_FOUND."""
        path = fill_path(WORKFLOW_BY_ID_PATH, id=require_workflow_id(workflow_id))
        return self._client.get(path, params=customer_query_params(customer_ref))

    def update(self, workflow_id: str, *, customer_ref: Optional[str] = None, **kwargs: Any) -> Dict[str, Any]:
        """PATCH /api/v1/workflows/{id} with the given fields (camelCase, as the
        route reads them): name, description, code, triggerType, eventType, event,
        entityType, cronExpression, conditions, actions, isActive, priority,
        cooldownMinutes, maxExecutionsDay, allCustomers. ``customer_ref`` says which
        customer's trigger to change; the customer itself cannot be. A None value clears a nullable field.
        A code another trigger holds raises 409 DUPLICATE; sourceApp is accepted
        only as the calling service (a trigger never moves between apps). Answers
        ``warnings`` as :meth:`create` does."""
        path = fill_path(WORKFLOW_BY_ID_PATH, id=require_workflow_id(workflow_id))
        return self._client.patch(path, json=kwargs, params=customer_query_params(customer_ref))

    def delete(self, workflow_id: str, *, customer_ref: Optional[str] = None) -> Dict[str, Any]:
        """Turn a trigger off (it is kept). With customer_ref, only one of that customer of yours."""
        path = fill_path(WORKFLOW_BY_ID_PATH, id=require_workflow_id(workflow_id))
        return self._client.delete(path, params=customer_query_params(customer_ref))

    def put_bundle(
        self, revision: int, rules: Sequence[Dict[str, Any]], *, customer_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Register all of your app's rules from its code (scope workflows:write), at most 200,
        applied whole or not at all. Raise revision with every change: a rule left out of a
        newer one is switched off. Each rule has code, name, event, actions and isActive, and
        may have description, conditions, priority, cooldownMinutes, maxExecutionsDay and
        allCustomers (run on the events of every customer).

        With customer_ref it is the bundle of that one customer, with a revision of its own:
        every other customer's rules, and those that name none, stay as they are.

        The answer is {"applied", "revision", "created", "updated", "deactivated"} (codes)
        and "warnings" (what to check in the rules it wrote, as "rules.2.path: message"),
        with a reason ("unchanged" or "older_revision") when applied is False. A revision
        registered before with other rules raises 409 REVISION_REUSED. No answer is an
        error, even with fail_open."""
        return self._client.put(WORKFLOW_BUNDLE_PATH, **bundle_request(self._client, revision, rules, customer_ref))

    def list_executions(
        self,
        *,
        status: Optional[str] = None,
        trigger_id: Optional[str] = None,
        event_id: Optional[str] = None,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
        customer_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Your runs, newest first: {"executions": [...], "nextCursor"}. Pass nextCursor
        back as cursor, with the same filters, until it is None.

        status is one of WORKFLOW_RUN_STATUSES. event_id is the id your own event's emit
        answered: the runs it started. limit is 1 to 100 (20 when absent). Each run has a
        reason ({"code", "text"}, None for one that completed or has not ended) and its
        actions, each with its own status and reason."""
        params = execution_query_params(status, trigger_id, event_id, cursor, limit, customer_ref)
        return self._client.get(WORKFLOW_EXECUTIONS_PATH, params=params)

    def get_execution(self, execution_id: str, *, customer_ref: Optional[str] = None) -> Dict[str, Any]:
        """One run: {"execution": {...}}, as in list_executions(). A run that is not yours is
        404 NOT_FOUND."""
        path = fill_path(WORKFLOW_EXECUTION_BY_ID_PATH, id=execution_id)
        return self._client.get(path, params=customer_query_params(customer_ref))

    def retry_execution(self, execution_id: str, *, customer_ref: Optional[str] = None) -> Dict[str, Any]:
        """Retry a run that failed or partly completed (scope workflows:write): only the
        actions that did not complete run again. {"execution": {...}} is the run after the
        retry, which can have failed again: read its status. A run that never started
        (NOT_STARTED) is started as a new run, with an id of its own.

        When nothing ran, PlatformXeAPIError has status 409 and one of
        WORKFLOW_RETRY_REFUSALS as its code. An action that had no clear answer
        (RECEIVER_TIMED_OUT, say) may have taken effect, and is then done twice. The call
        waits for the run and is not sent again after no answer, which is an error even with
        fail_open: read the run before you retry it again."""
        return self._client.post(
            fill_path(WORKFLOW_EXECUTION_RETRY_PATH, id=execution_id),
            **slow_once(self._client), **customer_call(customer_ref))

    def event_outcomes(self, *, days: Optional[int] = None, customer_ref: Optional[str] = None) -> Dict[str, Any]:
        """What became of the events you sent: {"days", "since", "notAccepted", "events": [...]}.

        days is 1 to 30 (7 when absent). Each item of events is one name: how many were sent,
        and how many are in each of WORKFLOW_EVENT_OUTCOMES, which add up to it. status is
        "DRIFT" when none that should have been acted on was, "NO_SUBSCRIBER" when nothing
        listens to it, else "OK"; the names that need a look come first. notAccepted counts
        the events refused with 402 when they were sent; None with a customer_ref."""
        return self._client.get(WORKFLOW_EVENT_OUTCOMES_PATH, params=event_outcome_query_params(days, customer_ref))

    def list_history(
        self, workflow_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None,
        customer_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """The changes to one trigger, newest first: {"changes": [...], "nextCursor"}. Pass
        nextCursor back as cursor until it is None. limit is 1 to 100 (20 when absent).

        Each change has an action (CREATED, CHANGED, SWITCHED_ON, SWITCHED_OFF, DELETED), the
        changedFields by the names update() takes (never their values), changedBy ({"type":
        API_KEY, MEMBER or PLATFORMXE, "name"}) and changedAt. A trigger older than this history has
        only the changes made since, and a change is kept for 365 days. A trigger that is not
        yours is 404 NOT_FOUND."""
        path = fill_path(WORKFLOW_HISTORY_PATH, id=require_workflow_id(workflow_id))
        return self._client.get(path, params=history_query_params(cursor, limit, customer_ref))

    def evaluate(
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
        """Evaluate an event. event_type is one of the values on
        https://docs.platformxe.com/services/workflows/event-types (any other is 400
        VALIDATION_ERROR). entity_data is your own parameters for the event: what the triggers'
        conditions and templates read; for a business event type PlatformXe defines no fields.
        It is optional: {} is sent as {}, None is omitted (payload= is its deprecated name).
        Each result item's actionsExecuted[].status is one of WORKFLOW_ACTION_STATUSES; an item
        with no executionId recorded no execution."""
        body = evaluate_request_body(
            event_type, entity_data, payload=payload, entity_type=entity_type, entity_id=entity_id,
            source_app=source_app, metadata=metadata, dry_run=dry_run,
        )
        return self._client.post("/api/v1/workflows/evaluate", json=body)

    def dry_run(
        self,
        workflow_id: str,
        context: Optional[Dict[str, Any]] = None,
        *,
        entity_data: Optional[Dict[str, Any]] = None,
        customer_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Dry-run one trigger against entity data (no actions run): POST /api/v1/workflows/{id}.
        Returns {"dryRun": {wouldMatch, conditionsEvaluated, actionsWouldExecute, ...}}.

        A trigger on your own event is tried on the event's ``payloadExample``
        when no entity data is given (``sample`` says which); entity data its
        schema refuses is answered with ``sampleErrors``."""
        body = dry_run_request_body(context, entity_data)
        path = fill_path(WORKFLOW_BY_ID_PATH, id=require_workflow_id(workflow_id))
        return self._client.post(path, json=body, **customer_call(customer_ref))
