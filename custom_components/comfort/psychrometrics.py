from __future__ import annotations

import math


def calculate_absolute_humidity(temp: float, humidity: float) -> float:
    """Calculate absolute humidity (g/m³) from temperature (°C) and relative humidity (%)."""
    if temp <= -50 or humidity <= 0:
        return 0.0
    val = (6.112 * math.exp((17.67 * temp) / (temp + 243.5)) * humidity * 2.1674) / (
        273.15 + temp
    )
    return round(val, 2)


def calculate_dew_point(temp: float, humidity: float) -> float:
    """Calculate dew point temperature (°C)."""
    if humidity <= 0:
        return temp
    a = 17.27
    b = 237.7
    alpha = ((a * temp) / (b + temp)) + math.log(humidity / 100.0)
    val = (b * alpha) / (a - alpha)
    return round(val, 2)


def calculate_vapor_pressure(temp: float, humidity: float) -> float:
    """Calculate water vapor pressure (Pa), Magnus formula (17.27/237.7)."""
    if humidity <= 0:
        return 0.0
    es_hpa = 6.112 * math.exp((17.27 * temp) / (237.7 + temp))
    return round((humidity / 100.0) * es_hpa * 100.0, 2)


def calculate_delta_absolute_humidity(
    int_temp: float, int_hum: float, ext_temp: float, ext_hum: float
) -> float:
    """Calculate difference in absolute humidity between interior and exterior (g/m³)."""
    abs_int = calculate_absolute_humidity(int_temp, int_hum)
    abs_ext = calculate_absolute_humidity(ext_temp, ext_hum)
    return round(abs_int - abs_ext, 2)
