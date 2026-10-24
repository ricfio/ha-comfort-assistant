from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any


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


class HeatingState(StrEnum):
    OFF = "off"
    ON = "on"
    UNKNOWN = "unknown"


class CoolingState(StrEnum):
    OFF = "off"
    ON = "on"
    UNKNOWN = "unknown"


class DehumidificationState(StrEnum):
    OFF = "off"
    ON = "on"
    UNKNOWN = "unknown"


class WindowAdvice(StrEnum):
    OK = "ok"
    OPEN = "open"
    CLOSE = "close"
    UNKNOWN = "unknown"


class HeatingAdvice(StrEnum):
    OK = "ok"
    HEATING = "heating"
    UNKNOWN = "unknown"


class CoolingAdvice(StrEnum):
    OK = "ok"
    COOLING = "cooling"
    UNKNOWN = "unknown"


class DehumidificationAdvice(StrEnum):
    OK = "ok"
    DEHUMIDIFICATION = "dehumidification"
    UNKNOWN = "unknown"


class VentilationAdvice(StrEnum):
    OK = "ok"
    VENTILATE = "ventilate"
    UNKNOWN = "unknown"


class ScoreLevel(StrEnum):
    EXCELLENT = "excellent"
    GOOD = "good"
    MODERATE = "moderate"
    POOR = "poor"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class OutdoorConditions:
    temperature: float | None = None
    humidity: float | None = None


@dataclass(frozen=True)
class AreaSnapshot:
    measured_at: datetime
    temperature: float | None = None
    humidity: float | None = None
    co2_ppm: float | None = None
    window_state: WindowState = WindowState.UNKNOWN
    window_open_for: timedelta | None = None
    heating: HeatingState = HeatingState.UNKNOWN
    cooling: CoolingState = CoolingState.UNKNOWN
    dehumidification: DehumidificationState = DehumidificationState.UNKNOWN
    presence: bool | None = None
    outdoor: OutdoorConditions = OutdoorConditions()


@dataclass(frozen=True)
class Weights:
    thermal: float = 0.40
    humidity: float = 0.30
    air: float = 0.30


@dataclass(frozen=True)
class ExpectedInputs:
    temperature: bool = False
    humidity: bool = False
    co2: bool = False
    outdoor: bool = False


@dataclass(frozen=True)
class EngineConfig:
    # Termico
    met: float = 1.0
    clo: float = 0.75
    min_comfortable_temp: float = 18.0
    max_comfortable_temp: float = 26.0
    band_margin: float = 6.0
    min_critical_temp: float = 16.0
    max_critical_temp: float = 28.0
    # Igrometrico
    min_comfortable_hum: float = 40.0
    max_comfortable_hum: float = 60.0
    rh_floor: float = 20.0
    rh_ceiling: float = 85.0
    dp_floor: float = 5.0
    dp_optimal_min: float = 10.0
    dp_optimal_max: float = 16.0
    dp_ceiling: float = 24.0
    rh_dp_blend: float = 0.6
    condensation_warning: float = 3.0
    # Aria
    co2_optimal: float = 800.0
    co2_acceptable: float = 1000.0
    co2_high: float = 1500.0
    co2_poor: float = 2000.0
    co2_floor: float = 5000.0
    co2_ema_tau: timedelta = timedelta(minutes=45)
    co2_advice_threshold: float = 1000.0
    # Ventilazione / finestra
    vent_tolerance: float = 1.5
    vent_min_hum: float = 60.0
    max_open_duration: timedelta = timedelta(minutes=30)
    # Muffa
    mold_medium: float = 70.0
    mold_high: float = 75.0
    exposure_half_life: timedelta = timedelta(hours=24)
    exposure_medium: float = 20.0
    exposure_high: float = 60.0
    exposure_hysteresis: float = 5.0
    max_accumulation_dt: timedelta = timedelta(minutes=30)
    # Aggregazione
    weights: Weights = Weights()
    mold_cap_medium: float = 69.0
    mold_cap_high: float = 34.0
    # Smoothing
    smoothing_tau_down: timedelta = timedelta(minutes=5)
    smoothing_tau_up: timedelta = timedelta(minutes=20)
    # Confidenza
    expected: ExpectedInputs = ExpectedInputs()


@dataclass(frozen=True)
class EngineState:
    mold_exposure: float = 0.0
    mold_risk: MoldRisk | None = None
    co2_ema: float | None = None
    smoothed_score: float | None = None
    level: ScoreLevel | None = None
    last_evaluated_at: datetime | None = None


@dataclass(frozen=True)
class PillarResult:
    score: float | None
    available: bool
    status: str
    details: dict[str, Any]


@dataclass(frozen=True)
class SafetyResult:
    mold_risk: MoldRisk
    mold_exposure: float
    condensation_margin: float | None
    applied_cap: float | None


@dataclass(frozen=True)
class AreaAdvice:
    window_advice: WindowAdvice
    heating: HeatingAdvice = HeatingAdvice.OK
    cooling: CoolingAdvice = CoolingAdvice.OK
    dehumidification: DehumidificationAdvice = DehumidificationAdvice.OK
    ventilation: VentilationAdvice = VentilationAdvice.OK

    @property
    def count(self) -> int:
        return sum(
            1
            for v in (
                self.window_advice.value,
                self.heating.value,
                self.cooling.value,
                self.dehumidification.value,
            )
            if v not in ("ok", "unknown")
        )

    @property
    def action(self) -> str:
        if self.dehumidification == DehumidificationAdvice.DEHUMIDIFICATION:
            return "dehumidify"
        if self.heating == HeatingAdvice.HEATING:
            return "heat"
        if self.cooling == CoolingAdvice.COOLING:
            return "cool"
        if self.window_advice == WindowAdvice.OPEN:
            return "open_window"
        if self.window_advice == WindowAdvice.CLOSE:
            return "close_window"
        if self.ventilation == VentilationAdvice.VENTILATE:
            return "ventilate"
        if (
            self.heating == HeatingAdvice.UNKNOWN
            and self.cooling == CoolingAdvice.UNKNOWN
            and self.dehumidification == DehumidificationAdvice.UNKNOWN
        ):
            return "unknown"
        return "none"


@dataclass(frozen=True)
class AreaAlerts:
    temperature: Level
    humidity: Level
    mold_risk: MoldRisk
    ventilation: Ventilation
    co2: Level = Level.OK

    @property
    def count(self) -> int:
        # "low" escluso solo per mold_risk: con la muffa da integrale LOW è lo
        # stato di base di un'area pulita, non un alert (il legacy usava OK e
        # non lo contava). Per temperatura/umidità LOW resta un alert (freddo/
        # secco): il legacy lo contava e la parità lo richiede.
        return sum(
            (
                self.temperature not in ("ok", "unknown"),
                self.humidity not in ("ok", "unknown"),
                self.mold_risk not in ("ok", "low", "unknown"),
                self.ventilation not in ("ok", "unknown"),
                self.co2 not in ("ok", "unknown"),
            )
        )


@dataclass(frozen=True)
class AreaEvaluation:
    score: int | None
    score_raw: int | None
    level: ScoreLevel
    confidence: float
    thermal: PillarResult
    humidity: PillarResult
    air_quality: PillarResult
    safety: SafetyResult
    alerts: AreaAlerts
    advice: AreaAdvice
    suggested_action: str
    issues: list[str]
    temperature_status: str
    humidity_status: str
    co2_status: str
    ventilation_advice: str
    absolute_humidity: float | None
    dew_point: float | None
    temperature_delta: float | None
    humidity_absolute_delta: float | None
    state: EngineState
