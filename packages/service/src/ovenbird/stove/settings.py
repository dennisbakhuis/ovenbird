"""Wood-stove mode settings (``control_stove_*``) and the controller configuration they give.

Every field but the two switches is a :class:`~ovenbird_core.control.StoveConfig`
setting, or for ``control_stove_power_*`` a :class:`~ovenbird_core.control.PowerConfig`
setting (switching the pump off during an episode; its thresholds and dwell times also
serve the summer switch's ``control_summer_power_off``): its default, range, unit and
description come from core (:func:`~ovenbird.config.fromcore.core_field`). The
cross-field rules are in :mod:`ovenbird.stove.validation`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pydantic import field_validator

from ovenbird.config.fromcore import FeatureSettings, core_field
from ovenbird.config.values import PowerModeName
from ovenbird_core.control import PowerConfig, StoveConfig

if TYPE_CHECKING:
    from ovenbird.config.settings import Settings


class StoveSettings(FeatureSettings):
    """Wood-stove mode (``control_stove_*``).

    Parameters
    ----------
    control_stove_enabled
        Wood-stove mode on (off by default; also needed for a manual start).
    control_stove_rise_enabled
        Fast-rise trigger on; off leaves ``StoveConfig.rise_k`` unset.
    control_stove_reference_signal
        :attr:`StoveConfig.reference <ovenbird_core.control.StoveConfig.reference>`;
        its HA entity is subscribed automatically.
    control_stove_power_off, control_stove_power_mode, control_stove_power_off_c,
    control_stove_power_on_c, control_stove_power_off_k, control_stove_power_on_k,
    control_stove_power_min_off_s, control_stove_power_min_on_s
        :class:`~ovenbird_core.control.PowerConfig`: switch the pump off during an
        episode (off by default), the threshold mode, the absolute and relative
        thresholds and the dwell times (shared with the summer switch's power-off).
    """

    control_stove_enabled: bool = False
    control_stove_auto: bool = core_field(StoveConfig, "auto")
    control_stove_enter_above_k: float = core_field(StoveConfig, "enter_above_k")
    control_stove_exit_hysteresis_k: float = core_field(StoveConfig, "exit_hysteresis_k")
    control_stove_rise_enabled: bool = True
    control_stove_rise_k: float = core_field(StoveConfig, "rise_k")
    control_stove_rise_window_s: float = core_field(StoveConfig, "rise_window_s")
    control_stove_backoff_k: float = core_field(StoveConfig, "backoff_k")
    control_stove_to_minimum: bool = core_field(StoveConfig, "to_minimum")
    control_stove_min_active_s: float = core_field(StoveConfig, "min_active_s")
    control_stove_max_active_s: float = core_field(StoveConfig, "max_active_s")
    control_stove_reentry_hold_s: float = core_field(StoveConfig, "reentry_hold_s")
    control_stove_reference_signal: str | None = core_field(StoveConfig, "reference")
    control_stove_reference_floor_c: float = core_field(StoveConfig, "reference_floor_c")
    control_stove_reference_band_k: float = core_field(StoveConfig, "reference_band_k")
    control_stove_power_off: bool = core_field(PowerConfig, "stove")
    control_stove_power_mode: PowerModeName = core_field(PowerConfig, "mode")
    control_stove_power_off_c: float = core_field(PowerConfig, "off_c")
    control_stove_power_on_c: float = core_field(PowerConfig, "on_c")
    control_stove_power_off_k: float = core_field(PowerConfig, "off_k")
    control_stove_power_on_k: float = core_field(PowerConfig, "on_k")
    control_stove_power_min_off_s: float = core_field(PowerConfig, "min_off_s")
    control_stove_power_min_on_s: float = core_field(PowerConfig, "min_on_s")

    @field_validator("control_stove_reference_signal", mode="before")
    @classmethod
    def _empty_reference_is_unset(cls, value: Any) -> Any:
        """Treat an empty reference signal as unset."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    def stove_config(self) -> StoveConfig | None:
        """Return the wood-stove mode configuration (``None`` when it is off)."""
        if not self.control_stove_enabled:
            return None
        return StoveConfig(
            auto=self.control_stove_auto,
            enter_above_k=self.control_stove_enter_above_k,
            exit_hysteresis_k=self.control_stove_exit_hysteresis_k,
            rise_k=self.control_stove_rise_k if self.control_stove_rise_enabled else None,
            rise_window_s=self.control_stove_rise_window_s,
            backoff_k=self.control_stove_backoff_k,
            to_minimum=self.control_stove_to_minimum,
            min_active_s=self.control_stove_min_active_s,
            max_active_s=self.control_stove_max_active_s,
            reentry_hold_s=self.control_stove_reentry_hold_s,
            reference=self.control_stove_reference_signal,
            reference_floor_c=self.control_stove_reference_floor_c,
            reference_band_k=self.control_stove_reference_band_k,
        )


def power_config(settings: Settings) -> PowerConfig | None:
    """Return the pump power-off rule (``None`` while no cause switches the pump off).

    Parameters
    ----------
    settings
        Settings with ``control_stove_power_*``, ``control_summer_power_off`` and
        ``control_schedule_power``.
    """
    stove = settings.control_stove_enabled and settings.control_stove_power_off
    summer = settings.control_summer_enabled and settings.control_summer_power_off
    schedule = settings.control_schedule_enabled and settings.control_schedule_power
    if not stove and not summer and not schedule:
        return None
    return PowerConfig(
        stove=stove,
        summer=summer,
        schedule=schedule,
        mode=settings.control_stove_power_mode,  # type: ignore[arg-type]
        off_c=settings.control_stove_power_off_c,
        on_c=settings.control_stove_power_on_c,
        off_k=settings.control_stove_power_off_k,
        on_k=settings.control_stove_power_on_k,
        min_off_s=settings.control_stove_power_min_off_s,
        min_on_s=settings.control_stove_power_min_on_s,
    )
