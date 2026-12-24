"""Rules of the house curve settings: the sun's gain stays locked.

The house curve's sun coefficient (``control_house_curve_sun_w_per_wm2``) is fitted, but
using it in the controller (``control_house_curve_use_sun``) waits for an evaluation of
the forecast's irradiance against the room: until then switching it on is refused
(``house_curve_sun_locked``). Unlocking is a code change (:data:`SUN_LOCKED`), not a
setting, so a stored or deployed configuration cannot switch it on early.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from ovenbird.config.values import Issue

if TYPE_CHECKING:
    from ovenbird.config.settings import Settings

SUN_LOCKED: Final = True
SUN_LOCKED_MESSAGE: Final = (
    "the house curve's sun gain is not evaluated yet: control_house_curve_use_sun stays off"
)


def house_curve_issues(settings: Settings) -> list[Issue]:
    """Return the refusal of the sun's gain while it is locked."""
    if SUN_LOCKED and settings.control_house_curve_use_sun:
        return [Issue("control_house_curve_use_sun", "house_curve_sun_locked", SUN_LOCKED_MESSAGE)]
    return []
