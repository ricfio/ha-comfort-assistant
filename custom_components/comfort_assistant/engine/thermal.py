from __future__ import annotations

import math

from ..psychrometrics import calculate_vapor_pressure
from .types import EngineConfig, PillarResult


def calculate_pmv(
    ta: float,
    rh: float,
    met: float,
    clo: float,
    var: float = 0.0,
    tr: float | None = None,
) -> float:
    """Calculate Fanger PMV (ISO 7730) with W = 0; tr defaults to ta."""
    if tr is None:
        tr = ta

    M = met * 58.15
    Icl = clo * 0.155
    fcl = 1.00 + 1.29 * Icl if Icl <= 0.078 else 1.05 + 0.645 * Icl

    def hc_of(tcl_value: float) -> float:
        return max(2.38 * abs(tcl_value - ta) ** 0.25, 12.1 * math.sqrt(var))

    tcl = ta
    omega = 1.0
    prev_diff = 0.0
    for _ in range(50):
        hc = hc_of(tcl)
        rhs = (
            35.7
            - 0.028 * M
            - Icl
            * (
                3.96e-8 * fcl * ((tcl + 273.0) ** 4 - (tr + 273.0) ** 4)
                + fcl * hc * (tcl - ta)
            )
        )
        diff = rhs - tcl
        if abs(diff) < 1e-3:
            tcl = rhs
            break
        # D19: damping when the fixed point oscillates (growing amplitude);
        # the first step from tcl = ta is always large, so it damps at once.
        if abs(diff) > abs(prev_diff):
            omega *= 0.5
        prev_diff = diff
        tcl = tcl + omega * diff

    hc = hc_of(tcl)
    pa = calculate_vapor_pressure(ta, rh)
    L = (
        M
        - 3.05e-3 * (5733 - 6.99 * M - pa)
        - 0.42 * (M - 58.15)
        - 1.7e-5 * M * (5867 - pa)
        - 0.0014 * M * (34 - ta)
        - 3.96e-8 * fcl * ((tcl + 273.0) ** 4 - (tr + 273.0) ** 4)
        - fcl * hc * (tcl - ta)
    )
    return (0.303 * math.exp(-0.036 * M) + 0.028) * L


def calculate_ppd(pmv: float) -> float:
    """Calculate PPD (ISO 7730) from PMV; |PMV| clamped to 3."""
    pmv = max(-3.0, min(3.0, pmv))
    return 100.0 - 95.0 * math.exp(-0.03353 * pmv**4 - 0.2179 * pmv**2)


def _temperature_status(
    temp: float, min_comfortable: float, max_comfortable: float
) -> str:
    if temp < min_comfortable:
        return "cold"
    if temp > max_comfortable:
        return "hot"
    return "comfortable"


def _band_score(temp: float, config: EngineConfig) -> float:
    lo_zero = config.min_comfortable_temp - config.band_margin
    hi_zero = config.max_comfortable_temp + config.band_margin
    if config.min_comfortable_temp <= temp <= config.max_comfortable_temp:
        return 100.0
    if temp < config.min_comfortable_temp:
        score = 100.0 * (temp - lo_zero) / (config.min_comfortable_temp - lo_zero)
    else:
        score = 100.0 * (hi_zero - temp) / (hi_zero - config.max_comfortable_temp)
    return max(0.0, min(100.0, score))


def evaluate_thermal(
    temperature: float | None, humidity: float | None, config: EngineConfig
) -> PillarResult:
    """Evaluate the thermal pillar: PMV/PPD with T+RH, band fallback with only T."""
    if temperature is None:
        return PillarResult(score=None, available=False, status="unknown", details={})

    status = _temperature_status(
        temperature, config.min_comfortable_temp, config.max_comfortable_temp
    )

    if humidity is None:
        return PillarResult(
            score=_band_score(temperature, config),
            available=True,
            status=status,
            details={"model": "band"},
        )

    pmv = calculate_pmv(temperature, humidity, config.met, config.clo)
    ppd = calculate_ppd(pmv)
    score = max(0.0, min(100.0, (100.0 - ppd) / 0.95))
    return PillarResult(
        score=score,
        available=True,
        status=status,
        details={"pmv": pmv, "ppd": ppd, "model": "pmv"},
    )


def evaluate_temperature_status(
    temp: float,
    min_comfortable: float = 18.0,
    max_comfortable: float = 26.0,
) -> str:
    """Evaluate temperature comfort status."""
    return _temperature_status(temp, min_comfortable, max_comfortable)
