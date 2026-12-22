"""Cross-field rules of the grid and solar signals."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ovenbird.config.values import Issue
from ovenbird_core.inputs import ENERGY_FACTORS, POWER, POWER_FACTORS

if TYPE_CHECKING:
    from ovenbird.config.settings import Settings

SIGNAL_FIELDS = (
    "grid_import_power_signal",
    "grid_export_power_signal",
    "grid_net_power_signal",
    "pv_power_signal",
    "pv_energy_signal",
)
SIGNAL_LIST_FIELDS = ("grid_import_energy_signals", "grid_export_energy_signals")


def grid_issues(settings: Settings) -> list[Issue]:
    """Return the violated rules of the grid and solar signals.

    Every signal must be receivable, the import and export power come as a pair, a
    net power excludes the pair, and a plain MQTT input used as a power or an energy
    must be configured in a unit that converts to W or kWh (an HA entity's unit is
    checked on every state instead).

    Parameters
    ----------
    settings
        Settings holding the grid and solar signals.
    """
    issues: list[Issue] = []
    for field in (*SIGNAL_FIELDS, *SIGNAL_LIST_FIELDS):
        value = getattr(settings, field)
        signals = (value,) if isinstance(value, str) else (value or ())
        for signal in signals:
            if not settings.signal_known(signal, heishamon=False):
                issues.append(
                    Issue(
                        field,
                        "signal_unknown",
                        f"{field} {signal!r} is neither ha/<entity_id> with HA configured "
                        "nor the signal of a configured MQTT input",
                        {"signal": signal},
                    )
                )
    issues += _unit_issues(settings)
    imported = settings.grid_import_power_signal
    exported = settings.grid_export_power_signal
    if settings.grid_net_power_signal is not None and (imported or exported):
        issues.append(
            Issue(
                "grid_net_power_signal",
                "grid_power_ambiguous",
                "grid_net_power_signal replaces grid_import_power_signal and "
                "grid_export_power_signal; set one or the other",
            )
        )
    elif (imported is None) != (exported is None):
        issues.append(
            Issue(
                "grid_import_power_signal" if imported is None else "grid_export_power_signal",
                "grid_power_incomplete",
                "grid import and export power come as a pair (or use grid_net_power_signal)",
            )
        )
    return issues


def _unit_issues(settings: Settings) -> list[Issue]:
    """Return an issue for each plain MQTT grid or solar input whose unit does not convert.

    Parameters
    ----------
    settings
        Settings holding the grid and solar signals and the MQTT inputs.
    """
    issues: list[Issue] = []
    for item in settings.mqtt_inputs:
        quantity = settings.signal_quantity(item.signal_id)
        if quantity is None:
            continue
        units = POWER_FACTORS if quantity == POWER else ENERGY_FACTORS
        if item.unit is not None and item.unit.strip() in units:
            continue
        issues.append(
            Issue(
                "mqtt_inputs",
                "grid_unit",
                f"the MQTT input {item.signal_id!r} is read as a {quantity}; set its unit "
                f"to one of {', '.join(units)}",
                {"signal": item.signal_id, "unit": item.unit, "quantity": quantity},
            )
        )
    return issues
