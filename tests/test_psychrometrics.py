from __future__ import annotations

import pytest

from custom_components.comfort.psychrometrics import (
    calculate_absolute_humidity,
    calculate_dew_point,
    calculate_delta_absolute_humidity,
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
