from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum

from .psychrometrics import calculate_absolute_humidity


class Level(StrEnum):
    OK = "ok"
    LOW = "low"
    HIGH = "high"
    UNKNOWN = "unknown"


class MoldRisk(StrEnum):
    OK = "ok"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    UNKNOWN = "unknown"


class Ventilation(StrEnum):
    OK = "ok"
    RECOMMENDED = "recommended"
    REQUIRED = "required"
    UNKNOWN = "unknown"


class WindowState(StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    UNKNOWN = "unknown"


class WindowAdvice(StrEnum):
    OK = "ok"
    OPEN = "open"
    CLOSE = "close"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class AreaAdvice:
    window_advice: WindowAdvice

    @property
    def count(self) -> int:
        return int(self.window_advice not in (WindowAdvice.OK, WindowAdvice.UNKNOWN))


def evaluate_area_advice(
    ventilation: Ventilation | str,
    window_state: WindowState | str,
    window_open_duration: timedelta | None,
    max_open_duration: timedelta = timedelta(minutes=30),
) -> AreaAdvice:
    """Evaluate window advice based on ventilation requirement and window state/duration."""
    try:
        vent_enum = Ventilation(str(ventilation).lower())
    except ValueError:
        vent_enum = Ventilation.UNKNOWN

    try:
        win_enum = WindowState(str(window_state).lower())
    except ValueError:
        win_enum = WindowState.UNKNOWN

    if vent_enum == Ventilation.UNKNOWN or win_enum == WindowState.UNKNOWN:
        return AreaAdvice(window_advice=WindowAdvice.UNKNOWN)

    if vent_enum in (Ventilation.RECOMMENDED, Ventilation.REQUIRED):
        if win_enum == WindowState.CLOSED:
            return AreaAdvice(window_advice=WindowAdvice.OPEN)
        if win_enum == WindowState.OPEN:
            if window_open_duration is None:
                return AreaAdvice(window_advice=WindowAdvice.UNKNOWN)
            return AreaAdvice(window_advice=WindowAdvice.OK)

    if vent_enum == Ventilation.OK:
        if win_enum == WindowState.CLOSED:
            return AreaAdvice(window_advice=WindowAdvice.OK)
        if win_enum == WindowState.OPEN:
            if window_open_duration is None:
                return AreaAdvice(window_advice=WindowAdvice.UNKNOWN)
            if window_open_duration > max_open_duration:
                return AreaAdvice(window_advice=WindowAdvice.CLOSE)
            return AreaAdvice(window_advice=WindowAdvice.OK)

    return AreaAdvice(window_advice=WindowAdvice.UNKNOWN)


@dataclass(frozen=True)
class AreaAlerts:
    temperature: Level
    humidity: Level
    mold_risk: MoldRisk
    ventilation: Ventilation

    @property
    def count(self) -> int:
        return sum(
            v not in ("ok", "unknown")
            for v in (self.temperature, self.humidity, self.mold_risk, self.ventilation)
        )


def evaluate_area_alerts(
    temp: float | None,
    humidity: float | None,
    ext_temp: float | None = None,
    ext_hum: float | None = None,
    min_comfortable_temp: float = 18.0,
    max_comfortable_temp: float = 26.0,
    min_comfortable_hum: float = 40.0,
    max_comfortable_hum: float = 60.0,
    mold_medium: float = 70.0,
    mold_high: float = 75.0,
    vent_tolerance: float = 1.5,
    vent_min_hum: float = 60.0,
    previous_mold_risk: MoldRisk | str | None = None,
    mold_hysteresis: float = 1.0,
) -> AreaAlerts:
    """Evaluate comprehensive area alerts based on environmental parameters and thresholds."""
    if temp is None:
        temp_level = Level.UNKNOWN
    elif temp < min_comfortable_temp:
        temp_level = Level.LOW
    elif temp > max_comfortable_temp:
        temp_level = Level.HIGH
    else:
        temp_level = Level.OK

    if humidity is None:
        hum_level = Level.UNKNOWN
    elif humidity < min_comfortable_hum:
        hum_level = Level.LOW
    elif humidity > max_comfortable_hum:
        hum_level = Level.HIGH
    else:
        hum_level = Level.OK

    if humidity is None:
        mold_level = MoldRisk.UNKNOWN
    else:
        prev = str(previous_mold_risk).lower() if previous_mold_risk else None
        if prev == "high":
            if humidity > (mold_high - mold_hysteresis):
                mold_level = MoldRisk.HIGH
            elif humidity > mold_medium:
                mold_level = MoldRisk.MEDIUM
            else:
                mold_level = MoldRisk.OK
        elif prev == "medium":
            if humidity > mold_high:
                mold_level = MoldRisk.HIGH
            elif humidity > (mold_medium - mold_hysteresis):
                mold_level = MoldRisk.MEDIUM
            else:
                mold_level = MoldRisk.OK
        else:
            if humidity > mold_high:
                mold_level = MoldRisk.HIGH
            elif humidity > mold_medium:
                mold_level = MoldRisk.MEDIUM
            else:
                mold_level = MoldRisk.OK

    if temp is None or humidity is None or ext_temp is None or ext_hum is None:
        vent_level = Ventilation.UNKNOWN
    else:
        abs_int = calculate_absolute_humidity(temp, humidity)
        abs_ext = calculate_absolute_humidity(ext_temp, ext_hum)
        if abs_int > (abs_ext + vent_tolerance) and humidity > vent_min_hum:
            if mold_level == MoldRisk.HIGH:
                vent_level = Ventilation.REQUIRED
            else:
                vent_level = Ventilation.RECOMMENDED
        else:
            vent_level = Ventilation.OK

    return AreaAlerts(
        temperature=temp_level,
        humidity=hum_level,
        mold_risk=mold_level,
        ventilation=vent_level,
    )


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
