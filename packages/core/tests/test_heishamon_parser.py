from __future__ import annotations

import pytest

from ovenbird_core.catalogue import (
    CATALOGUE,
    CONTROL_SIGNALS,
    EXTRA_PREFIX,
    MAIN_PREFIX,
    OPTIONAL_PREFIX,
    HeishaSignal,
    ValueKind,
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
from ovenbird_core.instant import Instant
from ovenbird_core.readings import Ignored, ParseError, ParseErrorKind, Reading, SourceKind

NOW = Instant.from_unix(1_794_528_000.0)
PARSER = HeishaMonParser()


def parse(suffix: str, payload: str | bytes, *, retained: bool = False) -> ParseResult:
    """Parse ``payload`` on the HeishaMon topic ``suffix``."""
    return PARSER.parse(f"{DEFAULT_BASE}/{suffix}", payload, retained=retained, instant=NOW)


def reading(suffix: str, payload: str | bytes) -> Reading:
    """Parse and return the Reading, failing if the result is another type."""
    result = parse(suffix, payload)
    assert isinstance(result, Reading), result
    return result


def error(suffix: str, payload: str | bytes) -> ParseError:
    """Parse and return the ParseError, failing if the result is another type."""
    result = parse(suffix, payload)
    assert isinstance(result, ParseError), result
    return result


def test_catalogue_and_signal_enum_agree() -> None:
    """The control catalogue is the HeishaSignal enum; every entry has sane ranges."""
    assert {str(signal) for signal in HeishaSignal} == CONTROL_SIGNALS
    assert set(CATALOGUE) >= CONTROL_SIGNALS
    for signal, spec in CATALOGUE.items():
        assert spec.recorded_only is (signal not in CONTROL_SIGNALS)
        assert spec.signal == signal
        if spec.kind is ValueKind.ENUM:
            assert spec.meanings
        if spec.kind in (ValueKind.INT, ValueKind.FLOAT):
            assert spec.minimum is not None
            assert spec.maximum is not None
            assert spec.minimum < spec.maximum


def test_catalogue_holds_every_firmware_topic() -> None:
    """All 144 ``main``, 6 ``extra`` and 7 ``optional`` topics of HeishaMon are catalogued."""
    prefixes = [spec.prefix for spec in CATALOGUE.values()]
    assert prefixes.count(MAIN_PREFIX) == 144
    assert prefixes.count(EXTRA_PREFIX) == 6
    assert prefixes.count(OPTIONAL_PREFIX) == 7


@pytest.mark.parametrize(
    ("suffix", "payload", "value", "unit"),
    [
        ("main/Buffer_Temp", "45", 45, "°C"),
        ("main/DHW_Temp", "52", 52, "°C"),
        ("main/Z1_Temp", "31", 31, "°C"),
        ("main/High_Pressure", "10.4", 10.4, "kgf/cm²"),
        ("main/Water_Pressure", "1.42", 1.42, "bar"),
        ("main/Fan1_Motor_Speed", "540", 540, "r/min"),
        ("main/Expansion_Valve", "167", 167, "steps"),
        ("main/Z1_Valve_PID", "12.5", 12.5, "%"),
        ("main/Bivalent_Advanced_Start_Delay", "30", 30, "min"),
        ("extra/Heat_Power_Consumption_Extra", "1234", 1234, "W"),
    ],
)
def test_recorded_only_numeric_topics(
    suffix: str, payload: str, value: float, unit: str | None
) -> None:
    """Topics catalogued for recording parse like the control ones."""
    result = reading(suffix, payload)
    assert result.value == value
    assert result.unit == unit
    assert result.signal == suffix
    assert CATALOGUE[suffix].recorded_only


@pytest.mark.parametrize(
    ("suffix", "payload", "meaning"),
    [
        ("main/Solar_Mode", "2", "dhw"),
        ("main/TwoWay_Valve_State", "1", "heat"),
        ("main/Bivalent_Mode", "2", "advanced_parallel"),
        ("optional/Z1_Mixing_Valve", "2", "increase"),
        ("optional/Alarm_State", "1", "on"),
    ],
)
def test_recorded_only_enum_topics(suffix: str, payload: str, meaning: str) -> None:
    """Recorded enum topics carry their code and the catalogue gives its meaning."""
    result = reading(suffix, payload)
    assert isinstance(result.value, int)
    assert CATALOGUE[suffix].meaning(result.value) == meaning


@pytest.mark.parametrize(
    "suffix", ["main/Buffer_Temp", "main/DHW_Temp", "main/Z2_Temp", "main/Water_Pressure"]
)
@pytest.mark.parametrize("payload", ["-78", "-128", "-0.02"])
def test_absent_sensor_values_are_rejected(suffix: str, payload: str) -> None:
    """The firmware's "no sensor" values of recorded topics are out of range."""
    if CATALOGUE[suffix].kind is ValueKind.INT and "." in payload:
        return
    assert error(suffix, payload).kind is ParseErrorKind.OUT_OF_RANGE


@pytest.mark.parametrize(
    ("suffix", "payload", "value", "unit"),
    [
        ("1wire/28ff641e93acb036", "28.69", 28.69, "°C"),
        ("1wire/28ff641e93acb036", "-3", -3.0, "°C"),
        ("1wire/28ff641e93acb036/alias", "NOT SET", "NOT SET", None),
        ("s0/Watt/1", "0", 0.0, "W"),
        ("s0/Watt/2", "1840", 1840.0, "W"),
        ("s0/Watthour/1", "0.00", 0.0, "Wh"),
        ("s0/WatthourTotal/1", "22.50", 22.5, "Wh"),
        ("opentherm/write/roomTemp", "21.5", 21.5, None),
        ("opentherm/write/chEnable", "true", True, None),
        ("opentherm/read/flameState", "false", False, None),
    ],
)
def test_board_extras_become_readings(
    suffix: str, payload: str, value: float | bool | str, unit: str | None
) -> None:
    """1-wire, S0 and OpenTherm topics become readings named after their topic."""
    result = reading(suffix, payload)
    assert result.signal == suffix
    assert result.value == value
    assert type(result.value) is type(value)
    assert result.unit == unit
    assert result.source is SourceKind.HEISHAMON


@pytest.mark.parametrize(
    ("suffix", "payload"),
    [
        ("1wire/28ff641e93acb036", "-127"),
        ("1wire/28ff641e93acb036", "abc"),
        ("s0/Watt/1", "-5"),
        ("s0/WatthourTotal/1", "nan"),
        ("opentherm/write/roomTemp", "warm"),
        ("1wire/28ff641e93acb036/alias", "x" * 100),
    ],
)
def test_bad_board_extras_are_errors(suffix: str, payload: str) -> None:
    """Unusable 1-wire, S0 and OpenTherm payloads are parse errors of their signal."""
    result = error(suffix, payload)
    assert result.signal == suffix


@pytest.mark.parametrize(
    ("suffix", "payload", "value", "unit"),
    [
        ("main/Main_Outlet_Temp", "34.5", 34.5, "°C"),
        ("main/Main_Inlet_Temp", "28", 28.0, "°C"),
        ("main/Pump_Flow", "25.55", 25.55, "l/min"),
        ("main/Compressor_Current", "4.0", 4.0, "A"),
        ("main/Outside_Temp", "-3", -3, "°C"),
        ("main/Compressor_Freq", "48", 48, "Hz"),
        ("main/Heat_Power_Production", "11200", 11200, "W"),
        ("main/Max_Pump_Duty", "159", 159, None),
        ("main/Heating_Off_Outdoor_Temp", "30", 30, "°C"),
        ("main/Z1_Heat_Request_Temp", "-5", -5, "°C"),
        ("main/Z1_Heat_Curve_Outside_High_Temp", "-5", -5, "°C"),
    ],
)
def test_numeric_topics(suffix: str, payload: str, value: float, unit: str | None) -> None:
    """Numeric topics parse to the expected value, type, unit and source."""
    result = reading(suffix, payload)
    assert result.value == value
    assert type(result.value) is type(value)
    assert result.unit == unit
    assert result.signal == suffix
    assert result.source is SourceKind.HEISHAMON
    assert result.observed == NOW
    assert result.retained is False


def test_float_topic_accepts_integer_payload_as_float() -> None:
    """An integer payload on a float topic is returned as float."""
    assert isinstance(reading("main/Main_Outlet_Temp", "35").value, float)


@pytest.mark.parametrize(
    ("suffix", "payload", "code", "meaning"),
    [
        ("main/Heatpump_State", "1", 1, "on"),
        ("main/Operating_Mode_State", "0", 0, "heat"),
        ("main/Operating_Mode_State", "8", 8, "auto_cool_dhw"),
        ("main/Heating_Mode", "1", 1, "direct"),
        ("main/Defrosting_State", "1", 1, "on"),
        ("main/ThreeWay_Valve_State", "1", 1, "dhw"),
        ("main/Quiet_Mode_Level", "3", 3, "level_3"),
        ("main/Room_Heater_State", "0", 0, "blocked"),
        ("main/Internal_Heater_State", "1", 1, "active"),
        ("main/Zones_State", "2", 2, "zone1_and_zone2"),
    ],
)
def test_enum_topics(suffix: str, payload: str, code: int, meaning: str) -> None:
    """Enum topics parse to their code and the catalogue gives the meaning."""
    result = reading(suffix, payload)
    assert result.value == code
    assert result.unit is None
    assert CATALOGUE[suffix].meaning(code) == meaning


@pytest.mark.parametrize(
    ("suffix", "payload"),
    [
        ("main/Error", "No error"),
        ("main/Error", "H62"),
        ("main/Error", "F12"),
        ("main/Heat_Pump_Model", "C2 D3 0B 33 65 B2 D3 0B 94 65"),
    ],
)
def test_text_topics(suffix: str, payload: str) -> None:
    """Text topics keep their payload unchanged."""
    assert reading(suffix, payload).value == payload


def test_payload_whitespace_is_tolerated() -> None:
    """Surrounding whitespace in a numeric payload is ignored."""
    assert reading("main/Compressor_Freq", " 48\n").value == 48


def test_bytes_payload_is_decoded() -> None:
    """A bytes payload is decoded and parsed."""
    assert reading("main/Main_Outlet_Temp", b"30.5").value == 30.5


@pytest.mark.parametrize(
    ("suffix", "payload", "kind"),
    [
        ("main/Main_Outlet_Temp", "", ParseErrorKind.MALFORMED),
        ("main/Main_Outlet_Temp", "abc", ParseErrorKind.MALFORMED),
        ("main/Main_Outlet_Temp", "nan", ParseErrorKind.MALFORMED),
        ("main/Main_Outlet_Temp", "inf", ParseErrorKind.MALFORMED),
        ("main/Main_Outlet_Temp", "1e3", ParseErrorKind.MALFORMED),
        ("main/Main_Outlet_Temp", "3_4", ParseErrorKind.MALFORMED),
        ("main/Main_Outlet_Temp", "٣٤", ParseErrorKind.MALFORMED),
        ("main/Main_Outlet_Temp", "-78", ParseErrorKind.OUT_OF_RANGE),
        ("main/Main_Outlet_Temp", "1" * 40, ParseErrorKind.MALFORMED),
        ("main/Compressor_Freq", "48.5", ParseErrorKind.MALFORMED),
        ("main/Compressor_Freq", "-1", ParseErrorKind.OUT_OF_RANGE),
        ("main/Compressor_Freq", "999", ParseErrorKind.OUT_OF_RANGE),
        ("main/Outside_Temp", "-128", ParseErrorKind.OUT_OF_RANGE),
        ("main/Heat_Power_Production", "-200", ParseErrorKind.OUT_OF_RANGE),
        ("main/Pump_Flow", "-0.5", ParseErrorKind.OUT_OF_RANGE),
        ("main/Heatpump_State", "-1", ParseErrorKind.UNKNOWN_ENUM),
        ("main/Heatpump_State", "2", ParseErrorKind.UNKNOWN_ENUM),
        ("main/Operating_Mode_State", "9", ParseErrorKind.UNKNOWN_ENUM),
        ("main/Heating_Mode", "on", ParseErrorKind.MALFORMED),
        ("main/Error", "H6", ParseErrorKind.MALFORMED),
        ("main/Error", "", ParseErrorKind.MALFORMED),
        ("main/Heat_Pump_Model", "32 D4", ParseErrorKind.MALFORMED),
    ],
)
def test_malformed_payloads_become_typed_errors(
    suffix: str, payload: str, kind: ParseErrorKind
) -> None:
    """Bad payloads become a ParseError of the expected kind with signal, time and detail."""
    result = error(suffix, payload)
    assert result.kind is kind
    assert result.signal == suffix
    assert result.observed == NOW
    assert result.detail


def test_unknown_enum_minus_one_is_explained() -> None:
    """An enum payload of -1 is reported as unknown."""
    assert "unknown" in error("main/Defrosting_State", "-1").detail


def test_invalid_utf8_is_malformed() -> None:
    """A payload that is not valid UTF-8 is a malformed error."""
    assert error("main/Main_Outlet_Temp", b"\xff\xfe").kind is ParseErrorKind.MALFORMED


def test_long_payload_is_truncated_in_the_error() -> None:
    """An overlong payload is truncated in the error."""
    result = error("main/Error", "X" * 10_000)
    assert len(result.payload) < 300


def test_retained_flag_is_carried() -> None:
    """The retained flag is carried into the Reading."""
    result = parse("main/Outside_Temp", "3", retained=True)
    assert isinstance(result, Reading)
    assert result.retained is True


@pytest.mark.parametrize(
    ("topic", "reason"),
    [
        (f"{DEFAULT_BASE}/main/Not_A_Topic", "uncatalogued"),
        (f"{DEFAULT_BASE}/commands/SetCurves", "command"),
        (f"{DEFAULT_BASE}/s0/Volt/1", "not_used"),
        (f"{DEFAULT_BASE}/s0/Watt/one", "not_used"),
        (f"{DEFAULT_BASE}/1wire/a/b/c", "not_used"),
        (f"{DEFAULT_BASE}/opentherm/other/x", "not_used"),
        (f"{DEFAULT_BASE}/ip", "not_used"),
        (f"{DEFAULT_BASE}/log", "not_used"),
        ("other_base/main/Outside_Temp", "outside_base"),
        (DEFAULT_BASE, "outside_base"),
    ],
)
def test_unused_topics_are_ignored(topic: str, reason: str) -> None:
    """Uncatalogued, command and foreign topics are Ignored with a reason."""
    result = PARSER.parse(topic, "1", retained=False, instant=NOW)
    assert result == Ignored(topic, reason)


def test_topic_base_is_configurable() -> None:
    """A parser with another base topic reads only that base."""
    parser = HeishaMonParser(base="aquarea")
    result = parser.parse("aquarea/main/Outside_Temp", "4", retained=False, instant=NOW)
    assert isinstance(result, Reading)
    assert result.signal == HeishaSignal.OUTSIDE_TEMP
    assert isinstance(
        parser.parse(f"{DEFAULT_BASE}/main/Outside_Temp", "4", retained=False, instant=NOW),
        Ignored,
    )


STATS = (
    '{"uptime":2992216346,"voltage":3.3,"free memory":59,"free heap":201508,"wifi":-1,'
    '"mqtt reconnects":4,"total reads":600912,"good reads":600906,"bad crc reads":0,'
    '"bad header reads":1,"too short reads":0,"too long reads":2,"timeout reads":4,'
    '"version":"v4.2.3","board":"ESP32","rules active":0}'
)


def test_stats_become_a_heartbeat() -> None:
    """A stats message becomes a Heartbeat with every field HeishaMon publishes."""
    result = parse("stats", STATS)
    assert result == Heartbeat(
        observed=NOW,
        retained=False,
        uptime_s=2992216.346,
        version="v4.2.3",
        total_reads=600912,
        good_reads=600906,
        voltage_v=3.3,
        free_memory_pct=59.0,
        free_heap_bytes=201508,
        wifi_pct=-1,
        mqtt_reconnects=4,
        bad_crc_reads=0,
        bad_header_reads=1,
        too_short_reads=0,
        too_long_reads=2,
        timeout_reads=4,
        board="ESP32",
        rules_active=0,
    )


def test_heartbeat_metrics_are_its_numbers() -> None:
    """The metrics of a heartbeat are its numeric fields with their units."""
    result = parse("stats", STATS)
    assert isinstance(result, Heartbeat)
    metrics = result.metrics()
    assert metrics["uptime_s"] == (2992216.346, "s")
    assert metrics["voltage_v"] == (3.3, "V")
    assert metrics["free_heap_bytes"] == (201508.0, "B")
    assert metrics["wifi_pct"] == (-1.0, "%")
    assert metrics["timeout_reads"] == (4.0, None)
    assert set(metrics) == set(HEARTBEAT_METRICS)
    assert parse("stats", "{}") == Heartbeat(NOW, False)
    assert Heartbeat(NOW, False).metrics() == {}


def test_stats_with_unexpected_fields_still_count() -> None:
    """Unexpected stats field types still give a Heartbeat without the details."""
    result = parse("stats", '{"uptime":"soon","version":3,"total reads":-1}')
    assert result == Heartbeat(NOW, False)


@pytest.mark.parametrize("payload", ["", "not json", "[1,2]", "42", "[" * 5000])
def test_malformed_stats_are_errors(payload: str) -> None:
    """Non-JSON or non-object stats payloads are malformed errors."""
    result = error("stats", payload)
    assert result.signal == "stats"
    assert result.kind is ParseErrorKind.MALFORMED


@pytest.mark.parametrize(
    ("payload", "retained", "online"),
    [("Online", False, True), ("Offline", True, False), ("online", False, True)],
)
def test_lwt_is_a_notice(payload: str, retained: bool, online: bool) -> None:
    """An LWT payload becomes an online or offline notice."""
    assert parse("LWT", payload, retained=retained) == LwtNotice(online, NOW, retained)


def test_unexpected_lwt_is_an_error() -> None:
    """An unknown LWT payload is an error."""
    assert error("LWT", "maybe").signal == "LWT"


def test_parse_message_matches_parse() -> None:
    """parse_message gives the same result as parse for the same topic and payload."""
    message = MqttMessage(f"{DEFAULT_BASE}/main/Pump_Flow", "12.5", True, NOW)
    assert PARSER.parse_message(message) == parse("main/Pump_Flow", "12.5", retained=True)


def test_stats_with_a_huge_integer_uptime_do_not_raise() -> None:
    """An integer too large for a float gives a Heartbeat without uptime."""
    result = parse("stats", '{"uptime":' + "9" * 310 + "}")
    assert result == Heartbeat(NOW, False)


@pytest.mark.parametrize("suffix", ["main/Compressor_Freq", "main/Pump_Flow", "main/Heat_Delta"])
def test_huge_digit_strings_in_main_topics_are_errors(suffix: str) -> None:
    """A huge digit payload on a numeric topic is a parse error, never an exception."""
    result = error(suffix, "9" * 5000)
    assert result.kind is ParseErrorKind.MALFORMED


def test_recorded_only_names_every_signal_the_controller_never_reads() -> None:
    """Record-only: the catalogued topics outside the control set and the board's own topics."""
    assert not recorded_only("main/Outside_Temp")
    assert not recorded_only("main/Error")
    assert recorded_only("main/Fan1_Motor_Speed")
    assert recorded_only("extra/Heat_Power_Consumption_Extra")
    assert recorded_only("optional/Z1_Water_Pump")
    assert recorded_only("1wire/28ff641e93acb036")
    assert recorded_only("1wire/28ff641e93acb036/alias")
    assert recorded_only("s0/Watt/1")
    assert recorded_only("opentherm/read/roomTemp")
    assert not recorded_only("ha/sensor.room")
    assert not recorded_only("mqtt/garden/temp")
    assert not recorded_only("heishamon/uptime_s")
    assert all(not recorded_only(signal) for signal in CONTROL_SIGNALS)
    assert all(recorded_only(signal) for signal in set(CATALOGUE) - CONTROL_SIGNALS)
