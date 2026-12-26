# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
#
# CHANGELOG:
# 2026-12-19  v1.20.0  Initial: the license check in front of fraud event intake.
# 2026-12-20  v1.20.0  A send that waited on a read goes by the newer one when a connect was made meanwhile.
# =============================================================================

"""The license check behind ``client.fraud.connect``, ``ingest_events`` and ``event_catalog``.

The server is the enforcement: the organisation comes from the key, and the packs from its live grants. This check can be
edited out by whoever holds the code. It gives an early, clear refusal, and stops one customer's deployment being run with
another customer's key. It holds no licensing rule: it goes by the server's ``ready``, ``problems``, ``covered`` and
``active``.
"""

from __future__ import annotations

import copy
import threading
import time
from concurrent.futures import Future
from typing import TYPE_CHECKING, Any, Callable, Dict, Optional, Sequence, Tuple

from ..exceptions import FraudLicenseError, PlatformXeAPIError, PlatformXeError

if TYPE_CHECKING:
    from ..client import PlatformXeClient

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


class FraudConnection:
    """One client's license check, and the answer it goes by. Safe to use from several threads."""

    def __init__(self, client: "PlatformXeClient", licensee: Optional[str]):
        self._client = client
        self._licensee = licensee
        self._lock = threading.Lock()
        self._options: Tuple[Tuple[str, ...], bool] = ((), True)
        self._kept: Optional[Tuple[Dict[str, Any], float]] = None
        self._reading: "Optional[Future[Dict[str, Any]]]" = None
        # Counts what makes every earlier read out of date: a connect, and a license refusal by the server.
        self._turn = 0

    def license(self) -> Dict[str, Any]:
        # A lost call must raise: the client's fail-open answer is not a position.
        position = self._client._request("GET", "/api/v1/fraud/license", fail_open=False)
        licensee = position.get("licensee") if isinstance(position, dict) else None
        organization_id = licensee.get("organizationId") if isinstance(licensee, dict) else None
        if not isinstance(organization_id, str) or not organization_id:
            raise PlatformXeError("The fraud license answer names no organisation")
        return position

    def connect(self, packs: Optional[Sequence[str]], accept_trial: bool) -> Dict[str, Any]:
        """Asks the server with a read of its own, and judges the answer by its own options.

        From the moment it is made, they bind the sends too, passed or refused, until the next connect: of two that overlap,
        the one made last.
        """
        if isinstance(packs, str):
            raise TypeError('packs must be a list of pack ids, such as ["banking"], not a str')
        own = (tuple(packs or ()), accept_trial)
        licensee = self._stated()
        reading: "Future[Dict[str, Any]]" = Future()
        with self._lock:
            self._options = own
            self._kept = None
            self._reading = reading
            self._turn += 1
        position = self._read(reading)
        self._judge(position, licensee, own)
        # A copy: the caller may change it.
        return copy.deepcopy(position)

    def send(self, call: Callable[[], Dict[str, Any]]) -> Dict[str, Any]:
        """Makes the call if the license lets it."""
        licensee = self._stated()
        position, options = self._position()
        self._judge(position, licensee, options)
        try:
            return call()
        except PlatformXeAPIError as err:
            if (err.status_code, err.code) in _STALE:
                self._forget()
            raise

    def _stated(self) -> str:
        if not self._licensee:
            raise FraudLicenseError(
                "LICENSEE_NOT_SET",
                "Pass the id of the organisation this deployment was licensed for: PlatformXeClient(fraud_licensee=...).",
            )
        return self._licensee

    def _judge(self, position: Dict[str, Any], licensee: str, options: Tuple[Tuple[str, ...], bool]) -> None:
        try:
            _check(position, licensee, *options)
        except FraudLicenseError:
            with self._lock:
                # Not the answer of another connect made since.
                if self._kept is not None and self._kept[0] is position:
                    self._kept = None
            raise

    def _position(self) -> Tuple[Dict[str, Any], Tuple[Tuple[str, ...], bool]]:
        """The kept position, or a new one, and the options that bind it: both as they stand at one moment.

        Sends made while one read is under way share it, and its failure. A read that went out of date while this waited,
        answer or failure, is not gone by: the position is taken again.
        """
        while True:
            with self._lock:
                turn = self._turn
                if self._kept is not None and time.monotonic() < self._kept[1]:
                    return self._kept[0], self._options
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
                    return position, self._options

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

    def _forget(self) -> None:
        with self._lock:
            self._kept = None
            self._reading = None
            self._turn += 1
