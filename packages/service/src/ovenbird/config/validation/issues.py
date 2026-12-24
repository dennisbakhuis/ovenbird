"""Cross-field rules of the settings, gathered from the feature modules.

Cross-field rules are :class:`~ovenbird.config.values.Issue` objects
(:func:`control_issues`), so the configuration API reports them per field with a
stable code; at load time they are raised as one validation error
(:func:`raise_issues`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic_core import PydanticCustomError

import ovenbird.stove.validation as stove_validation
from ovenbird.config.validation.dayshift import dayshift_issues
from ovenbird.config.validation.duty import duty_issues
from ovenbird.config.validation.grid import grid_issues
from ovenbird.config.validation.housecurve import house_curve_issues
from ovenbird.config.validation.inputs import input_issues
from ovenbird.config.validation.limits import limit_issues
from ovenbird.config.validation.room import outside_issues, room_issues
from ovenbird.config.validation.schedule import schedule_issues
from ovenbird.config.validation.weather import weather_issues
from ovenbird.config.values import Issue

if TYPE_CHECKING:
    from ovenbird.config.settings import Settings


def control_issues(settings: Settings) -> list[Issue]:
    """Return every violated cross-field rule of ``settings``.

    The rules: plain MQTT inputs that never stand in for the pump's own data, room
    signal consistency, a known outside thermometer in °C, pump duty
    order and clamp, the wood-stove thresholds, timers and reference room, minimum setpoint
    below the maximum supply, an explicit curve inside ``[minimum setpoint, maximum
    supply]`` and the safety envelope, the integrator limit within the output
    limit, the start ramp inside the envelope, a complete weather location, the order of
    the day shift windows, the acknowledgement ``control_dayshift_use`` = ``on`` needs, the
    time schedule's entries (:mod:`ovenbird.config.validation.schedule`), the house
    curve's locked sun gain (:mod:`ovenbird.config.validation.housecurve`) and finally the
    controller's own checks on the merged configuration.

    Parameters
    ----------
    settings
        Field-validated settings.

    Returns
    -------
    list of Issue
        Empty when the settings are consistent.
    """
    issues = [
        *input_issues(settings),
        *room_issues(settings),
        *outside_issues(settings),
        *grid_issues(settings),
        *duty_issues(settings),
        *stove_validation.stove_issues(settings),
        *limit_issues(settings),
        *weather_issues(settings),
        *dayshift_issues(settings),
        *schedule_issues(settings),
        *house_curve_issues(settings),
    ]
    if issues:
        return issues
    try:
        settings.controller_config()
    except ValueError as exc:
        return [Issue(None, "invalid", str(exc))]
    return []


def raise_issues(settings: Settings) -> None:
    """Raise every violated cross-field rule of ``settings`` as one validation error.

    Raises
    ------
    PydanticCustomError
        ``config_issues``, with the issues' API form in its context.
    """
    issues = control_issues(settings)
    if issues:
        raise PydanticCustomError(
            "config_issues",
            "{summary}",
            {
                "summary": "; ".join(issue.message for issue in issues),
                "issues": [issue.to_json() for issue in issues],
            },
        )
