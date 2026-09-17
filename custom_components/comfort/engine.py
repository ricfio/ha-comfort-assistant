from __future__ import annotations

from .psychrometrics import calculate_absolute_humidity


def evaluate_ventilation_advice(
    int_temp: float,
    int_hum: float,
    ext_temp: float | None,
    ext_hum: float | None,
    tolerance: float = 1.5,
) -> str:
    """Evaluate ventilation advice based on internal and external absolute humidity."""
    if ext_temp is None or ext_hum is None:
        return "unknown"

    abs_int = calculate_absolute_humidity(int_temp, int_hum)
    abs_ext = calculate_absolute_humidity(ext_temp, ext_hum)

    if abs_int > (abs_ext + tolerance):
        return "ventilate"
    elif abs_ext > (abs_int + tolerance):
        return "avoid"
    else:
        return "neutral"


def evaluate_temperature_status(
    temp: float,
    min_comfortable: float = 18.0,
    max_comfortable: float = 26.0,
) -> str:
    """Evaluate temperature comfort status."""
    if temp < min_comfortable:
        return "cold"
    elif temp > max_comfortable:
        return "hot"
    else:
        return "comfortable"


def evaluate_humidity_status(
    humidity: float,
    min_comfortable: float = 40.0,
    max_comfortable: float = 60.0,
) -> str:
    """Evaluate humidity comfort status."""
    if humidity < min_comfortable:
        return "dry"
    elif humidity > max_comfortable:
        return "humid"
    else:
        return "comfortable"


def evaluate_mold_risk(
    humidity: float,
    mold_medium: float = 70.0,
    mold_high: float = 75.0,
) -> str:
    """Evaluate mold risk based on relative humidity."""
    if humidity > mold_high:
        return "high"
    elif humidity > mold_medium:
        return "medium"
    else:
        return "low"


def evaluate_suggested_action(
    temp: float,
    humidity: float | None = None,
    ext_temp: float | None = None,
    ext_hum: float | None = None,
    thresholds: dict | None = None,
) -> str:
    """Evaluate prioritized suggested action."""
    thresholds = thresholds or {}
    temp_conf = thresholds.get("temperature", {})
    hum_conf = thresholds.get("humidity", {})
    vent_conf = thresholds.get("ventilation", {})

    min_comp_temp = temp_conf.get("min_comfortable", 18.0)
    max_comp_temp = temp_conf.get("max_comfortable", 26.0)
    min_crit_temp = temp_conf.get("min_critical", 16.0)
    max_crit_temp = temp_conf.get("max_critical", 28.0)

    min_comp_hum = hum_conf.get("min_comfortable", 40.0)
    max_comp_hum = hum_conf.get("max_comfortable", 60.0)
    mold_hi = hum_conf.get("mold_high", 75.0)

    vent_tol = vent_conf.get("tolerance", 1.5)
    vent_min_hum = vent_conf.get("min_humidity", 60.0)

    # Priority 1: Critical Mold Risk
    if humidity is not None and humidity > mold_hi:
        return "dehumidify_or_heat"

    # Priority 2: Critical Temperature
    if temp < min_crit_temp:
        return "heating"
    elif temp > max_crit_temp:
        return "cooling"

    # Priority 3: Ventilation advice check
    if humidity is not None and ext_temp is not None and ext_hum is not None:
        abs_int = calculate_absolute_humidity(temp, humidity)
        abs_ext = calculate_absolute_humidity(ext_temp, ext_hum)
        if abs_int > (abs_ext + vent_tol) and humidity > vent_min_hum:
            return "ventilate"

    # Priority 4: Optimal Comfort
    if humidity is not None:
        if (
            min_comp_temp <= temp <= max_comp_temp
            and min_comp_hum <= humidity <= max_comp_hum
        ):
            return "none"
    else:
        if min_comp_temp <= temp <= max_comp_temp:
            return "none"

    # Priority 5: Minor / Standby monitoring
    return "monitor"
