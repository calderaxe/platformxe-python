# PlatformXe Python SDK

Official Python SDK for the [PlatformXe](https://platformxe.com) API — messaging, storage, OCR, PDF, identity, fraud detection, webhooks, workflows, custom events, and authorization (RBAC + ABAC + ReBAC + Federation).

[![Version](https://img.shields.io/badge/version-1.7.0-blue)](https://github.com/calderaxe/platformxe-python/releases/tag/v1.7.0)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](https://www.python.org/)

## Install

```bash
pip install "platformxe @ git+https://github.com/calderaxe/platformxe-python@v1.7.0"
```

The package is not yet published on PyPI; install it from the GitHub release tag above.

The SDK supports Python 3.9+ and ships with `httpx` as its only runtime dependency.

## Quick start

```python
from platformxe import PlatformXeClient

client = PlatformXeClient(api_key="pxk_live_…")

# Send a transactional email
client.messaging.send_email(
    to="user@example.com",
    subject="Welcome",
    html="<h1>Hello</h1>",
    from_="Your App <hello@yourapp.com>",
)

# Resolve a Nigerian identity
# The key must name identity:resolve; purpose is required (1.12.0).
profile = client.identity.resolve(
    type="BVN",
    value="22012345678",
    purpose="tenant onboarding",
    consent_reference="consent_abc",
)
```

## Async usage

```python
from platformxe import AsyncPlatformXeClient

async with AsyncPlatformXeClient(api_key="pxk_live_…") as client:
    await client.messaging.send_email(
        to="user@example.com",
        subject="Welcome",
        html="<h1>Hello</h1>",
        from_="Your App <hello@yourapp.com>",
    )
```

## Configuration

```python
client = PlatformXeClient(
    api_key="pxk_live_…",                # required
    base_url="https://platformxe.com",   # optional — defaults to production
    timeout=10.0,                         # optional — seconds
    retries=2,                            # optional — retried on 5xx + network errors
    fail_open=False,                      # optional — return error dict instead of raising
)
```

`base_url` accepts the regional production endpoint or a self-hosted PlatformXe instance.

## Surface

| Namespace | Domain |
|-----------|--------|
| `client.messaging` | Transactional email, SMS, WhatsApp click-to-chat |
| `client.storage` / `client.documents` | Media + fixed-storage upload, signed URLs; `documents.categories` / `documents.settings` (1.12.0) |
| `client.ocr` / `client.pdf` / `client.qr` | OCR, PDF generation (`pdf.generate`: HTML or a stored template to a stored PDF with a signed URL, or base64, 1.14.0), QR encoding (`qr.generate_batch`: stored QR images and an optional zip, 1.14.0) |
| `client.ai` | AI & Vision gateway — `complete` (with `toolsets`, 1.16.0), `messages` (native Claude messages, 1.16.0; `actor`, 1.17.0; `actors`, 1.18.0), `extract`, `profile`, `usage` (1.7.0) |
| `client.media` / `client.streaming` | Check a video at a URL (`probe`), ingest it (`ingest`, `get_ingest`), send it for streaming and read it (`submit`, `get_asset`) (1.27.0) |
| `client.ai_tools` | The platform tools a key may use in the server-side tool loop: `list()` (scope `tools:platform.read`, 1.16.0) |
| `client.vision` | Image analysis — `analyze_room` (1.7.0) |
| `client.identity` | Identity resolution + Nigerian KYC (BVN, NIN, liveness, face match) |
| `client.audit` | Decision + mutation audit log query/export |
| `client.webhooks` | Outbound webhook endpoints |
| `client.templates` | Content templates |
| `client.workflows` | Event-driven automations, and their runs (1.28.0), for each of your customers (`customer_ref`, 1.30.0); `verify_app_action()` checks a request to your app (1.32.0); `event_outcomes()`, what became of the events you sent (1.33.0) |
| `client.domains` | Sending domain management |
| `client.events` | Built-in event ingestion + log + subscriptions |
| `client.events.custom` | Tenant-defined custom events (Phase 9A) |
| `client.events.custom.marketplace` | Cross-tenant marketplace (Phase 9C, PRO+) |
| `client.events.custom.federation` | Cross-org event fan-out (Phase 9D + Pattern 3, ENTERPRISE) |
| `client.threads` | Caldera Threads contextual messaging |
| `client.exports` | Async data export jobs |
| `client.usage` | Usage + billing reads |
| `client.billing` | The key's organisation's invoices: `list_invoices` / `get_invoice` (scope `billing:read`, money as kobo strings, 1.14.0) |
| `client.license` | The key's organisation's Enterprise License: `get()` (scope `license:read`; effective plan and its source, exemption, and the covering license's state, validity, edition and the plugins granted to this organisation; never money, 1.15.0) |
| `client.search` | Federated search query |
| `client.issues` | Tenant-reported issues / support cases |
| `client.whoami` | API-key resolution + telemetry helpers |
| `register()` | Module-level standalone bootstrap helper |

Fraud Detection (`client.fraud`) and Authorization (`client.permissions`) are documented in the gated sections of [docs.platformxe.com](https://docs.platformxe.com/services/fraud-detection/overview), available on request (sales@platformxe.com).

## Product AI and vision (1.7.0)

Every call runs under the AI profile for *(your API key's caller service, `feature_key`)*, which sets the allowed providers / models, size limits, policy and daily caps. Scopes: `ai:complete` (600 requests/hr/key) for `client.ai`, `vision:analyze` (2,000/hr/key) for `client.vision`.

```python
reply = client.ai.complete(
    feature_key="guest-concierge",
    provider="gemini",
    messages=[{"role": "user", "content": "What time is check-out?"}],
)

invoice = client.ai.extract(
    feature_key="document.freeform",
    system_prompt="Extract the invoice fields.",
    user_prompt=text,
    output_json_schema={"type": "object", "properties": {"total": {"type": "number"}}, "required": ["total"]},
    model_tier="FAST",
)

profile = client.ai.profile("guest-concierge")        # limits + today's usage
usage = client.ai.usage(feature_key="guest-concierge")  # default: last 30 days

room = client.vision.analyze_room(
    room_categories=["KITCHEN", "BEDROOM"],
    want_alt_text=True,
    image_url=image_url,
    idempotency_key=f"photo-{photo_id}",   # sent as x-idempotency-key
)
if room["aiStatus"] == "FALLBACK":
    ...  # provider timeout: a deterministic answer, never cached under the key
```

Errors raise `PlatformXeAPIError` with the closed code set (`BAD_REQUEST`, `AI_PROFILE_NOT_FOUND`, `AI_PROFILE_DISABLED`, `AI_POLICY_DENIED`, `CONFLICT`, `AI_OUTPUT_BLOCKED`, `AI_OUTPUT_INVALID`, `AI_QUOTA_EXCEEDED`, `AI_NOT_CONFIGURED`, `AI_MODEL_UNAVAILABLE`, `VISION_NOT_CONFIGURED`, `AI_UPSTREAM_ERROR`, `SERVER_ERROR`). `err.details["path"]` names the failing value on `AI_OUTPUT_INVALID`; `err.retry_after` is the Retry-After seconds (to the next UTC midnight) on `AI_QUOTA_EXCEEDED`. API errors are never retried by this client. `AI_MODEL_UNAVAILABLE` (503) means the AI gateway account cannot use the requested model — paid gateway credits are required; `err.message` is the fixed text "The AI service account cannot use this model right now." and `err.details["model"]` names the model (not `AI_NOT_CONFIGURED`, which is a missing or rejected key). `CONFLICT` (409) comes from `knowledge.upsert_document` when the collection + source_ref is held by another organisation's document under the same caller service (until the organisation-keyed contract migration); use a different `source_ref`, retrying does not fix it.

### Native messages and server-side tools (1.16.0)

`client.ai.messages(...)` (`POST /api/v1/ai/messages`, scope `ai:complete`) takes the Anthropic Messages request shape on the Claude 5.5 models, governed by the same AI profile as `complete`: `system`, `messages` with content blocks, `effort` (capped by the profile's `maxEffort`), `output_schema` (structured output, when the profile allows it), caller `tools` with `tool_choice` "auto" or "none" ("auto" or left out with `toolsets`), `max_tokens`. No streaming. After a server-side fallback the reply's content starts at the last `fallback` block (that block included). `output_schema` needs an object root, every object node `additionalProperties: False`; `pattern`, `minItems` 0 or 1 and the supported `format`s pass, numeric and length bounds are refused (400). `toolsets=["platform.read"]` (on `messages`, or on `complete` with a Claude 5.5 model named by its gateway slug, e.g. `"anthropic/claude-sonnet-5.5"`; `messages` takes the Anthropic id, e.g. `"claude-sonnet-5-5"`) runs PlatformXe's read-only tools in a loop over the key's own organisation; the key needs `tools:platform.read` and every toolset must be on the profile. The answer's `toolRuns` lists each tool call. `client.ai_tools.list()` (`GET /api/v1/ai/tools`) answers the tools the key may use.

```python
tools = client.ai_tools.list()  # {items: [{name, version, description, inputSchema, dataClasses, toolset}], total}
reply = client.ai.messages(
    feature_key="ops-assistant",
    model="claude-sonnet-5-5",
    messages=[{"role": "user", "content": "How many webhook deliveries failed today?"}],
    toolsets=["platform.read"],
)
text = "".join(b["text"] for b in reply["message"]["content"] if b["type"] == "text")
```

New closed codes: `AI_BUDGET_EXCEEDED` (429, a spend budget; `err.retry_after` runs to the period's end, also on vision; `err.details["reason"]` is `"BUDGET_UNAVAILABLE"` when a hard budget could not be checked, and a tool-loop refusal carries no `period`, so read `err.details.get("period")`), `AI_REFUSED` (422, the model declined; no content, the call is billed; `err.details["category"]`), `AI_TOOLSET_DENIED` (403), `AI_TOOL_FAILED` (502, the tool round trip itself broke) and `AI_LOOP_LIMIT` (422, `err.details["reason"]` TURNS, CALLS or DEADLINE). Model calls are never retried.

### Acting for a person (1.17.0)

`client.ai.messages(..., actor={"ref": ..., "permissions": [...], "grant": ...})` names the person a first-party Caldera app's own tools act for (types 3.19.0 `actor`). `ref` is the person's id in your app (1 to 64 of A-Z a-z 0-9 _ -); `permissions` holds at most 32 canonical prefixed keys (e.g. `"CN:REQUESTS:VIEW"`; missing or `None` is sent as `[]`, never null); `grant` is opaque (at most 4,096 base64url characters), forwarded only to the tool's own app and never stored, logged or returned. A first-party app's tool is offered only when `permissions` holds its `requiredPermission`; `ai_tools.list()` items carry `sourceApp` and `requiredPermission`. Only the app's own organisation can use its tools (scope `tools:{app}.read`, named on the key). When none of the requested toolsets has a usable tool, the call answers 403 `AI_TOOLSET_DENIED` before any model call, and `err.details["reason"]` says why: `"SOURCE_UNAVAILABLE"` (the app's tools are switched off or cannot be read: fall back to a path without tools), `"DATA_CLASS"` (refused by the profile's data classes) or `"NOT_ALLOWED"` (not on the profile, or the key or actor may use none of them). Fall back only on `"SOURCE_UNAVAILABLE"`. With several toolsets requested, the call runs (and is billed) when any one still has a usable tool. `AI_TOOL_FAILED` (502) comes after model spend.

### Caldera's operator console (1.18.0)

`client.ai.messages(..., actors={"lettings": {"ref": ..., "permissions": [...], "grant": ...}, ...})` is for Caldera's own operator console, which calls with a platform key (types 3.20.0 `actors`). One entry per Caldera app (`xadmin`, `lettings`, `concierge`, `chats`): that app's id for the person, at most 64 permission keys with that app's prefix (`XA:`, `LT:`, `CN:`, `CH:`; missing or `None` is sent as `[]`) and that app's own `grant` (required). Each entry is forwarded only to its own app's tools. `actor` and `actors` together raise `ValueError`; an organisation key sending `actors`, or a platform key sending `actor`, is 400.

## Fraud event intake (1.20.0)

Send your own accounts, customers and transactions to Fraud Detection. Account numbers, phones, emails, BVNs and other identifiers never leave your side: you turn each into a token with a key only you hold, and send the token.

```python
import os
from platformxe import PlatformXeClient
from platformxe.tokens import token_key_id, tokenise

client = PlatformXeClient(
    api_key="pxk_live_...",
    fraud_licensee="YOUR_ORGANISATION_ID",  # the organisation this deployment was licensed for
)
key = bytes.fromhex(os.environ["FRAUD_TOKEN_KEY"])  # raw bytes, not the hex text
key_id = token_key_id(key)  # also checks the key, before any value

client.fraud.connect(packs=["banking"])  # raises FraudLicenseError when this deployment may not send

result = client.fraud.ingest_events({
    "sourceId": "YOUR_SOURCE_ID",
    "tokenKeyId": key_id,
    "events": [{
        "eventType": "bank.transfer",
        "sourceEventId": "TRX-1001",
        "occurredAt": "2026-12-18T09:14:03Z",
        "amountMinor": 4500000,  # kobo
        "currency": "NGN",
        "entityRefs": [
            {"role": "debtor", "entityType": "bank.account", "externalRef": tokenise("account", "000013:0123456789", key)},
            {"role": "creditor", "entityType": "core.bank_account_external", "externalRef": tokenise("account", "999992:8031234567", key)},
        ],
    }],
})
for issue in result["issues"]:
    print(issue["list"], issue["index"], issue["code"], issue.get("field"))
```

**Connect first, then send.** Fraud packs are activated by your Enterprise License. `connect` checks that the key belongs to `fraud_licensee`, that the organisation's license lets it send events, and that each pack you name is covered and active. It returns the license position, which `client.fraud.license()` also gives, without refusing. Without `packs`, one active pack is enough; `accept_trial=False` refuses a trial license. `ingest_events` and `event_catalog` make the same check by themselves, with the options of the last `connect` you made (of two that overlap too, and whether it passed or was refused), and go by one answer for 10 minutes. A call that is waiting for its check when you `connect` does not go by the answer it was waiting for: it goes by the one `connect` gets, or, when `connect` has already been refused, asks once more and goes by that.

**Keep one `PlatformXeClient` for the life of the process.** The check is one of the key's 1,200 calls an hour. A new client for each batch checks each time, which doubles the calls.

A refusal is a `FraudLicenseError`, and nothing was sent. When the license is refused while a call waits to be sent again after no answer, the call is not sent again, and you get the same error (1.27.0): an earlier attempt may have been stored. Its `code` is one of:

| Code | Meaning |
|---|---|
| `LICENSEE_NOT_SET` | The client has no `fraud_licensee` |
| `LICENSEE_MISMATCH` | The key belongs to another organisation |
| `LICENSE_REQUIRED`, `LICENSE_EXPIRED`, `LICENSE_REVOKED` | No live license covers a pack that is switched on |
| `LICENSE_REGISTRATION_CHANGED` | The organisation's verified registration is no longer the one its license was issued for |
| `LICENSE_TYPE_REFUSED` | The license is a trial, and `accept_trial` is `False` |
| `PACK_NOT_COVERED` | The license does not cover a pack you named |
| `PACK_NOT_ACTIVE` | A pack you named is not switched on, or no pack is |
| `TERMS_NOT_ACCEPTED` | The current Fraud Detection terms are not accepted |
| `NOT_READY` | Any other reason; the message holds the server's code |

When the check itself fails (no answer, a 5xx), you get the usual error of a request, whatever `fail_open` says, and nothing was sent. The server is the enforcement: the organisation comes from the key, and the packs from its live grants. This check can be edited out by whoever holds the code. It gives an early, clear refusal, and stops one customer's deployment being run with another customer's key.

`tokenise` makes no request and reads no license, so it runs in a network with no way out. Tokens are of use only to the licensed organisation whose key made them.

**Token types:** `account`, `phone`, `email`, `bvn`, `nin`, `device`, `card`, `address`, `ip`, `person`, `document` and `reference`. Equal values give equal tokens however they are written (`0803 123 4567` and `+234 803 123 4567`), and the TypeScript, Python and Go SDKs give the same token. Write an account as `<six-digit bank code>:<ten digits>`, an IBAN on its own, or `<BIC>:<account>`.

**The key** is at least 32 random bytes. Make it once (`openssl rand -hex 32`), keep it in your secret store, and never send it to PlatformXe. Pass the raw bytes: a key that is text (hex, base64 or anything else typed) is refused, because the same key decoded in another system would give other tokens. With another key every token is different, so nothing new matches what you have already sent.

**Values that are refused.** A value that is not one of its type, that says there is none (`N/A`, `unknown`, `0000`), or that holds a character newer than Unicode 13.0 (2020), raises `ValueError`. The message never holds the value. Leave that field out, or skip the record: never send the plain value in its place.

**Read `result["issues"]` on every call.** A refused item does not stop the others, so a call that succeeds can still have refused items. Each issue names the list, the item's place in it, a code and, where there is one, the field. A refusal of the whole call (for example 409 `TOKEN_KEY_MISMATCH`, 400 `BAD_REQUEST` for over 500 items, or 413 `PAYLOAD_TOO_LARGE` for over 4 MiB) is an error, and nothing was stored. `"dryRun": True` checks everything and stores nothing; a developer sandbox key must use it. `client.fraud.event_catalog()` lists the types and fields you can send.

**Sending again is safe.** Keep the same `sourceEventId` for the same event. If a call got no answer, send the same batch again: events already stored are counted as duplicates, not stored twice. The client re-sends by itself only when no answer came back (`retries`); a 429 or any other API error is raised at once. A call that still has no answer raises `PlatformXeError`, whatever `fail_open` says. A call waits up to 65 seconds.

Limits: 500 events and 500 entities a call, 4 MiB, 1,200 calls an hour for each API key. Scope: `fraud:ingest`.

**The async client** has the same `client.fraud`, awaited, from 1.27.0: `AsyncPlatformXeClient(api_key=..., fraud_licensee=...)`. `tokenise` is a plain function, for both.

## Staff access records (1.32.0)

Tell Controls Assurance who was given or lost which access, so that it can say whether a member of staff was allowed to do what they did. Staff are sent as tokens: make them with `tokenise("person", ...)` from the same staff id and key as the staff on your events, or they match nobody. Everything else is a code of your own, never a name or free text.

```python
import os
from platformxe import PlatformXeAPIError, PlatformXeClient
from platformxe.tokens import token_key_id, tokenise

client = PlatformXeClient(api_key="pxk_live_...", fraud_licensee="YOUR_ORGANISATION_ID")
key = bytes.fromhex(os.environ["FRAUD_TOKEN_KEY"])
head = {"sourceId": "YOUR_SOURCE_ID", "tokenKeyId": token_key_id(key)}


def staff(staff_id):
    return tokenise("person", staff_id, key)


# Each change, as it happens
sent = client.fraud.send_access({**head, "changes": [{
    "sourceChangeId": "IAM-20931",
    "change": "granted",  # or "revoked"
    "staff": staff("EMP-0417"),
    "system": "core-banking",
    "permission": "TRANSFER_APPROVE",
    "occurredAt": "2026-12-18T09:14:03Z",
    "actor": staff("EMP-0101"),
    "approvers": [staff("EMP-0022")],
    "expiresAt": "2027-01-01T00:00:00Z",  # leave out when no end is set
    "reasonCode": "LEAVE_COVER",
}]})
for issue in sent["issues"]:
    print(issue["index"], issue["code"], issue.get("field"))

# A full list of who holds what in one system: when you start, then every month
try:
    page = client.fraud.send_access({**head, "list": {
        "system": "core-banking",
        "listId": "core-banking-2026-12",
        "asOf": "2026-12-01T00:00:00Z",
        "totalLines": 2,  # of the whole list, over all its pages
        "lines": [
            {"staff": staff("EMP-0022"), "permission": "TRANSFER_APPROVE"},  # no end is set
            {"staff": staff("EMP-0388"), "permission": "LIMIT_CHANGE", "expiresAt": "2026-12-15T00:00:00Z"},
        ],
    }})
    print(page["list"]["state"])  # "receiving", "complete" or "not_compared"
except PlatformXeAPIError as err:
    lines = (err.details or {}).get("issues")  # a page refused for its lines names them
    if not lines:
        raise
    for line in lines:
        print(line["index"], line["code"], line.get("field"))
```

- **Read `result["issues"]` on every call of changes.** A refused change does not stop the others. `TOO_OLD` means that `occurredAt` is before the period you keep data for, or before what has already been deleted; a full list tells of older access that is still held.
- **Read `result["list"]["state"]` on every page.** The list counts only when it is `complete`: when its different lines number `totalLines`. `not_compared` means that another list with the same or a later `asOf` is already complete: send no more of this one. A page with one bad line is refused whole: a 400 `BAD_REQUEST`, with the lines in `err.details["issues"]`.
- **Send times, not dates,** with `Z` or an offset, and put `expiresAt` on the lines of a list too: a line without one says that no end is set. Send a change of role as one change for each permission it gives or takes, and never one removal under two `sourceChangeId`s.
- **Codes are matched exactly,** capitals included. `system`, `permission` and `listId` may hold spaces, but not at either end; `sourceChangeId` and `reasonCode` may not hold any. A code that is only a number of 13 to 19 digits, with or without separators (`20261218-000123`), is `INVALID_VALUE`, because it could be a card number: put a letter at both ends, tight against the digits (`C20261218-000123C`). One in front alone is still refused at times.
- **Sending again is safe,** and there is no idempotency key. Keep the same `sourceChangeId`, or the same `listId` and lines: what is stored already is counted as duplicates. The client re-sends by itself only when no answer came back (`retries`); a 429 or any other API error is raised at once. After a 409 `BUSY`, send the call again after `err.retry_after` seconds (30).
- **`LIST_CHANGED` and `LIST_CLOSED`** (409) refuse a page. After `LIST_CHANGED`, send the whole list again with a new `listId`. `LIST_CLOSED` means that the list is finished and the page has a line that is not in it, or that five others were begun after it and it was dropped: the message says which, and what to send.
- **`CAPACITY_REACHED`** (409): sending again does not help until there is room. A call that only ends access may still fit, so send each removal in a call of its own.

Each attempt waits up to 155 seconds, whatever the client's `timeout`: the page that completes a large list takes longest. With the default 2 retries, a call that gets no answer can take almost 8 minutes. `"dryRun": True` checks everything and stores nothing; a developer sandbox key must use it. A lost call is an error, whatever `fail_open` says. Controls Assurance must be switched on (409 `CONTROLS_NOT_ACTIVE`).

Limits: 500 changes or 500 lines a call, 4 MiB, 20 systems in one call of changes, 200,000 lines a list, 10 approvers a change, 128 characters a code. Scope: `fraud:ingest`; its 1,200 calls an hour for each API key are shared with event intake.

The async client has it too, awaited: `await client.fraud.send_access(...)`.

## Pattern 3 — external webhook peers (1.5.0)

Custom Event Federation supports peers addressed by URL + HMAC secret instead of a tenant org id — useful when the receiving system isn't on PlatformXe.

```python
result = client.events.custom.federation.add_external_peer(
    group_id,
    label="Booking.com",
    webhook_url="https://booking.example.com/inbound/platformxe",
    headers={"Authorization": "Bearer xyz"},
)
secret = result["data"]["secret"]   # 'whsec_…' — store immediately, shown ONCE
peer_id = result["data"]["peer"]["id"]

# Remove later:
client.events.custom.federation.remove_external_peer(peer_id)
```

The receiving endpoint verifies inbound POSTs with `X-Caldera-Signature-V2: sha256=<hex>` = HMAC-SHA256(secret, `{X-Caldera-Timestamp}.{raw body}`), a 5-minute timestamp window and `X-Caldera-Delivery-Id` as the replay key. The legacy body-only `X-Caldera-Signature` (HMAC of the raw body alone) is replayable and is sent for compatibility only until **2027-04-30**, when `X-Caldera-Signature` switches to the V2 value. See the [federation reference](https://docs.platformxe.com/sdk/federation) for the full wire format.

## Error handling

Every method raises `PlatformXeAPIError` on 4xx/5xx responses, or `PlatformXeError` on transport failures. Set `fail_open=True` to receive the API's error envelope as a dict instead — useful for non-blocking permission checks.

```python
from platformxe import PlatformXeError, PlatformXeAPIError

try:
    client.messaging.send_email(to="user@example.com", subject="…", html="…", from_="Your App <hello@yourapp.com>")
except PlatformXeAPIError as err:
    # err.code, err.message, err.status_code — plus err.details (the envelope's
    # error.details, or None) and err.retry_after (Retry-After seconds, or None)
    ...
except PlatformXeError as err:
    # Network / configuration error
    ...
```

`fraud.decide` and `fraud.shadow_decide` raise `PlatformXeAPIError` with status 400 and `err.code == "CARD_NUMBER_REFUSED"` when the request carries a card number or a card field (`pan`, `cvv` ...): send a token, never card data. The message names where the value was, never the value.

## Versioning

| Package | Version |
|---------|---------|
| `platformxe` (this) | **1.34.0** pending, not tagged (2026-12-31, platformxe#37, NO-DRIFT with types 3.44.0; follows 1.33.0). A trigger can send another of your own events, with an `EMIT_CUSTOM_EVENT` action; `EVENT_REFUSED` and `CHAIN_TOO_LONG` in `WORKFLOW_ACTION_REASONS` say why one was not sent. Additive. Before it: **1.33.0** pending, not tagged (2026-12-30, platformxe#37, NO-DRIFT with types 3.41.0; follows 1.32.0). `workflows.event_outcomes(days=, customer_ref=)`, sync and async: what became of the events you sent, by name. The counts are `WORKFLOW_EVENT_OUTCOMES`. Additive. Before it: **1.32.0** pending, not tagged (2026-12-30, platformxe#37; follows 1.31.0). `verify_app_action(raw_body, headers, secret)` checks the request that an `APP_ACTION` sends to your app and returns it; it raises `AppActionError`, whose `code` says why a request was refused. Pass the body as it arrived. It also has staff access records (2026-12-28, NO-DRIFT with types 3.34.0): `client.fraud.send_access` (`POST /api/v1/fraud/access`, scope `fraud:ingest`), sync and async: staff access changes, and full lists of who holds what, for Controls Assurance. Additive. Before it: **1.31.0** pending, not tagged (2026-12-30, platformxe#37, NO-DRIFT with types 3.40.0; follows 1.30.0). Your app can answer an `APP_ACTION` with `not_needed`: `APP_ACTION_OUTCOMES` has it, and `WORKFLOW_ACTION_REASONS` has `NOT_NEEDED`. The request it receives has `event.idempotencyKey`. Before it: **1.30.0** pending, not tagged (2026-12-30, platformxe#37, NO-DRIFT with types 3.39.0; follows 1.29.0). Your customers are kept apart: `customer_ref` is your own id of one of them, 1 to 128 printable ASCII characters, never a name or an email address. `events.custom.register` and `dry_run` take `customer_required=True`: every emit must then name a customer (else 400 `customer_required`). `events.custom.emit` and `dry_run_emit` take `customer_ref`. `workflows.create` takes `customerRef` or `allCustomers`, `update` takes `allCustomers`, and a rule of `put_bundle` may have `allCustomers`; `put_bundle(..., customer_ref=)` is the bundle of one customer, with a revision of its own. Every other method of a trigger or a run takes `customer_ref`, sync and async: another customer's is answered as a missing one. There an empty `customer_ref` raises `ValueError` before any request, and `None` is every customer. `workflows.list(code=)` finds a trigger by its code. Additive. Do not send it to an API older than the release that has it: most routes ignore it, and your customers would be mixed. |
| `platformxe` (1.29.0) | **1.29.0** pending, not tagged (2026-12-29, tenured and ephemeral custom event registrations, platformxe#37; follows 1.28.0): `events.custom.register(..., expires_at=)` (an ISO 8601 string with an offset, or a timezone-aware `datetime`; a naive one raises `ValueError` before any request) sends `expiresAt` and registers an ephemeral event: strictly in the future and at most 365 days ahead (else 400 `VALIDATION_ERROR` naming `expiresAt`); from that instant it reads `status: "archived"` (emits refused, never the latest version) and it is deleted 30 days later. Its federation pushes stop at the expiry (and when a registration is archived); it is kept archived while a marketplace listing, a fork or a workflow run still names it. A marketplace listing, a fork's answer and a federation push carry `sourceExpiresAt` (the end of the publisher's event, or `None`). Without it the registration is tenured (kept until it is archived). Re-registering a version with another lifetime is 409 `version_already_exists`. On Basic, an ephemeral version published (by `register` or `update` / `publish`) while a tenured version of the event is live is 409 `ephemeral_publish_would_supersede_tenured`, nothing written. `events.custom.dry_run(..., expires_at=)` takes the same forms; the API checks its window there too, only for a version the organisation does not hold yet. `events.custom.list(..., lifetime=)` filters by `"tenured"` or `"ephemeral"`; every registration answer (register, `get`, `list` items) carries `lifetime` and `expiresAt`; `CUSTOM_EVENT_LIFETIMES` names the two. A lifetime cannot be changed after registration (not in this release). Publishing a version that running workflow triggers do not fit is 409 `rules_would_stop` (`details["rules"]` names them); `stop_rules=True` on `register`, `update`, `publish` and `dry_run` publishes it all the same, and `rulesStopped` in the answer lists them. |
| `platformxe` (1.28.0) | **1.28.0** pending, not tagged (2026-12-28; follows 1.27.0). New: `workflows.list_executions` and `workflows.get_execution`, sync and async (platformxe#37): your workflow runs, why one did not complete, and what became of each action. The codes are `WORKFLOW_RUN_REASONS` and `WORKFLOW_ACTION_REASONS`. `workflows.retry_execution` retries one that did not complete; `WORKFLOW_RETRY_REFUSALS` are the codes when nothing ran. `workflows.list_history` answers what changed on a trigger, and who changed it. `workflows.put_bundle` registers all of your app's rules from its code. An `APP_ACTION` has your own app do a step of a workflow: `APP_ACTION_OUTCOMES` are the answers it may give, and `events.custom.emit` takes `caused_by`, the action that made it emit. `events.custom.emit` and `dry_run_emit` take `subject`, what the event is about. An API older than the release that carries the runs answers 404. |
| `platformxe` (1.27.0) | **1.27.0** pending, not tagged (2026-12-27; follows 1.26.0). **Fix:** `storage.upload_file`, `batch_upload`, `sign_upload`, `register_url` and `list_files` send what the API reads; every call of the five was a 400 (platformxe#86). **Breaking:** `upload_file`, `batch_upload` and `list_files` need `module` and `entity_id` (`list_files` has no pages); `register_url(url, filename, file_size, content_type, ...)` needs all four; the client's own `upload()` and `upload_many()` are gone, as no route reads what they sent. New: `client.media` (`probe`, `ingest`, `get_ingest`) and `client.streaming` (`submit`, `get_asset`) (#13), `identity.demo_resolve` (#14), all sync and async, and `client.fraud` on the async client, with `AsyncPlatformXeClient(fraud_licensee=...)` (#140). `threads.add_participant(rejoin=True)` brings back a participant who was removed (#31). A license refusal stops a fraud send that waits to be sent again (#135). An email with a stored file waits at least 65 seconds and is not sent again after no answer (#58). Neither is an upload, unless you give `upload_file` an `idempotency_key`; a batch waits 305 seconds. For these calls, and `register_url`, no answer is an error, whatever `fail_open` says. |
| `platformxe` (1.26.0) | **1.26.0** pending, not tagged (2026-12-26, platformxe#58; follows 1.25.0): an attachment of `messaging.send_email` may be a stored file of your organisation's, `{"fileId": ..., "filename": ...}`, for files too large to send in the request. The key needs `storage:read` too. No code change: the list is sent as given. Additive. |
| `platformxe` (1.25.0) | **1.25.0** pending, not tagged (2026-12-25, what a screen checked, NO-DRIFT with types 3.30.0; follows 1.24.0): the `fraud.screen` answer has `complete` and `coverage`: no hits means clear only when `complete` is true. `fraud.screen(require_complete=True)` refuses a screen that could not be complete (503 `SCREENING_INCOMPLETE`), and raises when the call was lost, with `fail_open` too. Additive. Also in 1.25.0 (2026-12-27, placeholder BVNs and NINs): `tokenise` raises `ValueError` for a `bvn` or `nin` whose 11 digits are all the same (`11111111111`) or run up or down, with 0 after 9 or 9 after 0 (`12345678901`, `98765432109`); `00000000001` is still taken. No token changes; the shared `tests/token-vectors.json` gains the cases. The catalogue can answer `plainCode` and the format `geohash6` (types 3.31.0). **1.24.0** pending, not tagged (2026-12-25, roles from a linked app, NO-DRIFT with types 3.29.0; follows 1.23.0): `permissions.accept_federation_membership(accepted_roles=)`, `permissions.get_federation_accepted_roles` and `permissions.set_federation_accepted_roles`: the roles a permission federation group may give in your organization, by name (`None` any, `[]` none). Each of the three raises `PlatformXeError` when the call was lost, with `fail_open` too. `permissions.push_federation_permissions` waits at least 65 s, and now replaces and takes back what the group gave before; a line can say `ROLE_NOT_ACCEPTED`, `ROLE_NOT_FROM_GROUP` (the person keeps a role this group did not give) and `takenBack`, and has `roleCreated` when the member had no role of that name. `permissions.list_assignments`, `get_assignment`, `set_assignment` and `delete_assignment` list, give and take roles in your own organization. `fraud.federation.preview` and `push` quote the group id, wait at least 65 s and raise `PlatformXeError` when no answer came, with `fail_open` too; `push(group_id, idempotency_key=)`: without a key it is sent once. Sync and async (`fraud` is sync only). Additive. **1.23.0** pending, not tagged (2026-12-25, permission policies, NO-DRIFT with types 3.28.0; follows 1.22.0): `permissions.check(actor=)`, `permissions.shadow_check(resource=, actor=)`: the attributes policy conditions read. `permissions.update_policy(is_active=)` is sent as `isActive` (it was ignored). `permissions.list_change_logs(from_date=, to_date=)`; the API now answers `{"logs", "pagination"}`, not a bare list. `permissions.get_audit_logs(action=, allowed=, from_date=, to_date=)` and `permissions.export_audit(limit=, offset=)`. `list_federation_groups`, `pull_federation_modules` (every member) and `push_federation_permissions` are typed as the lists they answer, and so are `list_roles`, `get_role_capabilities`, `get_role_module_permissions` and `list_overrides`. A push reports each person: read `error` on every entry. Docstrings: `resolve` holds no resource policies or relationships; `update_relationships` takes `{action, tuple}`; `list_relationships` is a page, newest first. Every id in a permissions path is URL-quoted once, and an empty id, `.` or `..` raises `ValueError` before any request. An empty filter on `list_relationships`, `get_audit_logs`, `list_change_logs` and `export_audit` raises `ValueError` too (it was dropped, so everything was answered); `None` is no filter. `push_federation_permissions` is not sent again after a timeout, which raises `PlatformXeError` with `fail_open` too. Sync and async. **1.22.0** pending, not tagged (2026-12-22, fraud pilot path, NO-DRIFT with types 3.27.0; follows 1.21.0): `license.get()` and `fraud.license()` answers carry `pilots`, the organisation's own live pilot grants (`[{plugin, endsOn}]`, packs before add-ons, `[]` when none; a pilot is never in `license.plugins`); `fraud.rules.transition` documents 409 `PILOT_RULES_LOCKED` (a rule named after a pilot pack's template runs in shadow only). Sync and async. Additive. |
| `platformxe` (1.21.0) | **1.21.0** pending, not tagged (2026-12-20, platformxe#116 / #118; follows 1.20.0): `messaging.send_email(..., no_queue=True)` and `templates.send(..., no_queue=True)` send `noQueue`: an email holding a secret is never stored in the retry queue, and a total failure raises `EMAIL_NOT_ACCEPTED` (503, `retry_after`). Sync and async. Additive. |
| `platformxe` (1.20.0) | **1.20.0** pending, not tagged (2026-12-19, fraud event intake, NO-DRIFT with types 3.24.0; follows 1.19.0): `fraud.ingest_events(body)` (`POST /api/v1/fraud/events`) and `fraud.event_catalog()` (`GET /api/v1/fraud/event-catalog`), scope `fraud:ingest`; the license check in front of them, `fraud.connect()` and `fraud.license()` (`GET /api/v1/fraud/license`), with `PlatformXeClient(fraud_licensee=...)` and `FraudLicenseError`; `platformxe.tokens` with `tokenise` and `token_key_id`. Additive. |
| `platformxe` (1.19.0) | **1.19.0** pending, not tagged (2026-12-12, platformxe#44): **Fix:** `domains.add(domain, provider, from_name=None)` sends the email provider `POST /api/v1/domains` requires (`RESEND`, `SENDGRID` or `MAILGUN`) and `fromName` only when given; it sent only `{"domain"}`, so every call was a 400. `domains.register(...)` is the same call under the name the docs and the TypeScript SDK use. **Breaking:** `provider` is a required argument (a call with the domain alone, which could never succeed, now raises `TypeError` before any request). The domain id is URL-quoted in `get` / `delete` / `verify`. Sync and async. |
| `platformxe` (1.18.0) | **1.18.0** released (tag `sdk-python/v1.18.0`; not yet on the GitHub mirror, which stops at v1.11.0) (2026-11-23, AI gateway P6, NO-DRIFT with types 3.20.0; follows 1.17.0): `actors` on `ai.messages(...)` (sync and async; never with `actor`; an entry's missing permissions sent as `[]`). |
| `platformxe` (1.17.0) | **1.17.0** pending, not tagged (2026-11-23, AI gateway P5, NO-DRIFT with types 3.19.0; follows 1.16.0): `actor` on `ai.messages(...)` (sync and async; missing permissions sent as `[]`), `ai_tools.list()` items carry `sourceApp` and `requiredPermission`. |
| `platformxe` (1.16.0) | **1.16.0** pending, not tagged (2026-11-22, AI gateway, NO-DRIFT with types 3.18.0; follows 1.15.0, the pending Enterprise License release): `ai.messages(...)` (`POST /api/v1/ai/messages`), `ai_tools.list()` (`GET /api/v1/ai/tools`, scope `tools:platform.read`), `toolsets` on `ai.complete` (the answer's `toolRuns`), sync and async; the profile view's governance fields and the five new closed codes are documented. |
| `platformxe` (1.15.0) | **1.15.0** pending, not tagged (2026-11-22, Enterprise License): new `client.license.get()` (`GET /api/v1/license`, scope `license:read`; `{edition: {plan, source}, bypass, license}`). Docs: `fraud.activate` answers `billing` `LICENSED` and 403 `LICENSE_REQUIRED` (after the licensing cut-over, no live license grant naming a fraud pack); `issues.create` answers 409 `CONTACT_LICENSING` for a plan-change request naming PRO or ENTERPRISE (sent to the licensing team as an issue, never a plan change; `details["email"]` is the licensing address, `details["id"]` the request, `details["existing"]` True when an open one was answered); `exports.create_export` of `dataType="invoices"` also needs `billing:read` (403), and `get_export` of one is 404 without it. Sync and async. |
| `platformxe` (1.14.1) | **1.14.1** pending, not tagged (2026-11-22, docs and tests only, no behaviour change): `workflows.evaluate` and `events.ingest` document `entity_data` as your own parameters for the event (what the triggers' conditions and templates read; for a business event type PlatformXe defines no fields): `{}` is sent as `{}`, `None` is omitted, and the API also accepts `null`. `event_type` is one of the values on [Workflow Event Types](https://docs.platformxe.com/services/workflows/event-types); the 400 for any other value, or an unknown entity type, never lists the values. |
| `platformxe` (1.14.0) | Pending with 1.14.0 (2026-11-21, caldera-platformxe spec 03 PM-1): **Fix:** `fraud.decide` / `fraud.shadow_decide` send the body the route reads, `{subject: {id, kind}, action, resource: {kind, id?}, context?}` (they sent flat `subjectId` / `subjectKind` / `resourceKind`: every call was a 400); signatures unchanged. Both document 400 `CARD_NUMBER_REFUSED` (card data in the request). **1.14.0** pending, not tagged (2026-11-20): `pdf.generate(html=None, *, template_id=, data=, options=, idempotency_key=)` (`POST /api/v1/pdf/generate`, scope `pdf:generate`, 100/hr per key; stored answer `{fileId, pdfUrl, expiresAt, size, pages, generatedAt}`, base64 answer `{content, contentType, size, pages, generatedAt}`). **Fix:** `qr.generate_batch(items, *, format=, zip=, url_ttl_seconds=, idempotency_key=)` matches `POST /api/v1/qr/batch` (scope `storage:upload`, 120/hr per key; the route did not exist before, so every call was a 404): each item is stored with a signed URL (`{items, totalGenerated, totalFailed, zip, generatedAt}`). New `client.billing.list_invoices(page=, limit=, status=)` / `get_invoice(invoice_id)` (`GET /api/v1/billing/invoices` and `/{id}`, scope `billing:read`, money as kobo strings). `idempotency_key` sends `x-idempotency-key`. Sync and async. |
| `platformxe` (1.13.0) | **1.13.0** pending, not tagged (2026-11-19): **Fix:** `events.replay` sends `fromTimestamp` / `toTimestamp` (it sent `from` / `to`, which the route never read: every replay was a 400) and takes `event_types`; `events.log` sends `eventTypes` (it sent `eventType`, never read) and takes `event_types`, `from_`, `to`; `events.create_subscription` takes `name` (required by the API) and no longer sends `secret` (never read). `fraud.rules.update` / `transition` take `expected_version` (409 `VERSION_MISMATCH` when the rule was edited since); `fraud.rules.shadow_report` takes `version`. `workflows.dry_run` posts `{entityData}` to `/api/v1/workflows/{id}` (it posted to a `/dry-run` path that does not exist: every call was a 404) and takes `entity_data=`; a context dict is still read (its `entityData` or `payload`); `storage.reorder_files` sends `PATCH` (it sent `POST`, which the route does not take). In `dry_run`, a context whose every key is a trigger-context key (`eventType`, `entityType`, `entityId`, `entityData`, `payload`, `metadata`, `sourceApp`, `dryRun`, `organizationId`, `callerService`) and that carries an `entityData` (else `payload`) object sends that object; any other map is the entity data, sent whole; the workflow id is URL-quoted in `get` / `update` / `delete` / `dry_run`, and an empty id raises `ValueError`. `workflows.list` (sync and async) takes `page`, `limit`, `is_active`, `trigger_type` and `event_type` (it could not reach page 2); `workflows.update` can now change `code`, `triggerType`, `eventType` and `entityType` (409 `DUPLICATE` for a code in use; `None` clears a nullable field). One path filler, `platformxe.services.paths.fill_path(template, **ids)`, URL-quotes each id it fills (`safe=""`) and raises `ValueError` for an empty id, `.` or `..` before any request; it replaces the private `events._fill` and the copies in `subscription_path` and `rule_path`. It covers the workflow, webhook, event-subscription, fraud-rule and custom-events (marketplace, federation) paths only: the other services (documents and more; permissions until 1.23.0) still build their paths with f-strings that insert the id unquoted, a known gap left for a separate sweep. **Behaviour change:** `webhook_path` / `redeliver_path` (every `webhooks.*` call by id) now URL-quote the id (they inserted it as given), and an empty id, `.` or `..` raises `ValueError` in the webhooks, event-subscription, fraud-rule, workflow and custom-events calls (custom events sent an empty id before). `events.ingest` sends `entityData` (it sent `payload`, which `POST /api/v1/events` does not read, so no trigger saw the event data) and takes `entity_data=`, `source_app=` and `metadata=`; `entity_type` and `entity_id` are optional; `payload` is a deprecated alias (it warns), sent as `entityData` when `entity_data` is absent. Docs: 400 `RESTRICTED_EVENT_TYPE` and `restrictedEventTypes` on subscriptions; 400 `RESERVED_SEARCH_APP` on `search.index`; 409 `FEED_MISSING` / `FEED_NOT_REALTIME` on a rule publish; a case resolve records its outcome at once. 1.12.0 released (tag `sdk-python/v1.12.0`, 2026-11-18):  `identity.resolve` (sync and async) takes the required keyword-only `purpose` (1 to 200 characters), sent at the top level; the API answers 400 without it, and a key must name the `identity:resolve` scope (a key of an organisation with no scopes or `*` is answered 403). The answer's `outcome` is `found`, `not_found` (billed) or `provider_down` (not billed). `consent.obtainedAt` is sent only when given. **Breaking:** `resolve_linked` now defaults to `False`, as the API (it was `True`, which billed every linked lookup a provider answered); pass `resolve_linked=True` to keep the old behaviour. Also `identity.verify_business` (2026-11-13). **Fix:** `fraud.rules.publish` / `archive` post to `/api/v1/fraud/rules/{id}/transition` with `{target}` (they posted to `/publish` and `/archive`, which do not exist, so every call was a 404); `fraud.rules.transition(rule_id, target)`, `draft` and `shadow` added, and `RULE_TRANSITIONS` names the allowed moves (a draft rule goes to shadow before it can be published). New: `fraud.rules.shadow_report(rule_id, from_=, to=)`; `documents.categories` (`list` / `create` / `update` / `deactivate`, the tenant category registry) and `documents.settings` (`get` / `update`, `enforceCategories`), sync and async; `patch()` takes query `params`. Docs: `identity.lookup` answers `outcome`, `notFound` / `notFoundBy` and `raw: {provider}` only; `identity.dlq.replay` raises 409 `REPLAY_IN_PROGRESS` and a 500 when the replay did not complete (the row stays unreplayed); `fraud.cases.transition` raises 409 `CASE_AT_MLRO_STAGE` at an MLRO stage; `pdf.rasterize` is limited by the 4.5 MB request body (about 3.3 MB of PDF), not 10 MB. |
| `platformxe` (earlier) | **1.11.0** released (tag `sdk-python/v1.11.0`, 2026-11-08): the async client gains `identity.verify_bvn` / `verify_nin` / `verify_account` / `liveness` / `face_match`, `providers_health`, `identity.dlq`, and `messaging.build_whatsapp_link` / `whatsapp_health`, as the sync client has; `liveness` / `face_match` take optional content types; `check_batch` is annotated as the list it returns; fix: the identity verifications, DLQ replay and `fraud.decide` send their idempotency key as `x-idempotency-key` (the `Idempotency-Key` sent before was ignored). 1.10.0 released (tag `sdk-python/v1.10.0`). |
| `@caldera/platformxe-sdk` (TypeScript) | 1.27.0 *(pending, media, streaming, demo resolve)*, 1.26.0 *(pending, permission policies, accepted roles, what a screen checked)*, 1.25.0 *(licence `pilots`)*, 1.24.0 *(`noQueue`)*; 1.23.1 tagged (2026-12-21; 1.23.0, fraud event intake, is tagged too; 1.22.1, docs only, has no tag of its own) |
| `@caldera/platformxe-types` (TypeScript shapes) | 3.27.0 *(pending, licence `pilots`)* and 3.26.0 *(pending, OCR failure reasons)*; 3.25.0 published; 3.24.0 tagged (2026-12-20, fraud event intake) |
| `github.com/calderaxe/platformxe-go` (Go) | v1.35.0 *(pending, `EMIT_CUSTOM_EVENT` reasons)*, v1.34.0 *(pending, `EventOutcomes`)*, v1.33.0 *(pending, `VerifyAppAction`, staff access records)*, v1.32.0 *(pending, `not_needed`)*, v1.31.0 *(pending, customers kept apart)*, v1.30.0 *(pending, tenured and ephemeral custom events)*, v1.29.0 *(pending, workflow runs)*, v1.28.0 *(pending)*, v1.27.0 *(pending, storage fixes, media, streaming)*, v1.26.0 to v1.23.0 *(pending)*, v1.22.0 *(pending, licence `Pilots`)*, v1.21.0 *(pending, `noQueue`)*, v1.20.0 *(pending, fraud event intake)* and v1.19.0 *(pending, domain registration)*; v1.18.0 tagged |
| `calderaxe/platformxe` (Terraform) | 1.5.6, 1.5.5, 1.5.4 and 1.5.3 *(pending, not tagged)*; 1.5.2 released |

The PlatformXe ecosystem ships **5 published artefacts** that move in lockstep against every API change (the NO-DRIFT policy). The full coverage matrix lives at [docs.platformxe.com/sdk/alignment](https://docs.platformxe.com/sdk/alignment).

## Distribution

The Python SDK is distributed from the GitHub mirror (PyPI publication is a pending follow-up; the `platformxe` name is not on PyPI yet). The source lives in this monorepo at `packages/sdk-python/` and is mirrored to GitHub at [`calderaxe/platformxe-python`](https://github.com/calderaxe/platformxe-python) on every `sdk-python/v*` tag push.

## Documentation

- **API reference + per-domain SDK guides:** [docs.platformxe.com](https://docs.platformxe.com)
- **OpenAPI 3.1 spec:** `https://platformxe.com/api/docs/openapi.json`
- **Status + incidents:** [status.platformxe.com](https://status.platformxe.com)

## License

Proprietary — © 2026 Caldera Technologies Ltd. All rights reserved.
