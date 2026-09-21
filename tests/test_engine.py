from __future__ import annotations

from datetime import timedelta
import pytest

from custom_components.comfort.engine import (
    evaluate_temperature_status,
    evaluate_humidity_status,
    evaluate_mold_risk,
    evaluate_ventilation_advice,
    evaluate_suggested_action,
    evaluate_area_alerts,
    evaluate_area_advice,
    Level,
    MoldRisk,
    Ventilation,
    WindowState,
    WindowAdvice,
    AreaAdvice,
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
    "temp, humidity, ext_temp, ext_hum, expected_action",
    [
        # Priority 1: Critical Mold Risk (humidity > 75)
        (20.0, 78.0, 15.0, 50.0, "dehumidify_or_heat"),
        # Priority 2: Critical Temperature (temp < 16 or temp > 28)
        (14.0, 50.0, None, None, "heating"),
        (30.0, 50.0, None, None, "cooling"),
        # Priority 3: Ventilation Advice (abs_int > abs_ext + tol and humidity > 60)
        (22.0, 65.0, 10.0, 40.0, "ventilate"),
        # Priority 4: Optimal Comfort (18 <= temp <= 26, 40 <= humidity <= 60)
        (21.0, 50.0, 21.0, 50.0, "none"),
        # Priority 5: Minor / Standby monitoring (e.g. 21C and 35% humidity - dry but not critical)
        (21.0, 35.0, 21.0, 50.0, "monitor"),
    ],
)
def test_evaluate_suggested_action_hierarchy(
    temp: float,
    humidity: float | None,
    ext_temp: float | None,
    ext_hum: float | None,
    expected_action: str,
):
    """Test comprehensive decision model priority hierarchy from docs/decision_model.md."""
    action = evaluate_suggested_action(temp, humidity, ext_temp, ext_hum)
    assert action == expected_action


def test_evaluate_area_alerts():
    """Test evaluate_area_alerts logic, count, missing inputs, and hysteresis."""
    # Optimal comfort -> 0 alerts
    alerts = evaluate_area_alerts(21.0, 50.0, 21.0, 50.0)
    assert alerts.temperature == Level.OK
    assert alerts.humidity == Level.OK
    assert alerts.mold_risk == MoldRisk.OK
    assert alerts.ventilation == Ventilation.OK
    assert alerts.count == 0

    # Cold, dry -> 2 alerts
    alerts = evaluate_area_alerts(15.0, 30.0, 10.0, 80.0)
    assert alerts.temperature == Level.LOW
    assert alerts.humidity == Level.LOW
    assert alerts.mold_risk == MoldRisk.OK
    assert alerts.count == 2

    # Mold high risk (hum > 75)
    alerts = evaluate_area_alerts(22.0, 80.0, 15.0, 50.0)
    assert alerts.mold_risk == MoldRisk.HIGH
    assert alerts.ventilation == Ventilation.REQUIRED
    assert alerts.count == 3

    # Missing inputs -> unknown, not counted
    alerts = evaluate_area_alerts(None, None, None, None)
    assert alerts.temperature == Level.UNKNOWN
    assert alerts.humidity == Level.UNKNOWN
    assert alerts.mold_risk == MoldRisk.UNKNOWN
    assert alerts.ventilation == Ventilation.UNKNOWN
    assert alerts.count == 0

    # Mold risk hysteresis testing
    a1 = evaluate_area_alerts(22.0, 73.0)
    assert a1.mold_risk == MoldRisk.MEDIUM

    a2 = evaluate_area_alerts(
        22.0, 74.5, previous_mold_risk=MoldRisk.HIGH, mold_hysteresis=1.0
    )
    assert a2.mold_risk == MoldRisk.HIGH

    a3 = evaluate_area_alerts(
        22.0, 73.5, previous_mold_risk=MoldRisk.HIGH, mold_hysteresis=1.0
    )
    assert a3.mold_risk == MoldRisk.MEDIUM

    # Immutability check
    import pytest

    with pytest.raises(AttributeError):
        alerts.temperature = Level.HIGH  # type: ignore


def test_evaluate_area_advice():
    """Test evaluate_area_advice matrix, durations, thresholds, and immutability."""
    max_dur = timedelta(minutes=30)

    # 1. Ventilation recommended/required + closed -> open
    adv = evaluate_area_advice(Ventilation.RECOMMENDED, WindowState.CLOSED, None, max_dur)
    assert adv.window_advice == WindowAdvice.OPEN
    assert adv.count == 1

    adv = evaluate_area_advice(Ventilation.REQUIRED, WindowState.CLOSED, None, max_dur)
    assert adv.window_advice == WindowAdvice.OPEN
    assert adv.count == 1

    # 2. Ventilation recommended/required + open + duration -> ok
    adv = evaluate_area_advice(Ventilation.RECOMMENDED, WindowState.OPEN, timedelta(minutes=10), max_dur)
    assert adv.window_advice == WindowAdvice.OK
    assert adv.count == 0

    # 3. Ventilation OK + open + duration <= threshold -> ok
    adv = evaluate_area_advice(Ventilation.OK, WindowState.OPEN, timedelta(minutes=20), max_dur)
    assert adv.window_advice == WindowAdvice.OK
    assert adv.count == 0

    # Exact threshold duration -> ok (inclusive/exclusive rule: > max is close, == max is ok)
    adv = evaluate_area_advice(Ventilation.OK, WindowState.OPEN, timedelta(minutes=30), max_dur)
    assert adv.window_advice == WindowAdvice.OK
    assert adv.count == 0

    # 4. Ventilation OK + open + duration > threshold -> close
    adv = evaluate_area_advice(Ventilation.OK, WindowState.OPEN, timedelta(minutes=31), max_dur)
    assert adv.window_advice == WindowAdvice.CLOSE
    assert adv.count == 1

    # 5. Ventilation OK + closed -> ok
    adv = evaluate_area_advice(Ventilation.OK, WindowState.CLOSED, None, max_dur)
    assert adv.window_advice == WindowAdvice.OK
    assert adv.count == 0

    # 6. Unknown inputs -> unknown
    adv = evaluate_area_advice(Ventilation.UNKNOWN, WindowState.OPEN, timedelta(minutes=10), max_dur)
    assert adv.window_advice == WindowAdvice.UNKNOWN
    assert adv.count == 0

    adv = evaluate_area_advice(Ventilation.OK, WindowState.UNKNOWN, None, max_dur)
    assert adv.window_advice == WindowAdvice.UNKNOWN
    assert adv.count == 0

    # 7. Window open but duration is None -> unknown
    adv = evaluate_area_advice(Ventilation.OK, WindowState.OPEN, None, max_dur)
    assert adv.window_advice == WindowAdvice.UNKNOWN
    assert adv.count == 0

    # Immutability check
    with pytest.raises(AttributeError):
        adv.window_advice = WindowAdvice.CLOSE  # type: ignore

