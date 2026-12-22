"""The HeishaMon board alarms: read errors, reconnect bursts, low heap and weak Wi-Fi.

:func:`board_findings` turns the numbers of a :class:`~ovenbird.system.board.BoardWatch`
and the limits into alarm messages, :func:`apply_findings` raises and clears the alarms
on the board, and :func:`board_alarm_hook` runs both after each counter sample, when the
limits change and every :data:`CHECK_INTERVAL_S`, so a silent board or switched-off alarms
do not leave an alarm raised. Low free heap raises only after :data:`HEAP_SAMPLES` low counter
samples in a row.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any, Final

from ovenbird.control.alarms import AlarmBoard, AlarmCode
from ovenbird.system.board import HEAP_SAMPLES, BoardLimits, BoardWatch
from ovenbird_core import Instant

LOGGER = logging.getLogger("ovenbird.board")
READ_CLEAR_FACTOR: Final = 0.5
WIFI_CLEAR_MARGIN: Final = 5
HEAP_CLEAR_FACTOR: Final = 1.25
SILENT_S: Final = 180.0
CHECK_INTERVAL_S: Final = 30.0
BOARD_CODES: Final = (
    AlarmCode.HEISHAMON_READ_ERRORS,
    AlarmCode.HEISHAMON_RECONNECTS,
    AlarmCode.HEISHAMON_LOW_HEAP,
    AlarmCode.HEISHAMON_WEAK_WIFI,
)


def board_findings(
    watch: BoardWatch,
    limits: BoardLimits,
    active: Callable[[AlarmCode], bool],
    now: Instant | None = None,
) -> dict[AlarmCode, tuple[str, dict[str, Any]] | None]:
    """Return per board alarm its message and detail while it applies, ``None`` when not.

    A raised alarm clears only when the number is well inside its limit again (read errors
    below half of it, heap 25 % above, Wi-Fi 5 points above); the reconnect burst clears
    when the last hour holds fewer reconnects than the limit. Low heap is raised only when
    the last three samples are all below the limit. A board silent for more than
    :data:`SILENT_S` has no finding: its last numbers are no longer true.

    Parameters
    ----------
    watch
        The board's recent numbers.
    limits
        The alarm thresholds.
    active
        Whether an alarm is raised now.
    now
        Current instant; without it the silence of the board is not checked.
    """
    if not limits.enabled or watch.latest is None:
        return dict.fromkeys(BOARD_CODES)
    if now is not None and now.since(watch.latest.observed) > SILENT_S:
        return dict.fromkeys(BOARD_CODES)
    found: dict[AlarmCode, tuple[str, dict[str, Any]] | None] = dict.fromkeys(BOARD_CODES)
    rates = watch.read_rates()
    if rates is not None:
        factor = READ_CLEAR_FACTOR if active(AlarmCode.HEISHAMON_READ_ERRORS) else 1.0
        if rates.error_pct > limits.read_error_pct_max * factor:
            found[AlarmCode.HEISHAMON_READ_ERRORS] = (
                f"{rates.error_pct:.1f} % of the pump reads failed in the last hour "
                f"(limit {limits.read_error_pct_max:g} %)",
                rates.to_json() | {"limit_pct": limits.read_error_pct_max},
            )
    burst = watch.reconnects()
    if burst is not None and burst >= limits.reconnects_per_hour_max:
        found[AlarmCode.HEISHAMON_RECONNECTS] = (
            f"HeishaMon reconnected to MQTT {burst} times in the last hour "
            f"(limit {limits.reconnects_per_hour_max})",
            {"reconnects": burst, "limit": limits.reconnects_per_hour_max},
        )
    heap = watch.latest.free_heap_bytes
    if heap is not None:
        floor = limits.free_heap_min_bytes
        if active(AlarmCode.HEISHAMON_LOW_HEAP):
            floor = int(floor * HEAP_CLEAR_FACTOR)
        recent = watch.recent_heaps()
        sustained = len(recent) >= HEAP_SAMPLES and all(
            value is not None and value < limits.free_heap_min_bytes for value in recent
        )
        if heap < floor and (active(AlarmCode.HEISHAMON_LOW_HEAP) or sustained):
            found[AlarmCode.HEISHAMON_LOW_HEAP] = (
                f"HeishaMon has {heap} bytes of heap left (limit {limits.free_heap_min_bytes})",
                {"free_heap_bytes": heap, "limit": limits.free_heap_min_bytes},
            )
    wifi = watch.latest.wifi_pct
    if wifi is not None and wifi >= 0:
        floor = limits.wifi_min_pct
        if active(AlarmCode.HEISHAMON_WEAK_WIFI):
            floor += WIFI_CLEAR_MARGIN
        if wifi < floor:
            found[AlarmCode.HEISHAMON_WEAK_WIFI] = (
                f"HeishaMon's Wi-Fi signal is {wifi} % (limit {limits.wifi_min_pct} %)",
                {"wifi_pct": wifi, "limit": limits.wifi_min_pct},
            )
    return found


def apply_findings(
    alarms: AlarmBoard,
    findings: dict[AlarmCode, tuple[str, dict[str, Any]] | None],
    now: Instant,
) -> None:
    """Raise the alarms with a finding and clear the others."""
    for code, finding in findings.items():
        if finding is None:
            alarms.clear(code, now, "back within its limit")
        else:
            alarms.raise_alarm(code, finding[0], now, finding[1])


def board_alarm_hook(
    watch: BoardWatch,
    alarms: AlarmBoard,
    clock: Callable[[], Instant],
    limits: Callable[[], BoardLimits],
) -> Callable[[BoardLimits | None], None]:
    """Return the hook that evaluates the board alarms.

    It runs after each counter sample, when the limits change and periodically (see
    :func:`watch_board_alarms`).

    Parameters
    ----------
    watch
        The board's recent numbers.
    alarms
        The alarm board to raise and clear on.
    clock
        Source of the current instant.
    limits
        Returns the alarm limits in effect.
    """

    def hook(override: BoardLimits | None = None) -> None:
        """Raise and clear the board alarms from the latest numbers.

        Parameters
        ----------
        override
            Limits to use instead of the ones in effect, for a change being applied.
        """
        now = clock()
        findings = board_findings(watch, override or limits(), alarms.is_active, now)
        apply_findings(alarms, findings, now)

    return hook


async def watch_board_alarms(
    hook: Callable[[BoardLimits | None], None],
    sleep: Callable[[float], Awaitable[None]],
    interval_s: float = CHECK_INTERVAL_S,
) -> None:
    """Run ``hook`` every ``interval_s`` so a silent board clears its alarms.

    Parameters
    ----------
    hook
        The hook of :func:`board_alarm_hook`.
    sleep
        Sleep function on the service clock.
    interval_s
        Seconds between runs.
    """
    while True:
        await sleep(interval_s)
        try:
            hook(None)
        except Exception:
            LOGGER.exception("board alarm check failed")
