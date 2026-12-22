"""Grid and solar input settings (``grid_*``, ``pv_*``): optional Home Assistant signals."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import field_validator
from pydantic_settings import NoDecode

from ovenbird.config.fromcore import FeatureSettings
from ovenbird.config.sources import split_list

type NetPositive = Literal["import", "export"]


class GridSettings(FeatureSettings):
    """Where the house's grid and solar numbers come from; all optional, nothing uses them yet.

    Parameters
    ----------
    grid_import_energy_signals, grid_export_energy_signals
        Cumulative energy counters (``Wh`` or ``kWh``, read as kWh) of what the house
        draws from and feeds into the grid; several counters (tariff 1 and 2) add up.
    grid_import_power_signal, grid_export_power_signal
        Momentary power (``W`` or ``kW``, read as W) drawn from and fed into the grid.
    grid_net_power_signal
        One signed grid power instead of the pair above.
    grid_net_positive
        Direction a positive net power stands for: ``import`` or ``export``.
    pv_power_signal, pv_energy_signal
        Solar production: momentary power (read as W) and cumulative energy (as kWh).
    """

    grid_import_energy_signals: Annotated[tuple[str, ...], NoDecode] = ()
    grid_export_energy_signals: Annotated[tuple[str, ...], NoDecode] = ()
    grid_import_power_signal: str | None = None
    grid_export_power_signal: str | None = None
    grid_net_power_signal: str | None = None
    grid_net_positive: NetPositive = "import"
    pv_power_signal: str | None = None
    pv_energy_signal: str | None = None

    @field_validator("grid_import_energy_signals", "grid_export_energy_signals", mode="before")
    @classmethod
    def _split_signals(cls, value: Any) -> Any:
        """Read a signal list from a comma-separated text; an unset value is empty."""
        return () if value is None else split_list(value)

    @field_validator("grid_import_energy_signals", "grid_export_energy_signals")
    @classmethod
    def _unique_signals(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Strip the signals and drop blanks and repeats, keeping the order."""
        return tuple(dict.fromkeys(item.strip() for item in value if item.strip()))

    @field_validator(
        "grid_import_power_signal",
        "grid_export_power_signal",
        "grid_net_power_signal",
        "pv_power_signal",
        "pv_energy_signal",
        mode="before",
    )
    @classmethod
    def _empty_is_unset(cls, value: Any) -> Any:
        """Treat an empty signal as unset."""
        if isinstance(value, str) and not value.strip():
            return None
        return value
