from __future__ import annotations

import pytest

from custom_components.comfort_assistant.psychrometrics import (
    calculate_absolute_humidity,
    calculate_dew_point,
    calculate_delta_absolute_humidity,
    calculate_vapor_pressure,
)


@pytest.mark.parametrize(
    "temp, humidity, expected",
    [
        (20.0, 50.0, 8.64),
        (22.5, 60.0, 11.98),
        (-55.0, 50.0, 0.0),
        (20.0, 0.0, 0.0),
        (20.0, -10.0, 0.0),
    ],
)
def test_calculate_absolute_humidity(temp: float, humidity: float, expected: float):
    """Test absolute humidity calculation with various inputs."""
    assert calculate_absolute_humidity(temp, humidity) == expected


@pytest.mark.parametrize(
    "temp, humidity, expected",
    [
        (20.0, 50.0, 9.25),
        (22.5, 60.0, 14.34),
        (20.0, 0.0, 20.0),
    ],
)
def test_calculate_dew_point(temp: float, humidity: float, expected: float):
    """Test dew point calculation with various inputs."""
    assert calculate_dew_point(temp, humidity) == expected


@pytest.mark.parametrize(
    "int_temp, int_hum, ext_temp, ext_hum, expected",
    [
        (21.0, 60.0, 10.0, 70.0, 4.41),
        (20.0, 50.0, 20.0, 50.0, 0.0),
    ],
)
def test_calculate_delta_absolute_humidity(
    int_temp: float, int_hum: float, ext_temp: float, ext_hum: float, expected: float
):
    """Test delta absolute humidity calculation."""
    res = calculate_delta_absolute_humidity(int_temp, int_hum, ext_temp, ext_hum)
    assert res == expected


@pytest.mark.parametrize(
    "temp, humidity, expected",
    [
        (20.0, 50.0, 1167.47),
        (20.0, 100.0, 2334.94),
        (0.0, 50.0, 305.6),
        (20.0, 0.0, 0.0),
    ],
)
def test_calculate_vapor_pressure(temp: float, humidity: float, expected: float):
    """Test vapor pressure (Pa): Magnus 17.27/237.7, coherent with dew point.

    Saturation at 20 °C is ~2338.8 Pa (pythermalcomfort p_sat, Antoine
    variant); the Magnus variant gives 2334.94 Pa (~0.16% difference).
    """
    assert calculate_vapor_pressure(temp, humidity) == expected


def test_calculate_vapor_pressure_half_saturation():
    """RH 50% yields half the saturation pressure (linear in RH)."""
    sat = calculate_vapor_pressure(20.0, 100.0)
    assert calculate_vapor_pressure(20.0, 50.0) == pytest.approx(sat / 2.0)


def test_calculate_vapor_pressure_coherent_with_dew_point():
    """Vapor pressure at the dew point (RH 100%) matches the original value."""
    for temp, rh in ((22.0, 50.0), (25.0, 60.0)):
        dew = calculate_dew_point(temp, rh)
        assert calculate_vapor_pressure(dew, 100.0) == pytest.approx(
            calculate_vapor_pressure(temp, rh), rel=1e-3
        )
