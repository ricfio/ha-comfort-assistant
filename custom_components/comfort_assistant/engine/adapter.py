from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

from .types import (
    AreaSnapshot,
    EngineConfig,
    ExpectedInputs,
    HeatingState,
    CoolingState,
    DehumidificationState,
    OutdoorConditions,
    WindowState,
)


def parse_float(value: Any) -> float | None:
    """Parse a float from various HA state representations.

    Returns None for None, "unknown", "unavailable", or non-numeric strings.
    """
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("unknown", "unavailable", ""):
            return None
        try:
            return float(lowered)
        except ValueError:
            return None
    return None


def parse_bool(value: Any) -> bool | None:
    """Parse a boolean from various HA state representations.

    Returns True for "on"/"true"/"1", False for "off"/"false"/"0",
    None otherwise.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("on", "true", "1"):
            return True
        if lowered in ("off", "false", "0"):
            return False
    return None


def parse_hvac_mode(value: Any, expected_mode: str) -> bool | None:
    """Match a climate entity state to a supported HVAC mode.

    Known climate modes that do not match the requested mode are inactive;
    unknown and unavailable states remain unknown.
    """
    if not isinstance(value, str):
        return None
    mode = value.strip().lower()
    if mode in ("unknown", "unavailable", ""):
        return None
    if mode not in {"off", "heat", "cool", "auto", "dry", "fan_only"}:
        return None
    return mode == expected_mode


def parse_hvac_sensor_state(
    entity_id: str,
    value: Any,
    expected_mode: str,
    hvac_action: Any = None,
) -> bool | None:
    """Read an on/off sensor or a climate entity's active HVAC behavior."""
    if entity_id.startswith("climate."):
        if isinstance(hvac_action, str) and hvac_action.strip().lower() not in (
            "",
            "unknown",
            "unavailable",
        ):
            action = hvac_action.strip().lower()
            expected_action = {
                "heat": "heating",
                "cool": "cooling",
                "dry": "drying",
            }.get(expected_mode)
            return action == expected_action
        return parse_hvac_mode(value, expected_mode)
    if isinstance(value, str):
        return value in ("on", "true", "1")
    return False


def parse_window_state(value: Any) -> WindowState:
    """Parse a WindowState from various HA state representations.

    Returns OPEN for "on"/"open"/"true"/"1", CLOSED for
    "off"/"closed"/"false"/"0", UNKNOWN otherwise.
    """
    if value is None:
        return WindowState.UNKNOWN
    if isinstance(value, WindowState):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("on", "open", "true", "1"):
            return WindowState.OPEN
        if lowered in ("off", "closed", "false", "0"):
            return WindowState.CLOSED
    return WindowState.UNKNOWN


def elapsed_since(moment: datetime | None, now: datetime) -> timedelta | None:
    """Calculate elapsed time since moment, or None if moment is None."""
    if moment is None:
        return None
    return now - moment


def build_snapshot(
    measured_at: datetime,
    temperature_raw: Any,
    humidity_raw: Any,
    co2_raw: Any,
    window_raw: Any,
    window_last_changed: datetime | None,
    heating_raw: Any,
    cooling_raw: Any,
    dehumidification_raw: Any,
    presence_raw: Any,
    outdoor: OutdoorConditions,
) -> AreaSnapshot:
    """Build an AreaSnapshot from raw HA state values."""
    temperature = parse_float(temperature_raw)
    humidity = parse_float(humidity_raw)
    co2_ppm = parse_float(co2_raw)
    window_state = parse_window_state(window_raw)
    # Duration only meaningful while the window is OPEN.
    window_open_for = (
        elapsed_since(window_last_changed, measured_at)
        if window_state == WindowState.OPEN
        else None
    )

    heating_bool = parse_bool(heating_raw)
    cooling_bool = parse_bool(cooling_raw)
    dehumidification_bool = parse_bool(dehumidification_raw)

    return AreaSnapshot(
        measured_at=measured_at,
        temperature=temperature,
        humidity=humidity,
        co2_ppm=co2_ppm,
        window_state=window_state,
        window_open_for=window_open_for,
        heating=(
            HeatingState.ON
            if heating_bool is True
            else HeatingState.OFF
            if heating_bool is False
            else HeatingState.UNKNOWN
        ),
        cooling=(
            CoolingState.ON
            if cooling_bool is True
            else CoolingState.OFF
            if cooling_bool is False
            else CoolingState.UNKNOWN
        ),
        dehumidification=(
            DehumidificationState.ON
            if dehumidification_bool is True
            else DehumidificationState.OFF
            if dehumidification_bool is False
            else DehumidificationState.UNKNOWN
        ),
        presence=parse_bool(presence_raw),
        outdoor=outdoor,
    )


def _section(base: dict[str, Any], *keys: str) -> dict[str, Any]:
    """Return the nested dict at *keys, or an empty dict."""
    current: Any = base
    for key in keys:
        if not isinstance(current, dict):
            return {}
        value = current.get(key)
        if not isinstance(value, dict):
            return {}
        current = value
    return current


def build_config(
    raw_thresholds: dict[str, Any],
    raw_overrides: dict[str, Any] | None,
    area_id: str,
    expected: ExpectedInputs,
) -> EngineConfig:
    """Build EngineConfig from raw thresholds and per-area overrides.

    Precedence: engine defaults < global thresholds (options) < per-area
    overrides. Only the existing options keys map to config fields
    (see the mapping table in the redesign prompt, section 8); everything
    else stays at the engine default.
    """
    # Global thresholds (options) merged with per-area overrides, which win.
    temp_conf = _merge_overridden(
        _section(raw_thresholds, "temperature"),
        _section(raw_overrides or {}, area_id, "temperature"),
    )
    hum_conf = _merge_overridden(
        _section(raw_thresholds, "humidity"),
        _section(raw_overrides or {}, area_id, "humidity"),
    )
    vent_conf = _section(raw_thresholds, "ventilation")
    window_conf = _section(raw_thresholds, "window")

    updates: dict[str, Any] = {}

    # Temperature section
    for raw_key, field in (
        ("min_comfortable", "min_comfortable_temp"),
        ("max_comfortable", "max_comfortable_temp"),
        ("min_critical", "min_critical_temp"),
        ("max_critical", "max_critical_temp"),
    ):
        if raw_key in temp_conf:
            updates[field] = temp_conf[raw_key]

    # Humidity section
    for raw_key, field in (
        ("min_comfortable", "min_comfortable_hum"),
        ("max_comfortable", "max_comfortable_hum"),
        ("mold_medium", "mold_medium"),
        ("mold_high", "mold_high"),
    ):
        if raw_key in hum_conf:
            updates[field] = hum_conf[raw_key]

    # Ventilation section
    for raw_key, field in (
        ("tolerance", "vent_tolerance"),
        ("min_humidity", "vent_min_hum"),
    ):
        if raw_key in vent_conf:
            updates[field] = vent_conf[raw_key]

    # Window section (seconds → timedelta)
    if "max_open_duration" in window_conf:
        updates["max_open_duration"] = timedelta(
            seconds=window_conf["max_open_duration"]
        )

    config = EngineConfig()
    if updates:
        config = replace(config, **updates)
    return replace(config, expected=expected)


def _merge_overridden(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Merge an override dict into a base dict, override winning."""
    return {**base, **override}
