from __future__ import annotations

import math
from datetime import timedelta

from ..psychrometrics import calculate_dew_point
from .types import EngineConfig, EngineState, MoldRisk, SafetyResult

LN_2 = math.log(2.0)


def _rank(risk: MoldRisk) -> int:
    """Severity rank for comparisons: MoldRisk is a StrEnum, so >= on members
    would compare string values ("high" < "medium" lexicographically), not severity."""
    if risk == MoldRisk.HIGH:
        return 2
    if risk == MoldRisk.MEDIUM:
        return 1
    return 0


def update_mold_exposure(
    prior: float,
    humidity: float | None,
    dt: timedelta | None,
    config: EngineConfig,
) -> float:
    """Update the mold exposure integral: decayed prior + capped accumulation (7.2).

    Decay uses the real dt; accumulation is truncated to max_accumulation_dt so a
    data hole does not generate fictitious exposure. dt None/<=0 returns the prior.
    """
    if dt is None or dt <= timedelta(0):
        return prior

    decayed = prior * math.exp(
        -LN_2 * dt.total_seconds() / config.exposure_half_life.total_seconds()
    )

    accum = 0.0
    if humidity is not None:
        accum_hours = min(dt, config.max_accumulation_dt).total_seconds() / 3600.0
        accum = max(0.0, humidity - config.mold_medium) * accum_hours

    return decayed + accum


def _descend(
    prior: MoldRisk, exposure: float, fast_path: bool, config: EngineConfig
) -> MoldRisk:
    """Descent rule with hysteresis: leave the prior level only below threshold - 5 %*h."""
    drop_below_high = config.exposure_high - config.exposure_hysteresis
    drop_below_medium = config.exposure_medium - config.exposure_hysteresis

    if prior == MoldRisk.HIGH:
        if exposure >= drop_below_high:
            return MoldRisk.HIGH
        if exposure < drop_below_medium and not fast_path:
            return MoldRisk.LOW
        return MoldRisk.MEDIUM
    if prior == MoldRisk.MEDIUM:
        if exposure < drop_below_medium and not fast_path:
            return MoldRisk.LOW
        return MoldRisk.MEDIUM
    return prior


def evaluate_safety(
    temperature: float | None,
    humidity: float | None,
    state: EngineState,
    dt: timedelta | None,
    config: EngineConfig,
) -> SafetyResult:
    """Evaluate mold safety with the exposure integral, hysteresis and condensation margin (7.1-7.2)."""
    exposure = update_mold_exposure(state.mold_exposure, humidity, dt, config)

    fast_path = humidity is not None and humidity > config.mold_high
    if exposure >= config.exposure_high:
        target_up = MoldRisk.HIGH
    elif exposure >= config.exposure_medium or fast_path:
        target_up = MoldRisk.MEDIUM
    else:
        target_up = MoldRisk.LOW

    prior = state.mold_risk if state.mold_risk is not None else MoldRisk.LOW
    if _rank(target_up) >= _rank(prior):
        risk = target_up
    else:
        risk = _descend(prior, exposure, fast_path, config)

    if risk == MoldRisk.HIGH:
        applied_cap: float | None = config.mold_cap_high
    elif risk == MoldRisk.MEDIUM:
        applied_cap = config.mold_cap_medium
    else:
        applied_cap = None

    condensation_margin: float | None = None
    if temperature is not None and humidity is not None:
        condensation_margin = round(
            temperature - calculate_dew_point(temperature, humidity), 2
        )

    return SafetyResult(
        mold_risk=risk,
        mold_exposure=exposure,
        condensation_margin=condensation_margin,
        applied_cap=applied_cap,
    )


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
