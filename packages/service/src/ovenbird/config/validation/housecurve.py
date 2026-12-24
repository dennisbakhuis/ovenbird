"""Rules of the house curve settings: mode ``on`` and the sun's gain stay locked.

The simulator evaluation (``docs/evaluation/house-curve.md``) did not pass the house
curve driving the water (``control_house_curve_mode`` ``on``): on the reference plant it
cost comfort against the configured curve with the room PI, even with the plant's own
parameters. Until an evaluation passes, ``on`` is refused (``house_curve_on_locked``) and
the controller runs ``advise`` instead; ``advise`` and ``off`` stay as they are.

The house curve's sun coefficient (``control_house_curve_sun_w_per_wm2``) is fitted, but
using it in the controller (``control_house_curve_use_sun``) did not pass either: until
then switching it on is refused (``house_curve_sun_locked``).

Unlocking is a code change (:data:`HOUSE_CURVE_ON_LOCKED`, :data:`SUN_LOCKED`), not a
setting, so a stored or deployed configuration cannot switch either on early.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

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


def on_locked() -> bool:
    """Whether mode ``on`` is locked (read at call time, so tests can unlock it)."""
    return HOUSE_CURVE_ON_LOCKED


def house_curve_issues(settings: Settings) -> list[Issue]:
    """Return the refusals of mode ``on`` and of the sun's gain while they are locked."""
    issues: list[Issue] = []
    if on_locked() and settings.control_house_curve_mode == "on":
        issues.append(
            Issue(
                "control_house_curve_mode", "house_curve_on_locked", HOUSE_CURVE_ON_LOCKED_MESSAGE
            )
        )
    if SUN_LOCKED and settings.control_house_curve_use_sun:
        issues.append(
            Issue("control_house_curve_use_sun", "house_curve_sun_locked", SUN_LOCKED_MESSAGE)
        )
    return issues
