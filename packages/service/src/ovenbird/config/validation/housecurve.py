"""Rules of the house curve settings: mode ``on`` and the sun's gain stay locked.

The simulator evaluation (``docs/evaluation/house-curve.md``) did not pass the house
curve driving the water (``control_house_curve_mode`` ``on``): on the reference plant it
cost comfort against the configured curve with the room PI, even with the plant's own
parameters. Until an evaluation passes, a change to ``on`` is refused
(``house_curve_on_locked``); ``advise`` and ``off`` stay as they are.

The house curve's sun coefficient (``control_house_curve_sun_w_per_wm2``) is fitted, but
using it in the controller (``control_house_curve_use_sun``) did not pass either: until
then switching it on is refused (``house_curve_sun_locked``).

The lock refuses a change only, where one is validated or applied
(:func:`house_curve_change_issues`). A stored or environment value loads as before, so
the rest of the configuration stays in force: a stored ``on`` runs as ``advise`` and a
stored ``use_sun`` runs without the sun, with a warning at load
(:func:`house_curve_load_warnings`). Unlocking is a code change
(:data:`HOUSE_CURVE_ON_LOCKED`, :data:`SUN_LOCKED`), not a setting, so a stored or deployed
configuration cannot switch either on early.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Final

from ovenbird.config.values import Issue

if TYPE_CHECKING:
    from ovenbird.config.settings import Settings

HOUSE_CURVE_ON_LOCKED: Final = True
HOUSE_CURVE_ON_LOCKED_MESSAGE: Final = (
    "the house curve did not pass its evaluation: control_house_curve_mode on is locked, use advise"
)
SUN_LOCKED: Final = True
SUN_LOCKED_MESSAGE: Final = (
    "the house curve's sun gain is not evaluated yet: control_house_curve_use_sun stays off"
)
MODE_FIELD: Final = "control_house_curve_mode"
SUN_FIELD: Final = "control_house_curve_use_sun"


def on_locked() -> bool:
    """Whether mode ``on`` is locked (read at call time, so tests can unlock it)."""
    return HOUSE_CURVE_ON_LOCKED


def sun_locked() -> bool:
    """Whether the sun's gain is locked (read at call time, so tests can unlock it)."""
    return SUN_LOCKED


def house_curve_change_issues(candidate: Settings, changes: Mapping[str, Any]) -> list[Issue]:
    """Return the refusals of a change that switches mode ``on`` or the sun's gain on.

    Parameters
    ----------
    candidate
        The settings the change would give.
    changes
        Field to new value of the change; only the fields it sets are checked, so a
        stored value from before the lock does not block other changes.

    Returns
    -------
    list of Issue
        ``house_curve_on_locked`` and ``house_curve_sun_locked`` while locked.
    """
    issues: list[Issue] = []
    if (
        on_locked()
        and changes.get(MODE_FIELD) is not None
        and candidate.control_house_curve_mode == "on"
    ):
        issues.append(Issue(MODE_FIELD, "house_curve_on_locked", HOUSE_CURVE_ON_LOCKED_MESSAGE))
    if (
        sun_locked()
        and changes.get(SUN_FIELD) is not None
        and candidate.control_house_curve_use_sun
    ):
        issues.append(Issue(SUN_FIELD, "house_curve_sun_locked", SUN_LOCKED_MESSAGE))
    return issues


def house_curve_load_warnings(settings: Settings) -> list[str]:
    """Return the warnings for a loaded ``on`` or sun's gain that run locked.

    Parameters
    ----------
    settings
        The effective settings at load (stored, environment or options file values).

    Returns
    -------
    list of str
        One line per locked value that the controller overrides.
    """
    warnings: list[str] = []
    if on_locked() and settings.control_house_curve_mode == "on":
        warnings.append(
            f"{MODE_FIELD} on is locked (the house curve did not pass its evaluation); "
            "the house curve runs as advise"
        )
    if sun_locked() and settings.control_house_curve_use_sun:
        warnings.append(
            f"{SUN_FIELD} is locked (the sun's gain is not evaluated yet); "
            "the house curve runs without the sun"
        )
    return warnings
