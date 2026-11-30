from __future__ import annotations

import math
from datetime import timedelta

from .types import EngineConfig, PillarResult


def evaluate_co2_status(
    co2_ppm: float,
    optimal_max: float = 800.0,
    acceptable_max: float = 1000.0,
    high_max: float = 1500.0,
) -> str:
    """Evaluate CO2 air quality status."""
    if co2_ppm < optimal_max:
        return "optimal"
    elif co2_ppm <= acceptable_max:
        return "acceptable"
    elif co2_ppm <= high_max:
        return "high"
    else:
        return "critical"


def evaluate_co2_curve(ppm: float, config: EngineConfig) -> float:
    """Score the CO2 curve: 100 up to co2_optimal, linear through the control
    points to 0 at co2_floor, 0 above."""
    if ppm <= config.co2_optimal:
        return 100.0
    points: tuple[tuple[float, float], ...] = (
        (config.co2_optimal, 100.0),
        (config.co2_acceptable, 90.0),
        (config.co2_high, 60.0),
        (config.co2_poor, 30.0),
        (config.co2_floor, 0.0),
    )
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if ppm <= x1:
            return y0 + (y1 - y0) * (ppm - x0) / (x1 - x0)
    return 0.0


def update_co2_ema(
    prior: float | None,
    ppm: float | None,
    dt: timedelta | None,
    tau: timedelta,
) -> float | None:
    """Update the CO2 EMA: a missing reading keeps the prior (7.7); a first
    evaluation (prior/dt None) or dt <= 0 returns the reading; otherwise
    alpha = 1 - exp(-dt/tau)."""
    if ppm is None:
        return prior
    if prior is None or dt is None or dt <= timedelta(0):
        return ppm
    alpha = 1.0 - math.exp(-dt.total_seconds() / tau.total_seconds())
    return prior + alpha * (ppm - prior)


def evaluate_air_quality(
    co2_ppm: float | None,
    prior_ema: float | None,
    dt: timedelta | None,
    config: EngineConfig,
) -> tuple[PillarResult, float | None]:
    """Evaluate the air quality pillar: min(instant, EMA) with the legacy CO2
    status. A missing reading leaves the pillar unavailable and the EMA held."""
    if co2_ppm is None:
        return (
            PillarResult(score=None, available=False, status="unknown", details={}),
            prior_ema,
        )

    score_instant = evaluate_co2_curve(co2_ppm, config)
    ema = update_co2_ema(prior_ema, co2_ppm, dt, config.co2_ema_tau)
    assert ema is not None  # co2_ppm is not None, so the EMA is always a float
    score_ema = evaluate_co2_curve(ema, config)
    status = evaluate_co2_status(
        co2_ppm, config.co2_optimal, config.co2_acceptable, config.co2_high
    )
    result = PillarResult(
        score=min(score_instant, score_ema),
        available=True,
        status=status,
        details={
            "co2_instant": co2_ppm,
            "co2_ema": ema,
            "score_instant": score_instant,
            "score_ema": score_ema,
        },
    )
    return result, ema
