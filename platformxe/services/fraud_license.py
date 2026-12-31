# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
#
# CHANGELOG:
# 2026-12-19  v1.20.0  Initial: the license check in front of fraud event intake.
# 2026-12-20  v1.20.0  A send that waited on a read goes by the newer one when a connect was made meanwhile.
# 2026-12-27  v1.27.0 (pending)  platformxe#135: a send that waits to be sent again is checked again when the license was
#   refused meanwhile, or a connect was made; it was sent all the same.
# 2026-12-27  v1.27.0 (pending)  platformxe#140: AsyncFraudConnection, for the async client. LicenseCheck is what the two
#   connections share: the answer they go by and how it is judged.
# =============================================================================

"""The license check behind ``client.fraud.connect``, ``ingest_events``, ``send_access`` and ``event_catalog``.

The server is the enforcement: the organisation comes from the key, and the packs from its live grants. This check can be
edited out by whoever holds the code. It gives an early, clear refusal, and stops one customer's deployment being run with
another customer's key. It holds no licensing rule: it goes by the server's ``ready``, ``problems``, ``covered`` and
``active``.
"""

from __future__ import annotations

import asyncio
import copy
import threading
import time
from concurrent.futures import Future
from typing import Any, Awaitable, Callable, Dict, Optional, Sequence, Tuple

from ..exceptions import FraudLicenseError, PlatformXeAPIError, PlatformXeError

FRAUD_LICENSE_PATH = "/api/v1/fraud/license"

# How long a position is gone by before the server is asked again, in seconds.
KEEP_SECONDS = 600.0

# DUPLICATION: the keys mirror FRAUD_INTAKE_PROBLEMS in src/lib/services/fraud/activation/internal/intake-standing.ts;
# src/lib/api/sdk-fraud-license-codes.test.ts fails CI when they differ. A problem not here is NOT_READY.
PROBLEM_CODES: Dict[str, str] = {
    "LICENSE_EXPIRED": "LICENSE_EXPIRED",
    "LICENSE_REVOKED": "LICENSE_REVOKED",
    "LICENSE_REGISTRATION_CHANGED": "LICENSE_REGISTRATION_CHANGED",
    "LICENSE_REQUIRED": "LICENSE_REQUIRED",
    "DETECTION_PACK_REQUIRED": "NOT_READY",
    "FRAUD_TERMS_REQUIRED": "TERMS_NOT_ACCEPTED",
    "DEMO_ORGANIZATION": "NOT_READY",
    "DELETION_IN_PROGRESS": "NOT_READY",
    "NO_ACTIVE_PACK": "PACK_NOT_ACTIVE",
}

# What a connect asks of the license: the packs, and whether a trial will do.
_Options = Tuple[Tuple[str, ...], bool]
# The moment a send was let through: the turn and the refusals as they stood.
_Mark = Tuple[int, int]

# The server's refusals that say the kept position is out of date.
_STALE = ((403, "LICENSE_REQUIRED"), (409, "NO_ACTIVE_PACK"))


def _check(position: Dict[str, Any], licensee: str, packs: Sequence[str], accept_trial: bool) -> None:
    if (position.get("licensee") or {}).get("organizationId") != licensee:
        raise FraudLicenseError("LICENSEE_MISMATCH", "This API key does not belong to the organisation set as fraud_licensee.")
    if not accept_trial and (position.get("license") or {}).get("type") == "trial":
        raise FraudLicenseError("LICENSE_TYPE_REFUSED", "The license is a trial, and accept_trial is False.")
    problems = [str(p) for p in position.get("problems") or []]
    if position.get("ready") is not True or problems:
        code = PROBLEM_CODES.get(problems[0], "NOT_READY") if problems else "NOT_READY"
        why = ", ".join(problems) or "no reason given"
        raise FraudLicenseError(code, f"The organisation cannot send fraud events now: {why}.")
    standing = {p.get("id"): p for p in position.get("packs") or []}
    for pack_id in packs:
        pack = standing.get(pack_id, {})
        if pack.get("covered") is not True:
            raise FraudLicenseError("PACK_NOT_COVERED", f"The organisation is not licensed for the fraud pack {pack_id}.")
        if pack.get("active") is not True:
            raise FraudLicenseError("PACK_NOT_ACTIVE", f"The fraud pack {pack_id} is not active for the organisation.")


def _options(packs: Optional[Sequence[str]], accept_trial: bool) -> _Options:
    if isinstance(packs, str):
        raise TypeError('packs must be a list of pack ids, such as ["banking"], not a str')
    return tuple(packs or ()), accept_trial


def _checked_answer(position: Any) -> Dict[str, Any]:
    licensee = position.get("licensee") if isinstance(position, dict) else None
    organization_id = licensee.get("organizationId") if isinstance(licensee, dict) else None
    if not isinstance(organization_id, str) or not organization_id:
        raise PlatformXeError("The fraud license answer names no organisation")
    return position


class LicenseCheck:
    """One client's license check: the answer it goes by, and how it is judged. The two connections add how it is read."""

    def __init__(self, client: Any, licensee: Optional[str]):
        self._client = client
        self._licensee = licensee
        # Never held over a wait, so the async connection uses it too.
        self._lock = threading.Lock()
        self._options: _Options = ((), True)
        self._kept: Optional[Tuple[Dict[str, Any], float]] = None
        # The read under way, which the sends made meanwhile share.
        self._reading: Any = None
        # Counts what makes every earlier read out of date: a connect, and a license refusal by the server.
        self._turn = 0
        # Counts the refusals by this check. They leave _turn alone: the sends that shared the read share its refusal.
        self._refusals = 0

    def _mark(self) -> _Mark:
        with self._lock:
            return self._turn, self._refusals

    def _stated(self) -> str:
        if not self._licensee:
            raise FraudLicenseError(
                "LICENSEE_NOT_SET",
                "Pass the id of the organisation this deployment was licensed for: "
                f"{type(self._client).__name__}(fraud_licensee=...).",
            )
        return self._licensee

    def _judge(self, position: Dict[str, Any], licensee: str, options: _Options) -> None:
        try:
            _check(position, licensee, *options)
        except FraudLicenseError:
            with self._lock:
                self._refusals += 1
                # Not the answer of another connect made since.
                if self._kept is not None and self._kept[0] is position:
                    self._kept = None
            raise

    def _bind(self, options: _Options, reading: Any) -> None:
        """A connect: its options bind the sends, and its read replaces any other."""
        with self._lock:
            self._options = options
            self._kept = None
            self._reading = reading
            self._turn += 1

    def _heed(self, err: PlatformXeAPIError) -> None:
        """Lets go of the kept position when the server's refusal says that it is out of date."""
        if (err.status_code, err.code) in _STALE:
            self._forget()

    def _forget(self) -> None:
        with self._lock:
            self._kept = None
            self._reading = None
            self._turn += 1


class FraudConnection(LicenseCheck):
    """The license check of a :class:`PlatformXeClient`. Safe to use from several threads."""

    def license(self) -> Dict[str, Any]:
        # A lost call must raise: the client's fail-open answer is not a position.
        return _checked_answer(self._client.get(FRAUD_LICENSE_PATH, fail_open=False))

    def connect(self, packs: Optional[Sequence[str]], accept_trial: bool) -> Dict[str, Any]:
        """Asks the server with a read of its own, and judges the answer by its own options.

        From the moment it is made, they bind the sends too, passed or refused, until the next connect: of two that overlap,
        the one made last.
        """
        own = _options(packs, accept_trial)
        licensee = self._stated()
        reading: "Future[Dict[str, Any]]" = Future()
        self._bind(own, reading)
        position = self._read(reading)
        self._judge(position, licensee, own)
        # A copy: the caller may change it.
        return copy.deepcopy(position)

    def send(self, call: Callable[[Callable[[], bool]], Dict[str, Any]]) -> Dict[str, Any]:
        """Makes the call if the license lets it.

        ``call`` takes the ``before_retry`` of its request: when a refusal or a connect came since it was let through, the
        license must let it through once more. When that check itself fails, the call ends with its own last error, which says
        what became of it.
        """
        licensee = self._stated()
        mark = self._pass(licensee)

        def before_retry() -> bool:
            nonlocal mark
            try:
                while mark != self._mark():
                    mark = self._pass(licensee)
            except FraudLicenseError:
                raise
            except Exception:
                return False
            return True

        try:
            return call(before_retry)
        except PlatformXeAPIError as err:
            self._heed(err)
            raise

    def _pass(self, licensee: str) -> _Mark:
        """The moment at which the license lets a send through, or the refusal."""
        refusals = self._mark()[1]
        position, options, turn = self._position()
        self._judge(position, licensee, options)
        return turn, refusals

    def _position(self) -> Tuple[Dict[str, Any], _Options, int]:
        """The kept position, or a new one, the options that bind it and the turn: all as they stand at one moment.

        Sends made while one read is under way share it, and its failure. A read that went out of date while this waited,
        answer or failure, is not gone by: the position is taken again.
        """
        while True:
            with self._lock:
                turn = self._turn
                if self._kept is not None and time.monotonic() < self._kept[1]:
                    return self._kept[0], self._options, turn
                shared = self._reading
                if shared is None:
                    reading: "Future[Dict[str, Any]]" = Future()
                    self._reading = reading
            try:
                position = self._read(reading) if shared is None else shared.result()
            except Exception:
                with self._lock:
                    if self._turn == turn:
                        raise
                continue
            with self._lock:
                if self._turn == turn:
                    return position, self._options, turn

    def _read(self, reading: "Future[Dict[str, Any]]") -> Dict[str, Any]:
        """Asks the server, for this call and for those that wait on ``reading``."""
        try:
            position = self.license()
        except BaseException as err:
            with self._lock:
                if self._reading is reading:
                    self._reading = None
            # What stops this thread (KeyboardInterrupt) is not for the others.
            reading.set_exception(err if isinstance(err, Exception) else PlatformXeError("the fraud license check was interrupted"))
            raise
        with self._lock:
            # Not one that _forget let go of, or that a later connect replaced.
            if self._reading is reading:
                self._kept = (position, time.monotonic() + KEEP_SECONDS)
                self._reading = None
        reading.set_result(position)
        return position


class AsyncFraudConnection(LicenseCheck):
    """The license check of an :class:`AsyncPlatformXeClient`: as :class:`FraudConnection`, for the tasks of one event loop.

    Each read is a task of its own, so a caller that is cancelled does not end it for the others.
    """

    async def license(self) -> Dict[str, Any]:
        return _checked_answer(await self._client.get(FRAUD_LICENSE_PATH, fail_open=False))

    async def connect(self, packs: Optional[Sequence[str]], accept_trial: bool) -> Dict[str, Any]:
        """As :meth:`FraudConnection.connect`."""
        own = _options(packs, accept_trial)
        licensee = self._stated()
        self._bind(own, None)
        position = await self._read()
        self._judge(position, licensee, own)
        return copy.deepcopy(position)

    async def send(self, call: Callable[[Callable[[], Awaitable[bool]]], Awaitable[Dict[str, Any]]]) -> Dict[str, Any]:
        """As :meth:`FraudConnection.send`."""
        licensee = self._stated()
        mark = await self._pass(licensee)

        async def before_retry() -> bool:
            nonlocal mark
            try:
                while mark != self._mark():
                    mark = await self._pass(licensee)
            except FraudLicenseError:
                raise
            except Exception:
                return False
            return True

        try:
            return await call(before_retry)
        except PlatformXeAPIError as err:
            self._heed(err)
            raise

    async def _pass(self, licensee: str) -> _Mark:
        """As :meth:`FraudConnection._pass`. A read that went out of date while this waited is not gone by."""
        refusals = self._refusals
        while True:
            turn = self._turn
            if self._kept is not None and time.monotonic() < self._kept[1]:
                position = self._kept[0]
            else:
                try:
                    position = await (self._read() if self._reading is None else asyncio.shield(self._reading))
                except Exception:
                    if self._turn == turn:
                        raise
                    continue
                if self._turn != turn:
                    continue
            # Nothing is waited for from here to the call.
            self._judge(position, licensee, self._options)
            return turn, refusals

    def _read(self) -> "asyncio.Future[Dict[str, Any]]":
        """Starts a read. Sends made while it is under way share it, and its failure."""
        reading = asyncio.ensure_future(self.license())
        self._reading = reading
        # Before any wait on it: the answer is kept by the time a caller goes on.
        reading.add_done_callback(self._settle)
        return asyncio.shield(reading)

    def _settle(self, reading: "asyncio.Future[Dict[str, Any]]") -> None:
        # Asked for in any case, so that a failure nobody waits for is not logged as lost.
        failed = reading.cancelled() or reading.exception() is not None
        # Not one that _forget let go of, or that a later connect replaced.
        if self._reading is reading:
            self._reading = None
            if not failed:
                self._kept = (reading.result(), time.monotonic() + KEEP_SECONDS)
