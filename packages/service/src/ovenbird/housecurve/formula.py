"""The one place the service evaluates the house-curve formula.

TEMPORARY until WS4 merges: the core formula ``ovenbird_core.control.housecurve`` is being
written in parallel. This module holds a private copy of the Wave B contract formula so
the learner, the curves of ``GET insight/house-curve`` and the forecast endpoint can be
built and tested now. At the merge every caller keeps importing from here and this body
is replaced by a thin call into the core function (no second formula stays behind)::

    Q     = max(0, H x (target - T_eff) - G - (use_sun ? a x sun : 0))
    K_s   = K / (1 + K / 2W)              (W: the loop's heat per K of spread at the flow)
    water = target + Q / K_s + c_full + c_cycle x max(0, 1 - Q / Q_full)

The result is clamped to the configured curve at ``T_eff`` +- ``max_deviation_k``, then to
the safety bounds.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final, Literal

type Clamp = Literal["deviation_low", "deviation_high", "safety_low", "safety_high"]

DEFAULT_MAX_DEVIATION_K: Final = 3.0
DEFAULT_Q_FULL_W: Final = 4000.0


@dataclass(frozen=True, slots=True)
class CurveParams:
    """The seven numbers of a house curve.

    Parameters
    ----------
    h_w_per_k
        Heat loss per kelvin of room minus outside.
    g_w
        Free heat (internal gains and the average sun).
    sun_w_per_wm2
        Heat the sun brings per W/m² of horizontal irradiance.
    k_w_per_k
        Floor figure against the mean water temperature (``K``, from the run hours).
    c_full_k
        Lift above the steady floor temperature at full load.
    c_cycle_k
        Extra lift when the pump cycles (load below ``q_full_w``).
    q_full_w
        Load from which the pump runs without cycling.
    """

    h_w_per_k: float
    g_w: float
    sun_w_per_wm2: float
    k_w_per_k: float
    c_full_k: float
    c_cycle_k: float
    q_full_w: float = DEFAULT_Q_FULL_W

    def valid(self) -> bool:
        """Return whether every number is finite and the divisors are positive."""
        numbers = (
            self.h_w_per_k,
            self.g_w,
            self.sun_w_per_wm2,
            self.k_w_per_k,
            self.c_full_k,
            self.c_cycle_k,
            self.q_full_w,
        )
        return (
            all(math.isfinite(value) for value in numbers)
            and self.k_w_per_k > 0.0
            and self.q_full_w > 0.0
            and self.h_w_per_k > 0.0
        )


def supply_figure(k_w_per_k: float, flow_w_per_k: float | None) -> float:
    """Return ``K_s = K / (1 + K / 2W)``; ``K`` itself without a flow figure."""
    if flow_w_per_k is None or not math.isfinite(flow_w_per_k) or flow_w_per_k <= 0.0:
        return k_w_per_k
    return k_w_per_k / (1.0 + k_w_per_k / (2.0 * flow_w_per_k))


@dataclass(frozen=True, slots=True)
class CurveLimits:
    """What the house curve is clamped to at one outside temperature.

    Parameters
    ----------
    configured_c
        The configured heating curve at the outside temperature.
    max_deviation_k
        Largest distance from ``configured_c``.
    low_c, high_c
        The safety bounds.
    """

    configured_c: float
    max_deviation_k: float
    low_c: float
    high_c: float


@dataclass(frozen=True, slots=True)
class CurveValue:
    """The house curve at one target, outside temperature and sun.

    Parameters
    ----------
    q_w
        Heat the house needs.
    k_s_w_per_k
        The floor figure against the supply at the flow used.
    floor_k
        ``Q / K_s``: the steady supply over the room.
    cycling_k
        ``c_full + c_cycle x max(0, 1 - Q / Q_full)``.
    raw_c
        ``target + floor_k + cycling_k`` before any clamp.
    water_c
        The water temperature after the clamps.
    clamp
        Which clamp set ``water_c`` (``None``: none).
    """

    q_w: float
    k_s_w_per_k: float
    floor_k: float
    cycling_k: float
    raw_c: float
    water_c: float
    clamp: Clamp | None


def house_curve(
    params: CurveParams,
    target_c: float,
    outside_c: float,
    sun_wm2: float | None,
    limits: CurveLimits,
    *,
    flow_w_per_k: float | None = None,
    use_sun: bool = False,
) -> CurveValue:
    """Return the house curve's water temperature (see the module docstring).

    Parameters
    ----------
    params
        The curve's parameters.
    target_c
        The room target.
    outside_c
        The effective outside temperature.
    sun_wm2
        Irradiance over the lead window (``None``: unknown, no sun term).
    limits
        Configured curve, deviation and safety bounds at ``outside_c``.
    flow_w_per_k
        The loop's heat per K of spread at the flow (``None``: ``K_s`` is ``K``).
    use_sun
        Subtract ``a x sun`` from the loss.

    Returns
    -------
    CurveValue
        The parts and the clamped result.
    """
    sun = sun_wm2 if use_sun and sun_wm2 is not None else 0.0
    loss = params.h_w_per_k * (target_c - outside_c) - params.g_w
    q = max(0.0, loss - params.sun_w_per_wm2 * sun)
    k_s = supply_figure(params.k_w_per_k, flow_w_per_k)
    floor = q / k_s
    cycling = params.c_full_k + params.c_cycle_k * max(0.0, 1.0 - q / params.q_full_w)
    raw = target_c + floor + cycling
    value = raw
    clamp: Clamp | None = None
    low = limits.configured_c - limits.max_deviation_k
    high = limits.configured_c + limits.max_deviation_k
    if value < low:
        value, clamp = low, "deviation_low"
    elif value > high:
        value, clamp = high, "deviation_high"
    if value < limits.low_c:
        value, clamp = limits.low_c, "safety_low"
    elif value > limits.high_c:
        value, clamp = limits.high_c, "safety_high"
    return CurveValue(q, k_s, floor, cycling, raw, value, clamp)


def curve_over(
    params: CurveParams,
    target_c: float,
    outsides: Sequence[float],
    sun_wm2: float | None,
    limits: Sequence[CurveLimits],
    *,
    flow_w_per_k: float | None = None,
    use_sun: bool = False,
) -> list[CurveValue]:
    """Return :func:`house_curve` at every outside temperature of ``outsides``.

    Parameters
    ----------
    params
        The curve's parameters.
    target_c
        The room target.
    outsides
        Effective outside temperatures.
    sun_wm2
        Irradiance, the same at every point.
    limits
        The clamps at each outside temperature (same length as ``outsides``).
    flow_w_per_k
        The loop's heat per K of spread at the flow.
    use_sun
        Subtract ``a x sun`` from the loss.

    Returns
    -------
    list of CurveValue
        One value per outside temperature.
    """
    return [
        house_curve(
            params, target_c, outside, sun_wm2, limit, flow_w_per_k=flow_w_per_k, use_sun=use_sun
        )
        for outside, limit in zip(outsides, limits, strict=True)
    ]
