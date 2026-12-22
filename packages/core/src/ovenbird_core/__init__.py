"""Pure domain logic for the ovenbird heat pump controller."""

from importlib.metadata import version

from ovenbird_core.catalogue import (
    CATALOGUE,
    CONTROL_SIGNALS,
    HeishaSignal,
    TopicSpec,
    ValueKind,
)
from ovenbird_core.control import (
    ControlInputs,
    Controller,
    DecisionRecord,
    OvenbirdConfig,
    OvenbirdController,
    StepResult,
)
from ovenbird_core.derived import (
    Derived,
    GridPower,
    compressor_running,
    defrost_active,
    dhw_active,
    grid_surplus_w,
    heat_delivered_w,
    heat_power_w,
)
from ovenbird_core.heishamon import (
    DEFAULT_BASE,
    HEARTBEAT_METRICS,
    Heartbeat,
    HeishaMonParser,
    LwtNotice,
    MqttMessage,
    ParseResult,
    recorded_only,
)
from ovenbird_core.inputs import InputRouter, MqttSignal, ha_reading, ha_signal
from ovenbird_core.instant import Instant
from ovenbird_core.pumpsettings import (
    NO_ERROR,
    PRO_SETTINGS,
    PUMP_ACTIONS,
    PUMP_SETTINGS,
    PumpAction,
    PumpActionSpec,
    PumpSetting,
    PumpSettingSpec,
    pump_setting_spec,
)
from ovenbird_core.readings import (
    Ignored,
    ParseError,
    ParseErrorKind,
    Reading,
    SignalId,
    SourceKind,
    Value,
)
from ovenbird_core.store import (
    HeishaMonStatus,
    SignalView,
    Snapshot,
    StalenessPolicy,
    StateStore,
)

__version__ = version("ovenbird-core")

__all__ = [
    "CATALOGUE",
    "CONTROL_SIGNALS",
    "DEFAULT_BASE",
    "HEARTBEAT_METRICS",
    "NO_ERROR",
    "PRO_SETTINGS",
    "PUMP_ACTIONS",
    "PUMP_SETTINGS",
    "ControlInputs",
    "Controller",
    "DecisionRecord",
    "Derived",
    "GridPower",
    "Heartbeat",
    "HeishaMonParser",
    "HeishaMonStatus",
    "HeishaSignal",
    "Ignored",
    "InputRouter",
    "Instant",
    "LwtNotice",
    "MqttMessage",
    "MqttSignal",
    "OvenbirdConfig",
    "OvenbirdController",
    "ParseError",
    "ParseErrorKind",
    "ParseResult",
    "PumpAction",
    "PumpActionSpec",
    "PumpSetting",
    "PumpSettingSpec",
    "Reading",
    "SignalId",
    "SignalView",
    "Snapshot",
    "SourceKind",
    "StalenessPolicy",
    "StateStore",
    "StepResult",
    "TopicSpec",
    "Value",
    "ValueKind",
    "__version__",
    "compressor_running",
    "defrost_active",
    "dhw_active",
    "grid_surplus_w",
    "ha_reading",
    "ha_signal",
    "heat_delivered_w",
    "heat_power_w",
    "pump_setting_spec",
    "recorded_only",
]
