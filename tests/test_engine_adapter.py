from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from custom_components.comfort_assistant.engine.adapter import (
    build_config,
    build_snapshot,
    elapsed_since,
    parse_bool,
    parse_float,
    parse_window_state,
)
from custom_components.comfort_assistant.engine.types import (
    EngineConfig,
    ExpectedInputs,
    HeatingState,
    CoolingState,
    DehumidificationState,
    OutdoorConditions,
    WindowState,
)


class TestParseFloat:
    """Test parse_float function."""

    @pytest.mark.parametrize(
        "value, expected",
        [
            (None, None),
            (22.5, 22.5),
            (22, 22.0),
            ("22.5", 22.5),
            ("22", 22.0),
            ("unknown", None),
            ("unavailable", None),
            ("", None),
            ("garbage", None),
            (True, 1.0),
            (False, 0.0),
        ],
    )
    def test_parse_float(self, value, expected):
        assert parse_float(value) == expected


class TestParseBool:
    """Test parse_bool function."""

    @pytest.mark.parametrize(
        "value, expected",
        [
            (None, None),
            (True, True),
            (False, False),
            (1, True),
            (0, False),
            ("on", True),
            ("ON", True),
            ("true", True),
            ("TRUE", True),
            ("1", True),
            ("off", False),
            ("OFF", False),
            ("false", False),
            ("FALSE", False),
            ("0", False),
            ("unknown", None),
            ("garbage", None),
        ],
    )
    def test_parse_bool(self, value, expected):
        assert parse_bool(value) == expected


class TestParseWindowState:
    """Test parse_window_state function."""

    @pytest.mark.parametrize(
        "value, expected",
        [
            (None, WindowState.UNKNOWN),
            (WindowState.OPEN, WindowState.OPEN),
            (WindowState.CLOSED, WindowState.CLOSED),
            ("on", WindowState.OPEN),
            ("ON", WindowState.OPEN),
            ("open", WindowState.OPEN),
            ("true", WindowState.OPEN),
            ("1", WindowState.OPEN),
            ("off", WindowState.CLOSED),
            ("closed", WindowState.CLOSED),
            ("false", WindowState.CLOSED),
            ("0", WindowState.CLOSED),
            ("unknown", WindowState.UNKNOWN),
            ("garbage", WindowState.UNKNOWN),
        ],
    )
    def test_parse_window_state(self, value, expected):
        assert parse_window_state(value) == expected


class TestElapsedSince:
    """Test elapsed_since function."""

    def test_none_moment(self):
        now = datetime.now(timezone.utc)
        assert elapsed_since(None, now) is None

    def test_positive_delta(self):
        now = datetime.now(timezone.utc)
        moment = now - timedelta(minutes=10)
        delta = elapsed_since(moment, now)
        assert delta is not None
        assert abs(delta.total_seconds() - 600) < 1


class TestBuildSnapshot:
    """Test build_snapshot function."""

    def test_minimal_snapshot(self):
        now = datetime.now(timezone.utc)
        snapshot = build_snapshot(
            measured_at=now,
            temperature_raw=None,
            humidity_raw=None,
            co2_raw=None,
            window_raw=None,
            window_last_changed=None,
            heating_raw=None,
            cooling_raw=None,
            dehumidification_raw=None,
            presence_raw=None,
            outdoor=OutdoorConditions(),
        )
        assert snapshot.measured_at == now
        assert snapshot.temperature is None
        assert snapshot.humidity is None
        assert snapshot.co2_ppm is None
        assert snapshot.window_state == WindowState.UNKNOWN
        assert snapshot.window_open_for is None
        assert snapshot.heating == HeatingState.UNKNOWN
        assert snapshot.cooling == CoolingState.UNKNOWN
        assert snapshot.dehumidification == DehumidificationState.UNKNOWN
        assert snapshot.presence is None

    def test_full_snapshot(self):
        now = datetime.now(timezone.utc)
        window_changed = now - timedelta(minutes=15)
        outdoor = OutdoorConditions(temperature=10.0, humidity=50.0)

        snapshot = build_snapshot(
            measured_at=now,
            temperature_raw=22.0,
            humidity_raw=55.0,
            co2_raw=800.0,
            window_raw="open",
            window_last_changed=window_changed,
            heating_raw="on",
            cooling_raw="off",
            dehumidification_raw="off",
            presence_raw=True,
            outdoor=outdoor,
        )
        assert snapshot.temperature == 22.0
        assert snapshot.humidity == 55.0
        assert snapshot.co2_ppm == 800.0
        assert snapshot.window_state == WindowState.OPEN
        assert snapshot.window_open_for is not None
        assert abs(snapshot.window_open_for.total_seconds() - 900) < 1
        assert snapshot.heating == HeatingState.ON
        assert snapshot.cooling == CoolingState.OFF
        assert snapshot.dehumidification == DehumidificationState.OFF
        assert snapshot.presence is True
        assert snapshot.outdoor.temperature == 10.0
        assert snapshot.outdoor.humidity == 50.0

    def test_window_open_for_only_when_open(self):
        now = datetime.now(timezone.utc)
        window_changed = now - timedelta(minutes=15)

        # Window closed - no duration
        snapshot = build_snapshot(
            measured_at=now,
            temperature_raw=None,
            humidity_raw=None,
            co2_raw=None,
            window_raw="closed",
            window_last_changed=window_changed,
            heating_raw=None,
            cooling_raw=None,
            dehumidification_raw=None,
            presence_raw=None,
            outdoor=OutdoorConditions(),
        )
        assert snapshot.window_state == WindowState.CLOSED
        assert snapshot.window_open_for is None

        # Window unknown - no duration
        snapshot = build_snapshot(
            measured_at=now,
            temperature_raw=None,
            humidity_raw=None,
            co2_raw=None,
            window_raw="unknown",
            window_last_changed=window_changed,
            heating_raw=None,
            cooling_raw=None,
            dehumidification_raw=None,
            presence_raw=None,
            outdoor=OutdoorConditions(),
        )
        assert snapshot.window_state == WindowState.UNKNOWN
        assert snapshot.window_open_for is None


class TestBuildConfig:
    """Test build_config function."""

    def test_defaults_used_when_no_thresholds(self):
        config = build_config(
            raw_thresholds={},
            raw_overrides=None,
            area_id="living_room",
            expected=ExpectedInputs(),
        )
        assert isinstance(config, EngineConfig)
        assert config.met == 1.0
        assert config.clo == 0.75
        assert config.min_comfortable_temp == 18.0

    def test_global_thresholds_applied(self):
        config = build_config(
            raw_thresholds={
                "temperature": {"min_comfortable": 19.0, "max_comfortable": 25.0},
                "humidity": {"min_comfortable": 45.0, "max_comfortable": 55.0},
            },
            raw_overrides=None,
            area_id="living_room",
            expected=ExpectedInputs(),
        )
        assert config.min_comfortable_temp == 19.0
        assert config.max_comfortable_temp == 25.0
        assert config.min_comfortable_hum == 45.0
        assert config.max_comfortable_hum == 55.0

    def test_area_override_takes_precedence(self):
        config = build_config(
            raw_thresholds={
                "temperature": {"min_comfortable": 19.0},
                "humidity": {"max_comfortable": 55.0},
            },
            raw_overrides={
                "living_room": {
                    "temperature": {"min_comfortable": 20.0},
                    "humidity": {"max_comfortable": 50.0},
                }
            },
            area_id="living_room",
            expected=ExpectedInputs(),
        )
        # Override wins
        assert config.min_comfortable_temp == 20.0
        assert config.max_comfortable_hum == 50.0
        # Global still applies where no override
        assert config.max_comfortable_temp == 26.0  # default
        assert config.min_comfortable_hum == 40.0  # default

    def test_seconds_to_timedelta_for_max_open_duration(self):
        config = build_config(
            raw_thresholds={"window": {"max_open_duration": 3600}},
            raw_overrides=None,
            area_id="living_room",
            expected=ExpectedInputs(),
        )
        assert config.max_open_duration == timedelta(seconds=3600)
        assert config.max_open_duration == timedelta(minutes=60)

    def test_expected_inputs_passed_through(self):
        expected = ExpectedInputs(
            temperature=True, humidity=True, co2=True, outdoor=False
        )
        config = build_config(
            raw_thresholds={},
            raw_overrides=None,
            area_id="living_room",
            expected=expected,
        )
        assert config.expected.temperature is True
        assert config.expected.humidity is True
        assert config.expected.co2 is True
        assert config.expected.outdoor is False
