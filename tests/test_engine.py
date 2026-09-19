from __future__ import annotations

import pytest

from custom_components.comfort.engine import (
    evaluate_temperature_status,
    evaluate_humidity_status,
    evaluate_mold_risk,
    evaluate_ventilation_advice,
    evaluate_suggested_action,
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
