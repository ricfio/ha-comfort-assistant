from __future__ import annotations

from datetime import datetime, timezone, timedelta
import pytest

from custom_components.comfort_assistant.engine import (
    evaluate_temperature_status,
    evaluate_humidity_status,
    evaluate_mold_risk,
    evaluate_ventilation_advice,
    evaluate_suggested_action,
    evaluate_alerts,
    evaluate_advice,
    AreaSnapshot,
    EngineConfig,
    OutdoorConditions,
    SafetyResult,
    Level,
    MoldRisk,
    Ventilation,
    VentilationAdvice,
    WindowState,
    WindowAdvice,
    HeatingAdvice,
    CoolingAdvice,
    DehumidificationAdvice,
    HeatingState,
    CoolingState,
    DehumidificationState,
)

NOW = datetime(2026, 9, 30, 12, 0, 0, tzinfo=timezone.utc)
CONFIG = EngineConfig()


def _safety(mold_risk: MoldRisk) -> SafetyResult:
    """SafetyResult with a fixed mold risk (mold comes from the integral, D4)."""
    return SafetyResult(
        mold_risk=mold_risk,
        mold_exposure=0.0,
        condensation_margin=None,
        applied_cap=None,
    )


@pytest.mark.parametrize(
    "temp, min_c, max_c, expected",
    [
        (15.0, 18.0, 26.0, "cold"),
        (22.0, 18.0, 26.0, "comfortable"),
        (28.0, 18.0, 26.0, "hot"),
    ],
)
def test_evaluate_temperature_status(
    temp: float, min_c: float, max_c: float, expected: str
):
    """Test temperature status evaluation."""
    assert evaluate_temperature_status(temp, min_c, max_c) == expected


@pytest.mark.parametrize(
    "humidity, min_c, max_c, expected",
    [
        (30.0, 40.0, 60.0, "dry"),
        (50.0, 40.0, 60.0, "comfortable"),
        (65.0, 40.0, 60.0, "humid"),
    ],
)
def test_evaluate_humidity_status(
    humidity: float, min_c: float, max_c: float, expected: str
):
    """Test humidity status evaluation."""
    assert evaluate_humidity_status(humidity, min_c, max_c) == expected


@pytest.mark.parametrize(
    "humidity, med, high, expected",
    [
        (50.0, 70.0, 75.0, "low"),
        (72.0, 70.0, 75.0, "medium"),
        (80.0, 70.0, 75.0, "high"),
    ],
)
def test_evaluate_mold_risk(humidity: float, med: float, high: float, expected: str):
    """Test mold risk evaluation."""
    assert evaluate_mold_risk(humidity, med, high) == expected


@pytest.mark.parametrize(
    "int_t, int_h, ext_t, ext_h, tol, expected",
    [
        (22.0, 70.0, 10.0, 50.0, 1.5, "ventilate"),
        (20.0, 50.0, 25.0, 80.0, 1.5, "avoid"),
        (20.0, 50.0, 20.0, 50.0, 1.5, "neutral"),
        (20.0, 50.0, None, None, 1.5, "unknown"),
    ],
)
def test_evaluate_ventilation_advice(
    int_t: float,
    int_h: float,
    ext_t: float | None,
    ext_h: float | None,
    tol: float,
    expected: str,
):
    """Test ventilation advice evaluation."""
    assert evaluate_ventilation_advice(int_t, int_h, ext_t, ext_h, tol) == expected


@pytest.mark.parametrize(
    "temp, humidity, ext_temp, ext_hum, mold_risk, expected_action",
    [
        # Priority 1: Critical Mold Risk (humidity > 75 or mold_risk high)
        (20.0, 78.0, 15.0, 50.0, MoldRisk.HIGH, "dehumidify_or_heat"),
        # Priority 2: Critical Temperature (temp < 16 or temp > 28)
        (14.0, 50.0, None, None, MoldRisk.LOW, "heating"),
        (30.0, 50.0, None, None, MoldRisk.LOW, "cooling"),
        # Priority 3: Ventilation Advice (abs_int > abs_ext + tol and humidity > 60)
        (22.0, 65.0, 10.0, 40.0, MoldRisk.LOW, "ventilate"),
        # Priority 4: Optimal Comfort (18 <= temp <= 26, 40 <= humidity <= 60)
        (21.0, 50.0, 21.0, 50.0, MoldRisk.LOW, "none"),
        # Priority 5: Minor / Standby monitoring (e.g. 21C and 35% humidity - dry but not critical)
        (21.0, 35.0, 21.0, 50.0, MoldRisk.LOW, "monitor"),
    ],
)
def test_evaluate_suggested_action_hierarchy(
    temp: float,
    humidity: float | None,
    ext_temp: float | None,
    ext_hum: float | None,
    mold_risk: MoldRisk,
    expected_action: str,
):
    """Test comprehensive decision model priority hierarchy from docs/decision_model.md."""
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=temp,
        humidity=humidity,
        outdoor=OutdoorConditions(temperature=ext_temp, humidity=ext_hum),
    )
    safety = _safety(mold_risk)
    alerts = evaluate_alerts(snapshot, CONFIG, safety)
    advice = evaluate_advice(snapshot, CONFIG, safety.mold_risk, alerts.ventilation)
    action = evaluate_suggested_action(snapshot, CONFIG, safety, advice)
    assert action == expected_action


def test_evaluate_area_alerts():
    """Test evaluate_alerts logic, count, missing inputs, and mold risk integration."""
    # Optimal comfort -> 0 alerts
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=21.0,
        humidity=50.0,
        outdoor=OutdoorConditions(21.0, 50.0),
    )
    safety = _safety(MoldRisk.LOW)
    alerts = evaluate_alerts(snapshot, CONFIG, safety)
    assert alerts.temperature == Level.OK
    assert alerts.humidity == Level.OK
    assert alerts.mold_risk == MoldRisk.LOW
    assert alerts.ventilation == Ventilation.OK
    assert alerts.count == 0

    # Cold, dry -> 2 alerts
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=15.0,
        humidity=30.0,
        outdoor=OutdoorConditions(10.0, 80.0),
    )
    safety = _safety(MoldRisk.LOW)
    alerts = evaluate_alerts(snapshot, CONFIG, safety)
    assert alerts.temperature == Level.LOW
    assert alerts.humidity == Level.LOW
    assert alerts.mold_risk == MoldRisk.LOW
    assert alerts.count == 2

    # Mold high risk
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=22.0,
        humidity=80.0,
        outdoor=OutdoorConditions(15.0, 50.0),
    )
    safety = _safety(MoldRisk.HIGH)
    alerts = evaluate_alerts(snapshot, CONFIG, safety)
    assert alerts.mold_risk == MoldRisk.HIGH
    assert alerts.ventilation == Ventilation.REQUIRED
    assert alerts.count == 3

    # Missing inputs -> unknown, not counted
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=None,
        humidity=None,
        outdoor=OutdoorConditions(None, None),
    )
    safety = _safety(MoldRisk.UNKNOWN)
    alerts = evaluate_alerts(snapshot, CONFIG, safety)
    assert alerts.temperature == Level.UNKNOWN
    assert alerts.humidity == Level.UNKNOWN
    assert alerts.mold_risk == MoldRisk.UNKNOWN
    assert alerts.ventilation == Ventilation.UNKNOWN
    assert alerts.count == 0

    # Mold risk levels (Medium / High)
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=22.0,
        humidity=73.0,
        outdoor=OutdoorConditions(22.0, 50.0),
    )
    alerts = evaluate_alerts(snapshot, CONFIG, _safety(MoldRisk.MEDIUM))
    assert alerts.mold_risk == MoldRisk.MEDIUM

    alerts = evaluate_alerts(snapshot, CONFIG, _safety(MoldRisk.HIGH))
    assert alerts.mold_risk == MoldRisk.HIGH

    # Immutability check
    with pytest.raises(AttributeError):
        alerts.temperature = Level.HIGH  # type: ignore


def test_evaluate_area_advice():
    """Test evaluate_advice matrix, durations, thresholds, heating, cooling, dehumidification, and immutability."""
    # 1. Ventilation recommended/required + closed -> open
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=21.0,
        humidity=50.0,
        window_state=WindowState.CLOSED,
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.LOW, Ventilation.RECOMMENDED)
    assert adv.window_advice == WindowAdvice.OPEN
    assert adv.heating == HeatingAdvice.OK
    assert adv.cooling == CoolingAdvice.OK
    assert adv.dehumidification == DehumidificationAdvice.OK
    assert adv.count == 1
    assert adv.action == "open_window"

    # 2. Heating advice test (temp < 18)
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=15.0,
        humidity=50.0,
        window_state=WindowState.CLOSED,
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.LOW, Ventilation.OK)
    assert adv.heating == HeatingAdvice.HEATING
    assert adv.count == 1
    assert adv.action == "heat"

    # 3. Cooling advice test (temp > 26)
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=28.0,
        humidity=50.0,
        window_state=WindowState.CLOSED,
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.LOW, Ventilation.OK)
    assert adv.cooling == CoolingAdvice.COOLING
    assert adv.count == 1
    assert adv.action == "cool"

    # 4. Dehumidification advice test (humidity > 60)
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=21.0,
        humidity=70.0,
        window_state=WindowState.CLOSED,
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.LOW, Ventilation.OK)
    assert adv.dehumidification == DehumidificationAdvice.DEHUMIDIFICATION
    assert adv.count == 1
    assert adv.action == "dehumidify"

    # 5. Heating state ON when temp < 18 -> heating advice OK
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=15.0,
        humidity=50.0,
        window_state=WindowState.CLOSED,
        heating=HeatingState.ON,
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.LOW, Ventilation.OK)
    assert adv.heating == HeatingAdvice.OK
    assert adv.count == 0

    # 6. Cooling state ON when temp > 26 -> cooling advice OK
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=28.0,
        humidity=50.0,
        window_state=WindowState.CLOSED,
        cooling=CoolingState.ON,
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.LOW, Ventilation.OK)
    assert adv.cooling == CoolingAdvice.OK
    assert adv.count == 0

    # 7. Dehumidification state ON when humidity > 60 -> dehumidification advice OK
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=21.0,
        humidity=70.0,
        window_state=WindowState.CLOSED,
        dehumidification=DehumidificationState.ON,
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.LOW, Ventilation.OK)
    assert adv.dehumidification == DehumidificationAdvice.OK
    assert adv.count == 0

    # 8. Ventilation OK + open + duration > threshold -> close
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=21.0,
        humidity=50.0,
        window_state=WindowState.OPEN,
        window_open_for=timedelta(minutes=31),
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.LOW, Ventilation.OK)
    assert adv.window_advice == WindowAdvice.CLOSE
    assert adv.count == 1
    assert adv.action == "close_window"

    # Immutability check
    with pytest.raises(AttributeError):
        adv.window_advice = WindowAdvice.CLOSE  # type: ignore

    # 9. Partial data: temperature known, humidity missing -> advice from temperature only
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=21.5,
        humidity=None,
        outdoor=OutdoorConditions(10.0, 70.0),
    )
    safety = _safety(MoldRisk.UNKNOWN)
    alerts = evaluate_alerts(snapshot, CONFIG, safety)
    adv = evaluate_advice(snapshot, CONFIG, alerts.mold_risk, alerts.ventilation)
    assert adv.heating == HeatingAdvice.OK
    assert adv.cooling == CoolingAdvice.OK
    assert adv.dehumidification == DehumidificationAdvice.UNKNOWN
    assert adv.window_advice == WindowAdvice.OK
    assert adv.action == "none"

    # 10. No environmental data at all (no temp, no humidity) -> unknown
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=None,
        humidity=None,
        window_state=WindowState.UNKNOWN,
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.UNKNOWN, Ventilation.UNKNOWN)
    assert adv.action == "unknown"

    # 11. Temperature only, out of range -> heat/cool advice still given
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=15.0,
        humidity=None,
        window_state=WindowState.CLOSED,
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.UNKNOWN, Ventilation.UNKNOWN)
    assert adv.heating == HeatingAdvice.HEATING
    assert adv.action == "heat"

    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=28.0,
        humidity=None,
        window_state=WindowState.CLOSED,
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.UNKNOWN, Ventilation.UNKNOWN)
    assert adv.cooling == CoolingAdvice.COOLING
    assert adv.action == "cool"

    # 12. Humidity only (temp missing), in range -> no dehumidification needed
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=None,
        humidity=50.0,
        window_state=WindowState.UNKNOWN,
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.LOW, Ventilation.UNKNOWN)
    assert adv.dehumidification == DehumidificationAdvice.OK
    assert adv.action == "none"

    # 13. Ventilation unknown, window open beyond max duration -> close advice still given
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=21.5,
        humidity=None,
        window_state=WindowState.OPEN,
        window_open_for=timedelta(minutes=31),
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.UNKNOWN, Ventilation.UNKNOWN)
    assert adv.window_advice == WindowAdvice.CLOSE
    assert adv.ventilation == VentilationAdvice.UNKNOWN
    assert adv.action == "close_window"

    # 14. Ventilation unknown, window recently opened -> ok
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=21.5,
        humidity=None,
        window_state=WindowState.OPEN,
        window_open_for=timedelta(minutes=5),
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.UNKNOWN, Ventilation.UNKNOWN)
    assert adv.window_advice == WindowAdvice.OK
    assert adv.action == "none"

    # 15. Ventilation unknown, window closed -> ok
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=21.5,
        humidity=None,
        window_state=WindowState.CLOSED,
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.UNKNOWN, Ventilation.UNKNOWN)
    assert adv.window_advice == WindowAdvice.OK
    assert adv.action == "none"

    # 16. Ventilation unknown, window open without duration -> unknown
    snapshot = AreaSnapshot(
        measured_at=NOW,
        temperature=21.5,
        humidity=None,
        window_state=WindowState.OPEN,
        window_open_for=None,
    )
    adv = evaluate_advice(snapshot, CONFIG, MoldRisk.UNKNOWN, Ventilation.UNKNOWN)
    assert adv.window_advice == WindowAdvice.UNKNOWN
    assert adv.action == "none"
