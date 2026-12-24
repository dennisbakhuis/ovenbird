"""The house curve in the running service: the nightly learner, approval and rollback.

:class:`HouseCurve` runs the learner (:func:`ovenbird.housecurve.learner.compute`) in a
worker thread, at most :data:`LEARN_TIMEOUT_S` waited for, never raising into the service.
A worker that outlives the timeout keeps running; until it ends a new run is skipped, so
runs never overlap:

- nightly at 03:30 local time (``control_timezone``, service clock), and at start when
  the newest candidate is older than the last nightly slot (a missed run is made up);
- on ``POST control/house-curve/refit`` (admin), at most once per :data:`REFIT_SPACING_S`.

A run with parameters stores a *pending* candidate (the pending one before it is
superseded). Nothing changes control: approving a candidate writes its parameters as the
``control_house_curve_*`` settings through the normal configuration apply (a new version,
``base_version`` checked, audited as ``house_curve_approve``); a rollback writes the
previously approved parameters back the same way (``house_curve_rollback``). Both hold
one lock with the candidate store, so an approval, a rollback and a new candidate never
interleave (compare-and-set on the candidate id and status). The free heat written is the
one that matches the sun switch in effect (:func:`~ovenbird.housecurve.payload.free_heat`):
``G0`` while the sun feeds forward, else ``G0`` plus the mean sun, so the controller never
counts the sun twice.

The ``control_house_curve_*`` parameters are ordinary advanced settings: an admin may also
edit them in Settings (expert view) or through ``POST config/apply``; the approval is the
guided path that fills them from a candidate.

``notify_house_curve_proposal`` (off by default) sends "new house curve proposed" through
the notifier when a pending candidate becomes credible.

A ``config.db`` the candidate table cannot be opened in (locked, broken) does not stop the
service: the house curve is *unavailable* (:attr:`HouseCurve.unavailable` names why), its
routes answer ``503`` and the component retries opening it every :data:`SLEEP_CHUNK_S`.
A read never runs the learner: only the component does (at start, nightly) and a refit.
"""

from __future__ import annotations

import asyncio
import functools
import logging
import math
import sqlite3
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final
from zoneinfo import ZoneInfo

from ovenbird.clock import Clock, Sleep, iso_from_unix
from ovenbird.config import Settings
from ovenbird.config.validation.housecurve import SUN_LOCKED
from ovenbird.configstore import Actor, ConfigManager, ConfigRefusedError
from ovenbird.housecurve.learner import (
    DEFAULT_MAX_DEVIATION_K,
    DEFAULT_Q_FULL_W,
    CurveContext,
    Learned,
    compute,
)
from ovenbird.housecurve.payload import (
    FLOW_FIELD,
    PARAM_FIELDS,
    SETTING_PREFIX,
    candidate_row,
    free_heat,
    params_json,
    params_of,
    settings_values,
)
from ovenbird.housecurve.store import (
    CandidateConflictError,
    CandidateRow,
    CandidateStore,
    new_id,
)
from ovenbird_core.control.housecurve import HouseCurveParams

LOGGER = logging.getLogger("ovenbird.housecurve")
NIGHTLY_HOUR: Final = 3
NIGHTLY_MINUTE: Final = 30
LEARN_TIMEOUT_S: Final = 300.0
REFIT_SPACING_S: Final = 600.0
SLEEP_CHUNK_S: Final = 600.0
START_DELAY_S: Final = 30.0
EDIT_TOLERANCE: Final = 1e-6

type Learn = Callable[..., Learned]


class HouseCurveUnavailableError(Exception):
    """The candidate store cannot be used (``config.db`` locked or broken).

    Parameters
    ----------
    reason
        Why, as a code (``store_<exception name>``).
    """

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class HouseCurveRefusedError(Exception):
    """An approval, rollback or refit that cannot be carried out.

    Parameters
    ----------
    status
        HTTP status (``409``, ``422``, ``429``).
    body
        JSON response body.
    """

    def __init__(self, status: int, body: dict[str, Any]) -> None:
        super().__init__(body.get("detail", status))
        self.status = status
        self.body = body


def setting(settings: Settings, name: str, default: Any) -> Any:
    """Return the house-curve setting ``control_house_curve_<name>``, ``default`` when unknown."""
    value = getattr(settings, SETTING_PREFIX + name, None)
    return default if value is None else value


def sun_on(settings: Settings) -> bool:
    """Whether the controller subtracts the forecast sun (never while the sun is locked)."""
    return bool(setting(settings, "use_sun", False)) and not SUN_LOCKED


def context_of(settings: Settings) -> CurveContext:
    """Return the curve context of the settings: configured curve, clamps, sun switch."""
    config = settings.controller_config()
    limits = settings.safety_limits()

    def bounds(outside_c: float) -> tuple[float, float]:
        """Return the safety bounds at ``outside_c``."""
        found = limits.bounds(outside_c)
        return found.low, found.high

    return CurveContext(
        config.base_water,
        bounds,
        float(setting(settings, "max_deviation_k", DEFAULT_MAX_DEVIATION_K)),
        sun_on(settings),
    )


def edited(values: dict[str, Any], stored: dict[str, Any], use_sun: bool) -> bool:
    """Whether the settings' parameters differ from what the approved candidate stored.

    Parameters
    ----------
    values
        The parameters from the settings (:func:`~ovenbird.housecurve.payload.settings_values`).
    stored
        The candidate's stored parameters.
    use_sun
        The sun switch in effect (it chooses the candidate's ``g_w``).
    """
    expected = {**stored, "g_w": free_heat(stored, use_sun)}
    for name, digits in (*PARAM_FIELDS, (FLOW_FIELD, 1)):
        have, want = values.get(name), expected.get(name)
        if not isinstance(have, int | float) or not isinstance(want, int | float):
            if have != want:
                return True
            continue
        if abs(round(float(have), digits) - round(float(want), digits)) > EDIT_TOLERANCE:
            return True
    return False


def last_slot(now: datetime, timezone: str) -> datetime:
    """Return the latest nightly slot at or before ``now``."""
    local = now.astimezone(ZoneInfo(timezone))
    slot = local.replace(hour=NIGHTLY_HOUR, minute=NIGHTLY_MINUTE, second=0, microsecond=0)
    if slot > local:
        slot -= timedelta(days=1)
    return slot


def next_slot(now: datetime, timezone: str) -> datetime:
    """Return the first nightly slot after ``now`` (a DST night keeps the wall time)."""
    slot = last_slot(now, timezone)
    following = (slot.date() + timedelta(days=1)).isoformat()
    day = datetime.fromisoformat(following)
    return day.replace(hour=NIGHTLY_HOUR, minute=NIGHTLY_MINUTE, tzinfo=ZoneInfo(timezone))


@dataclass
class HouseCurve:
    """The learner, the candidates and their approval (see the module docstring).

    Parameters
    ----------
    config
        The configuration manager (settings, the apply path, the store).
    clock
        Service clock.
    learn
        The learner (tests pass a fake).
    sleep
        Sleeps on the service clock (the nightly job).
    """

    config: ConfigManager
    clock: Clock
    learn: Learn = compute
    sleep: Sleep | None = None
    latest: Learned | None = field(default=None, init=False)
    last_error: str | None = field(default=None, init=False)
    last_attempt_at: float | None = field(default=None, init=False)
    unavailable: str | None = field(default=None, init=False)
    proposal_listeners: list[Callable[[CandidateRow], None]] = field(
        default_factory=list, init=False
    )
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)
    _busy: asyncio.Lock | None = field(default=None, init=False, repr=False)
    _worker: asyncio.Future[Learned | None] | None = field(default=None, init=False, repr=False)
    _last_refit: float | None = field(default=None, init=False, repr=False)
    _tasks: set[asyncio.Task[Learned | None]] = field(default_factory=set, init=False, repr=False)
    _store: CandidateStore | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        """Open the candidate table (a failure marks the house curve unavailable)."""
        self.open_store()

    def open_store(self) -> bool:
        """Open the candidate table when it is not open; return whether it is.

        A locked or broken ``config.db`` is logged and kept in :attr:`unavailable`.
        """
        if self._store is not None:
            return True
        try:
            self._store = CandidateStore(self.config.store)
        except (sqlite3.Error, OSError) as exc:
            LOGGER.exception("the house-curve candidate table cannot be opened")
            self.unavailable = f"store_{type(exc).__name__}"
            return False
        self.unavailable = None
        return True

    @property
    def store(self) -> CandidateStore:
        """The candidate store.

        Raises
        ------
        HouseCurveUnavailableError
            While the candidate table cannot be opened.
        """
        if self._store is None:
            raise HouseCurveUnavailableError(self.unavailable or "store_unavailable")
        return self._store

    @property
    def settings(self) -> Settings:
        """The effective settings."""
        return self.config.settings

    def context(self) -> CurveContext:
        """Return the curve context of the effective settings."""
        return context_of(self.settings)

    def run_once(self, *, propose: bool) -> Learned | None:
        """Run the learner now (blocking); with ``propose`` store its candidate.

        Never raises: a failure is logged, kept in ``last_error`` and returns ``None``.

        Parameters
        ----------
        propose
            Store the run's candidate.
        """
        settings = self.settings
        self.last_attempt_at = self.clock().wall.timestamp()
        try:
            learned = self.learn(
                settings.history_path,
                now=self.clock().wall,
                timezone=settings.control_timezone,
                room_signal=settings.control_room_signal,
                comfort_c=settings.control_comfort_c,
                context=context_of(settings),
                q_full_w=float(setting(settings, "q_full_w", DEFAULT_Q_FULL_W)),
            )
        except Exception as exc:
            LOGGER.exception("the house-curve learner failed")
            self.last_error = type(exc).__name__
            return None
        self.latest = learned
        self.last_error = None
        if propose:
            try:
                self.propose(learned)
            except Exception as exc:
                LOGGER.exception("storing the house-curve candidate failed")
                self.last_error = type(exc).__name__
        return learned

    def propose(self, learned: Learned) -> CandidateRow | None:
        """Store the run's candidate as pending and tell the listeners when it turned credible.

        Parameters
        ----------
        learned
            A learner run.

        Returns
        -------
        CandidateRow or None
            The stored candidate (``None``: the run had no parameters).
        """
        row = candidate_row(learned, new_id(learned.computed_at))
        if row is None:
            return None
        with self._lock:
            before = self.store.pending()
            stored = self.store.insert(row)
            self.store.prune(learned.computed_at)
        self.config.store.snapshot()
        LOGGER.info(
            "house curve candidate %s stored (%s)",
            stored.id,
            "credible" if stored.credible else ", ".join(stored.summary.get("reasons", [])),
        )
        if stored.credible and (before is None or not before.credible):
            for listener in self.proposal_listeners:
                try:
                    listener(stored)
                except Exception:
                    LOGGER.exception("house-curve proposal listener failed")
        return stored

    @property
    def running(self) -> bool:
        """Whether a learner worker thread is still running (also one past its timeout)."""
        return self._worker is not None and not self._worker.done()

    async def refresh(self, *, propose: bool) -> Learned | None:
        """Run the learner in a worker thread, one run at a time, waiting at most the timeout.

        A run is skipped (``None``) while the worker of an earlier run is still alive,
        because a timed-out thread cannot be stopped.

        Parameters
        ----------
        propose
            Store the run's candidate.
        """
        if self._busy is None:
            self._busy = asyncio.Lock()
        async with self._busy:
            if self.running:
                LOGGER.warning("the house-curve learner is still running; this run is skipped")
                return None
            worker = asyncio.get_running_loop().run_in_executor(
                None, functools.partial(self.run_once, propose=propose)
            )
            self._worker = worker
            try:
                return await asyncio.wait_for(asyncio.shield(worker), LEARN_TIMEOUT_S)
            except TimeoutError:
                LOGGER.error("the house-curve learner took over %.0f s", LEARN_TIMEOUT_S)
                self.last_error = "timeout"
                return None

    def missed_run(self) -> bool:
        """Whether a nightly run was missed; ``False`` (logged) when the store cannot tell."""
        try:
            return self.missed_nightly()
        except Exception:
            LOGGER.exception("the house curve cannot tell whether a nightly run was missed")
            return False

    def missed_nightly(self) -> bool:
        """Whether the newest candidate is older than the last nightly slot (or none exists)."""
        newest = self.store.latest()
        slot = last_slot(self.clock().wall, self.settings.control_timezone)
        return newest is None or newest.created_at < slot.timestamp()

    async def _sleep_until(self, due: datetime) -> None:
        """Sleep on the service clock until ``due``, in chunks (the clock may jump)."""
        sleep = self.sleep or asyncio.sleep
        while True:
            left = due.timestamp() - self.clock().wall.timestamp()
            if left <= 0.0:
                return
            await sleep(min(left, SLEEP_CHUNK_S))

    async def run(self) -> None:
        """Make up a missed nightly run, then run nightly forever (a supervised component).

        While the candidate table cannot be opened it retries every :data:`SLEEP_CHUNK_S`.
        """
        sleep = self.sleep or asyncio.sleep
        await sleep(START_DELAY_S)
        while not self.open_store():
            await sleep(SLEEP_CHUNK_S)
        await self.refresh(propose=self.missed_run())
        while True:
            await self._sleep_until(next_slot(self.clock().wall, self.settings.control_timezone))
            await self.refresh(propose=True)

    def request_refit(self, actor: Actor) -> dict[str, Any]:
        """Start a learner run that stores a candidate, at most once per 10 min.

        Parameters
        ----------
        actor
            Who asked (audited as ``house_curve_refit``).

        Returns
        -------
        dict
            ``{"accepted": True, "next_allowed_at"}``.

        Raises
        ------
        HouseCurveRefusedError
            ``429`` within :data:`REFIT_SPACING_S` of the last refit.
        """
        now = self.clock().wall.timestamp()
        last = self._last_refit
        if last is not None and 0.0 <= now - last < REFIT_SPACING_S:
            wait = math.ceil(REFIT_SPACING_S - (now - last))
            raise HouseCurveRefusedError(
                429,
                {"detail": f"at most one refit per {REFIT_SPACING_S:.0f} s", "retry_after": wait},
            )
        self._last_refit = now
        self.config.audit(actor, "house_curve_refit", {})
        task = asyncio.get_running_loop().create_task(self.refresh(propose=True))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return {"accepted": True, "next_allowed_at": iso_from_unix(now + REFIT_SPACING_S)}

    def active(self) -> tuple[HouseCurveParams | None, dict[str, Any] | None]:
        """Return the approved parameters from the settings and their ``Params`` body.

        Parameters edited by hand under the approved candidate's id (they differ from
        what the candidate stored) are reported ``edited``, without the candidate's
        bands, priors and sources: those describe the candidate, not the edit.
        """
        values = settings_values(self.settings)
        use_sun = sun_on(self.settings)
        params = params_of(values, use_sun=use_sun)
        if params is None:
            return None, None
        candidate_id = values.get("candidate_id")
        row = self.store.approved()
        if row is not None and row.id != candidate_id:
            row = None
        if row is not None and edited(values, row.params, use_sun):
            body = params_json(values, None, candidate_id)
            body["approved_at"] = (
                None if row.approved_at is None else iso_from_unix(row.approved_at)
            )
            body["approved_by"] = row.approved_by
            body["edited"] = True
            return params, body
        return params, params_json(values, row, candidate_id)

    def _write(self, values: dict[str, Any], candidate_id: str, actor: Actor, action: str) -> None:
        """Write the parameters as settings through the configuration apply.

        Parameters
        ----------
        values
            The seven numbers by contract name with the calibration flow (a candidate's
            stored parameters, with ``g0_w`` and ``g_mean_sun_w``).
        candidate_id
            Stored as ``control_house_curve_candidate_id``.
        actor
            Who acts.
        action
            Audit action.

        Raises
        ------
        HouseCurveRefusedError
            With the apply's status and body when it refuses; a ``base_version`` race
            (another change applied meanwhile) is ``409`` with code ``config_changed``.
        """
        flow = values.get(FLOW_FIELD)
        if not isinstance(flow, int | float) or isinstance(flow, bool):
            raise HouseCurveRefusedError(
                409,
                {
                    "detail": "the parameters have no calibration flow",
                    "code": "no_calibration_flow",
                    "candidate_id": None,
                },
            )
        changes: dict[str, Any] = {SETTING_PREFIX + name: values[name] for name, _ in PARAM_FIELDS}
        changes[SETTING_PREFIX + "g_w"] = free_heat(values, sun_on(self.settings))
        changes[SETTING_PREFIX + FLOW_FIELD] = flow
        changes[SETTING_PREFIX + "candidate_id"] = candidate_id
        manager = self.config
        validation = manager.validate(changes)
        acknowledge = [
            warning.code
            for warning in validation.warnings
            if warning.field is not None and warning.field.startswith(SETTING_PREFIX)
        ]
        latest = manager.store.latest()
        try:
            manager.apply(
                0 if latest is None else latest.version,
                changes,
                actor,
                comment=f"house curve {candidate_id}",
                acknowledge=acknowledge,
                action=action,
                detail={"candidate_id": candidate_id},
            )
        except ConfigRefusedError as exc:
            if exc.status == 409 and "version" in exc.body:
                raise HouseCurveRefusedError(
                    409,
                    {
                        "detail": "the configuration changed meanwhile; reload and try again",
                        "code": "config_changed",
                        "version": exc.body["version"],
                    },
                ) from None
            raise HouseCurveRefusedError(exc.status, exc.body) from None

    def approve(self, candidate_id: str, actor: Actor) -> dict[str, Any]:
        """Approve the pending candidate ``candidate_id`` (compare-and-set).

        Parameters
        ----------
        candidate_id
            Must be the pending candidate and credible.
        actor
            Who approves.

        Returns
        -------
        dict
            ``{"active": Params}``.

        Raises
        ------
        HouseCurveRefusedError
            ``409`` when the candidate is not the pending one or not credible; the
            apply's status (``422``, ``429``) when it refuses the settings.
        """
        with self._lock:
            row = self.store.get(candidate_id)
            pending = self.store.pending()
            if row is None or pending is None or pending.id != candidate_id:
                raise HouseCurveRefusedError(
                    409,
                    {
                        "detail": "the candidate is not the pending one",
                        "code": "candidate_not_pending",
                        "candidate_id": None if pending is None else pending.id,
                    },
                )
            if not row.credible:
                raise HouseCurveRefusedError(
                    409,
                    {
                        "detail": "the candidate is not credible",
                        "code": "candidate_not_credible",
                        "reasons": row.summary.get("reasons", []),
                    },
                )
            self._write(row.params, candidate_id, actor, "house_curve_approve")
            try:
                self.store.approve(candidate_id, self.clock().wall.timestamp(), actor.name)
            except CandidateConflictError:
                LOGGER.exception("house curve candidate %s changed during approval", candidate_id)
        self.config.store.snapshot()
        return {"active": self.active()[1]}

    def previous(self) -> CandidateRow | None:
        """Return the candidate a rollback returns to."""
        return self.store.previous()

    def roll_back(self, actor: Actor) -> dict[str, Any]:
        """Write the previously approved parameters back.

        Parameters
        ----------
        actor
            Who rolls back.

        Returns
        -------
        dict
            ``{"active": Params}``.

        Raises
        ------
        HouseCurveRefusedError
            ``409`` when nothing was approved before; the apply's status when it refuses.
        """
        with self._lock:
            current = self.store.approved()
            previous = self.store.previous()
            if current is None or previous is None:
                raise HouseCurveRefusedError(
                    409,
                    {
                        "detail": "there is no earlier approved house curve to go back to",
                        "code": "nothing_to_roll_back",
                    },
                )
            self._write(previous.params, previous.id, actor, "house_curve_rollback")
            try:
                self.store.roll_back(
                    current.id, previous.id, self.clock().wall.timestamp(), actor.name
                )
            except CandidateConflictError:
                LOGGER.exception("house curve candidates changed during the rollback")
        self.config.store.snapshot()
        return {"active": self.active()[1]}
