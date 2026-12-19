"""The pump settings page: what HeishaMon reports, the operator's writable settings and actions.

:class:`PumpSettings` answers ``GET api/v1/pump/settings`` from the state store (value,
label, unit, age, freshness, whether this model reports the topic at all; the model
bytes and their profile, :mod:`ovenbird_core.pumpmodel`) and hands an
admin's ``POST api/v1/pump/settings/{id}`` to the command adapter
(:meth:`~ovenbird.control.adapter.CommandAdapter.request_setting`), which owns every
safety rule: the second closed allowlist, refusal instead of clamping, compare-and-set,
no write during a defrost, a DHW run, a hold or shadow, one write at a time, the
rate limits, the daily budget, verification and the journal. Each accepted request
is audited as ``pump_setting``.

In **pro mode** (``pump_pro_enabled``) the seven pro settings are writable rows too,
and ``POST api/v1/pump/actions/{id}`` triggers a one-shot action (force defrost, error
reset; :meth:`~ovenbird.control.adapter.CommandAdapter.request_action`) after an
explicit ``"confirm": true``; each is audited as ``pump_action``. Without pro mode the
pro rows stay read-only (``"pro": true``) and both are refused with ``pro_disabled``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from ovenbird.clock import iso_from_unix
from ovenbird.control.adapter import OPERATOR_PREFIX, CommandAdapter, Reader, SettingRefusedError
from ovenbird.control.guard import PublishGuard
from ovenbird.history.journal import command_events_of
from ovenbird.runtime import Runtime
from ovenbird_core import (
    CATALOGUE,
    PRO_SETTINGS,
    PUMP_ACTIONS,
    PUMP_SETTINGS,
    HeishaSignal,
    Instant,
    PumpAction,
    PumpSetting,
    SignalId,
    SignalView,
    ValueKind,
)
from ovenbird_core.pumpmodel import profile_for

if TYPE_CHECKING:
    from pathlib import Path

    from ovenbird.configstore import Actor, ConfigManager

AUDIT_ACTION: Final = "pump_setting"
AUDIT_PUMP_ACTION: Final = "pump_action"
MAX_COMMENT: Final = 200
LAST_WRITE_LOOKBACK_S: Final = 90 * 86_400.0
OPERATOR: Final = "operator"
CONTROLLER: Final = "controller"
PUMP: Final = "pump"
OWNERS: Final = (OPERATOR, CONTROLLER, PUMP)
REFUSAL_CODES: Final = (
    "unknown_setting",
    "unknown_action",
    "confirm_required",
    "pro_disabled",
    "compressor_off",
    "no_error",
    "bad_comment",
    "not_an_integer",
    "out_of_range",
    "expect_required",
    "not_publishing",
    "hold",
    "state_unknown",
    "defrost",
    "dhw",
    "not_fresh",
    "value_changed",
    "unchanged",
    "in_flight",
    "rate_limited",
    "day_limit",
    "write_budget",
)


@dataclass(frozen=True, slots=True)
class ReadSetting:
    """A read-only row of the pump settings page.

    Parameters
    ----------
    id
        Row id.
    signal
        ``main/*`` signal it shows.
    owner
        Who sets it: ``controller`` (ovenbird's own intents), ``operator`` (the
        Panasonic remote or the installer) or ``pump`` (a state the pump reports).
    """

    id: str
    signal: SignalId
    owner: str


READ_SETTINGS: Final = (
    ReadSetting("max_pump_duty", HeishaSignal.MAX_PUMP_DUTY, CONTROLLER),
    ReadSetting("quiet_mode_level", HeishaSignal.QUIET_MODE_LEVEL, CONTROLLER),
    ReadSetting("quiet_mode_priority", HeishaSignal.QUIET_MODE_PRIORITY, OPERATOR),
    ReadSetting("powerful_mode_time", HeishaSignal.POWERFUL_MODE_TIME, OPERATOR),
    ReadSetting("holiday_mode", HeishaSignal.HOLIDAY_MODE_STATE, OPERATOR),
    ReadSetting("heating_control", HeishaSignal.HEATING_CONTROL, OPERATOR),
    ReadSetting("heater_on_outdoor", HeishaSignal.HEATER_ON_OUTDOOR_TEMP, OPERATOR),
    ReadSetting("heater_delay_time", HeishaSignal.HEATER_DELAY_TIME, OPERATOR),
    ReadSetting("heater_start_delta", HeishaSignal.HEATER_START_DELTA, OPERATOR),
    ReadSetting("heater_stop_delta", HeishaSignal.HEATER_STOP_DELTA, OPERATOR),
    ReadSetting("room_heater_state", HeishaSignal.ROOM_HEATER_STATE, OPERATOR),
    ReadSetting("heating_mode", HeishaSignal.HEATING_MODE, OPERATOR),
    ReadSetting("z1_curve_target_high", HeishaSignal.Z1_CURVE_TARGET_HIGH_TEMP, OPERATOR),
    ReadSetting("z1_curve_target_low", HeishaSignal.Z1_CURVE_TARGET_LOW_TEMP, OPERATOR),
    ReadSetting("z1_curve_outside_high", HeishaSignal.Z1_CURVE_OUTSIDE_HIGH_TEMP, OPERATOR),
    ReadSetting("z1_curve_outside_low", HeishaSignal.Z1_CURVE_OUTSIDE_LOW_TEMP, OPERATOR),
    ReadSetting("operating_mode_state", HeishaSignal.OPERATING_MODE_STATE, PUMP),
    ReadSetting("zones_state", HeishaSignal.ZONES_STATE, PUMP),
    ReadSetting("pump_duty", HeishaSignal.PUMP_DUTY, PUMP),
    ReadSetting("pump_flow", HeishaSignal.PUMP_FLOW, PUMP),
    ReadSetting("internal_heater_state", HeishaSignal.INTERNAL_HEATER_STATE, PUMP),
    ReadSetting("error", HeishaSignal.ERROR, PUMP),
)
SETTING_IDS: Final = tuple(
    dict.fromkeys((*(setting.value for setting in PumpSetting), *(r.id for r in READ_SETTINGS)))
)
ACTION_IDS: Final = tuple(action.value for action in PumpAction)


def _row(row_id: str, signal: SignalId, view: SignalView | None, owner: str) -> dict[str, Any]:
    """Return the API row of one read-only pump setting.

    Parameters
    ----------
    row_id
        Identifier of the row.
    signal
        Signal the value comes from.
    view
        Current reading, ``None`` when never seen.
    owner
        Who reports the value.
    """
    spec = CATALOGUE.get(signal)
    supported = view is not None and view.reason is None
    value = view.value if view is not None and supported else None
    label = None
    if spec is not None and spec.kind is ValueKind.ENUM and type(value) is int:
        label = spec.meaning(value)
    return {
        "id": row_id,
        "signal": signal,
        "value": value,
        "unit": spec.unit if spec is not None else None,
        "label": label,
        "fresh": view is not None and view.fresh,
        "age": None if view is None or view.age is None else round(view.age, 1),
        "supported": supported,
        "access": "read",
        "owner": owner,
    }


class PumpSettings:
    """Read the pump settings and pass an admin's writes to the command adapter.

    Parameters
    ----------
    runtime
        State store and clock.
    guard
        Publish guard (why nothing can be written without an adapter).
    adapter
        Command adapter; ``None`` unless the installation permits publishing.
    config
        Configuration manager (audit trail); ``None`` without a store.
    history_path
        ``history.db`` (the last write's status after a restart).
    """

    def __init__(
        self,
        runtime: Runtime,
        guard: PublishGuard,
        adapter: CommandAdapter | None,
        config: ConfigManager | None = None,
        history_path: Path | None = None,
    ) -> None:
        self.runtime = runtime
        self.guard = guard
        self.adapter = adapter
        self.config = config
        self.history_path = history_path
        self.audit_sink: Callable[[Actor, str, dict[str, Any]], None] | None = (
            config.audit if config is not None else None
        )

    def _reader(self, now: Instant) -> Reader:
        """Return a signal reader over the store as of ``now``."""
        store = self.runtime.store
        return lambda signal: store.view(signal, now)

    def refusals(self, now: Instant | None = None) -> list[str]:
        """Return why no pump setting can be written now (empty when writes are possible)."""
        moment = now or self.runtime.clock()
        adapter = self.adapter
        if adapter is None:
            return list(self.guard.refusals()) or ["publishing is not enabled"]
        blocked = adapter.operator_block(self._reader(moment))
        reasons = [] if blocked is None else [blocked[1]]
        busy = adapter.operator_busy()
        if busy is not None:
            reasons.append(f"a write of {busy.value} is in progress")
        return reasons

    @property
    def pro(self) -> bool:
        """Whether pro mode is on (as the command adapter follows it, else as configured)."""
        if self.adapter is not None:
            return self.adapter.config.pro
        return self.config is not None and self.config.settings.pump_pro_enabled

    def _last_write(self, kind: PumpSetting | PumpAction) -> dict[str, Any] | None:
        """Return the last operator request of ``kind``, from the adapter or the audit trail.

        The command journal supplies the outcome for a request found in the audit trail.

        Parameters
        ----------
        kind
            A pump setting or a one-shot action.

        Returns
        -------
        dict or None
            ``at``, ``by``, ``from``, ``to`` and ``status``; ``None`` without a request.
        """
        if self.adapter is not None:
            write = self.adapter.operator_writes.get(kind)
            if write is not None:
                return write.to_json()
        if self.config is None:
            return None
        action, key = (
            (AUDIT_ACTION, "setting")
            if isinstance(kind, PumpSetting)
            else (AUDIT_PUMP_ACTION, "action")
        )
        found = next(
            (
                event
                for event in self.config.store.latest_audit(action)
                if event.detail.get(key) == kind.value
            ),
            None,
        )
        if found is None:
            return None
        status = None
        if self.history_path is not None:
            rows = command_events_of(
                self.history_path, [kind.value], found.ts - 1.0, found.ts + LAST_WRITE_LOOKBACK_S
            )
            operator = [row for row in rows if row.detail.startswith(OPERATOR_PREFIX)]
            status = operator[-1].status if operator else None
        return {
            "at": iso_from_unix(found.ts),
            "by": found.actor,
            "from": found.detail.get("from"),
            "to": found.detail.get("to", 1),
            "status": status,
        }

    def _write_row(self, setting: PumpSetting, view: SignalView | None) -> dict[str, Any]:
        """Return the writable row of ``setting``."""
        spec = PUMP_SETTINGS[setting]
        row = _row(setting.value, spec.signal, view, OPERATOR)
        row["unit"] = spec.unit
        row.update(
            access="write",
            command=spec.command,
            min=spec.low,
            max=spec.high,
            last_write=self._last_write(setting),
        )
        return row

    def _action_refusal(self, action: PumpAction, now: Instant) -> tuple[str, str] | None:
        """Return why ``action`` cannot be requested now, if it cannot."""
        adapter = self.adapter
        if adapter is None:
            reasons = list(self.guard.refusals()) or ["publishing is not enabled"]
            return "not_publishing", "; ".join(reasons)
        read = self._reader(now)
        blocked = (
            adapter.pro_block(action)
            or adapter.operator_block(read)
            or adapter.action_block(action, read)
        )
        if blocked is not None:
            return blocked
        busy = adapter.operator_busy()
        if busy is not None:
            return "in_flight", f"a request of {busy.value} is in progress"
        return None

    def _action_row(self, action: PumpAction, now: Instant) -> dict[str, Any]:
        """Return one one-shot action as listed in ``GET api/v1/pump/settings``."""
        spec = PUMP_ACTIONS[action]
        refusal = self._action_refusal(action, now)
        return {
            "id": action.value,
            "command": spec.command,
            "signal": spec.signal,
            "done": spec.done,
            "timeout_s": spec.timeout_s,
            "available": refusal is None,
            "refusal": None if refusal is None else {"code": refusal[0], "message": refusal[1]},
            "last": self._last_write(action),
        }

    def payload(self, now: Instant | None = None) -> dict[str, Any]:
        """Return the body of ``GET api/v1/pump/settings``.

        Parameters
        ----------
        now
            Time of the reading; the runtime clock when omitted.

        Returns
        -------
        dict
            Writability, the model and its profile, pro mode, every row and the actions.
        """
        moment = now or self.runtime.clock()
        store = self.runtime.store
        refusals = self.refusals(moment)
        pro = self.pro
        settings: list[dict[str, Any]] = []
        for setting, spec in PUMP_SETTINGS.items():
            if not spec.pro:
                settings.append(self._write_row(setting, store.view(spec.signal, moment)))
        for item in READ_SETTINGS:
            view = store.view(item.signal, moment)
            if item.id in PRO_SETTINGS:
                setting = PumpSetting(item.id)
                row = (
                    self._write_row(setting, view)
                    if pro
                    else _row(item.id, item.signal, view, item.owner)
                )
                row["pro"] = True
                settings.append(row)
                continue
            settings.append(_row(item.id, item.signal, view, item.owner))
        view = store.view(HeishaSignal.HEAT_PUMP_MODEL, moment)
        model = view.value if view is not None and view.reason is None else None
        profile = profile_for(model)
        return {
            "writable": not refusals,
            "refusals": refusals,
            "model": model,
            "profile": None if profile is None else profile.to_json(),
            "pro": pro,
            "settings": settings,
            "actions": [self._action_row(action, moment) for action in PumpAction],
        }

    def write(self, setting_id: str, body: dict[str, Any], actor: Actor) -> dict[str, Any]:
        """Queue an admin's write (``POST api/v1/pump/settings/{id}``).

        Parameters
        ----------
        setting_id
            One of the writable settings (a pro setting needs pro mode).
        body
            ``{"value": int, "expect": int, "comment"?: str}``.
        actor
            Who writes (audited and journalled).

        Returns
        -------
        dict
            ``{"command": <the queued command event>}``.

        Raises
        ------
        SettingRefusedError
            ``404`` for another id, ``400`` for a bad comment, otherwise as
            :meth:`~ovenbird.control.adapter.CommandAdapter.request_setting`.
        """
        try:
            setting = PumpSetting(setting_id)
        except ValueError:
            raise SettingRefusedError(
                404, "unknown_setting", f"{setting_id!r} is not a writable pump setting"
            ) from None
        comment = _comment(body)
        now = self.runtime.clock()
        adapter = self.adapter
        if adapter is None:
            reasons = list(self.guard.refusals()) or ["publishing is not enabled"]
            raise SettingRefusedError(409, "not_publishing", "; ".join(reasons))
        event = adapter.request_setting(
            setting,
            body.get("value"),
            body.get("expect"),
            actor.name,
            now,
            self._reader(now),
            comment=comment,
        )
        write = adapter.operator_writes[setting]
        if self.audit_sink is not None:
            detail: dict[str, Any] = {
                "setting": setting.value,
                "from": write.from_value,
                "to": write.to,
            }
            if comment is not None:
                detail["comment"] = comment
            self.audit_sink(actor, AUDIT_ACTION, detail)
        return {"command": event.to_json()}

    def act(self, action_id: str, body: dict[str, Any], actor: Actor) -> dict[str, Any]:
        """Queue an admin's one-shot action (``POST api/v1/pump/actions/{id}``).

        Parameters
        ----------
        action_id
            ``force_defrost`` or ``error_reset``.
        body
            ``{"confirm": true, "comment"?: str}``.
        actor
            Who asks (audited and journalled).

        Returns
        -------
        dict
            ``{"command": <the queued command event>}``.

        Raises
        ------
        SettingRefusedError
            ``404`` for another id, ``400`` for a bad comment, ``422``
            ``confirm_required`` without ``"confirm": true``, otherwise as
            :meth:`~ovenbird.control.adapter.CommandAdapter.request_action`.
        """
        try:
            action = PumpAction(action_id)
        except ValueError:
            raise SettingRefusedError(
                404, "unknown_action", f"{action_id!r} is not a pump action"
            ) from None
        comment = _comment(body)
        if body.get("confirm") is not True:
            raise SettingRefusedError(
                422, "confirm_required", 'a pump action needs "confirm": true'
            )
        now = self.runtime.clock()
        adapter = self.adapter
        if adapter is None:
            reasons = list(self.guard.refusals()) or ["publishing is not enabled"]
            raise SettingRefusedError(409, "not_publishing", "; ".join(reasons))
        event = adapter.request_action(action, actor.name, now, self._reader(now), comment=comment)
        if self.audit_sink is not None:
            detail: dict[str, Any] = {"action": action.value}
            if comment is not None:
                detail["comment"] = comment
            self.audit_sink(actor, AUDIT_PUMP_ACTION, detail)
        return {"command": event.to_json()}


def _comment(body: dict[str, Any]) -> str | None:
    """Return the request's stripped comment (``None`` when empty or absent).

    Raises ``SettingRefusedError`` (400 ``bad_comment``) for a non-string or a too long one.
    """
    comment = body.get("comment")
    if comment is not None and (not isinstance(comment, str) or len(comment) > MAX_COMMENT):
        raise SettingRefusedError(
            400, "bad_comment", f"comment must be a string of at most {MAX_COMMENT} characters"
        )
    return (comment.strip() or None) if isinstance(comment, str) else None
