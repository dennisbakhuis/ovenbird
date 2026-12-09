"""The HeishaMon envelope rule as text, rendered from the safety limits.

The rule is the safety net of design principle 2: it runs on the HeishaMon board and
keeps the water setpoint inside the envelope band when ovenbird, the broker or the
network is down. :func:`rule_text` writes it in HeishaMon's rules language from the same
:class:`~ovenbird_core.control.SafetyLimits` the controller clamps with, so the text
never drifts from the envelope: the band is :meth:`SafetyLimits.bounds`, the value it
writes :meth:`SafetyLimits.fallback_setpoint` rounded to an integer (one of
:meth:`SafetyLimits.fallback_values`).

The rule acts only when the setpoint lies outside the band on :data:`RULE_STRIKES` checks
in a row. Ovenbird clamps to the same band on every tick, but the band moves with the raw
``Outside_Temp``: a value at the edge of the band lies outside it for up to a minute
after the outside temperature moved. Without the wait the rule would race that correction
and replace a deliberate value near the edge (a slow start, a wood-stove back-off) with
the curve value.

The rule acts only in direct mode (``Heating_Mode`` 1), the mode ovenbird controls in,
reads the register ovenbird writes and writes the same one (the command name comes
from the publishing module, the only place that names commands). The owner pastes the text on
the board's Rules page; ovenbird cannot install it (rules are not reachable over MQTT).
A change of the envelope curve, the band, the minimum setpoint or the maximum supply
changes the text, so the rule on the board must be replaced then.

The rules language reads a minus directly before a digit as a negative number, so every
operator is written with a space on both sides.
"""

from __future__ import annotations

from itertools import pairwise
from typing import TYPE_CHECKING, Final

from ovenbird.control.adapter.publish import SETPOINT_COMMANDS

if TYPE_CHECKING:
    from ovenbird_core.control import SafetyLimits

DIRECT_MODE: Final = 1
RULE_TIMER: Final = 3
RULE_INTERVAL_S: Final = 60
RULE_STRIKES: Final = 3
STRIKES: Final = "#envelopeStrikes"
READ_TOPICS: Final = {
    "setcurves_target_high": "@Z1_Heat_Curve_Target_High_Temp",
    "z1_heat_request_temperature": "@Z1_Heat_Request_Temp",
}
WRITE_VALUES: Final = {
    "setcurves_target_high": "concat('{zone1:{heat:{target:{high:', round($set), '}}}}')",
    "z1_heat_request_temperature": "round($set)",
}


def number(value: float) -> str:
    """Return ``value`` as a rules-language number without a needless fraction."""
    return f"{round(value, 3):g}"


def shifted(name: str, offset: float) -> str:
    """Return ``name - offset`` as a rules expression that never needs a negative number.

    Parameters
    ----------
    name
        Variable or heat pump parameter.
    offset
        Value to subtract.
    """
    if offset == 0:
        return name
    if offset < 0:
        return f"({name} + {number(-offset)})"
    return f"({name} - {number(offset)})"


def curve_lines(limits: SafetyLimits) -> list[str]:
    """Return the lines that set ``$curve`` to the envelope curve at ``@Outside_Temp``."""
    points = limits.envelope.points
    first, last = points[0], points[-1]
    lines = [
        f"if @Outside_Temp <= {number(first.outside_c)} then",
        f"  $curve = {number(first.water_c)};",
    ]
    for left, right in pairwise(points):
        drop = number(left.water_c - right.water_c)
        span = number(right.outside_c - left.outside_c)
        distance = shifted("@Outside_Temp", left.outside_c)
        lines += [
            f"elseif @Outside_Temp < {number(right.outside_c)} then",
            f"  $curve = {number(left.water_c)} - ({distance} * {drop} / {span});",
        ]
    lines += ["else", f"  $curve = {number(last.water_c)};", "end"]
    return lines


def rule_text(limits: SafetyLimits, register: str) -> str:
    """Return the envelope rule for the HeishaMon Rules page.

    Parameters
    ----------
    limits
        Safety limits the controller clamps with.
    register
        Setpoint register ovenbird writes (``OVENBIRD_COMMAND_SETPOINT_REGISTER``).

    Raises
    ------
    ValueError
        When the register is unknown.
    """
    if register not in READ_TOPICS:
        raise ValueError(f"unknown setpoint register {register!r}")
    target = READ_TOPICS[register]
    low = number(limits.min_setpoint_c)
    high = number(limits.max_supply_c)
    body = [
        *curve_lines(limits),
        f"$high = max({low}, min({high}, $curve + {number(limits.envelope_above_k)}));",
        f"$low = min($high, max({low}, $curve - {number(limits.envelope_below_k)}));",
        f"if {target} < $low || {target} > $high then",
        f"  {STRIKES} = {STRIKES} + 1;",
        "else",
        f"  {STRIKES} = 0;",
        "end",
        f"if {STRIKES} >= {RULE_STRIKES} then",
        f"  {STRIKES} = 0;",
        "  $set = min($high, max($low, $curve));",
        f"  @{SETPOINT_COMMANDS[register]} = {WRITE_VALUES[register]};",
        "end",
    ]
    lines = [
        "on System#Boot then",
        f"  {STRIKES} = 0;",
        f"  setTimer({RULE_TIMER}, {RULE_INTERVAL_S});",
        "end",
        "",
        f"on timer={RULE_TIMER} then",
        f"  setTimer({RULE_TIMER}, {RULE_INTERVAL_S});",
        f"  if @Heating_Mode == {DIRECT_MODE} then",
        *(f"    {line}" for line in body),
        "  else",
        f"    {STRIKES} = 0;",
        "  end",
        "end",
    ]
    return "\n".join(lines) + "\n"
