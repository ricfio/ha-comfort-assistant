from __future__ import annotations

from ..psychrometrics import calculate_dew_point
from .types import EngineConfig, PillarResult


def evaluate_rh_score(humidity: float, config: EngineConfig) -> float:
    """Score the RH curve: 0 at <=rh_floor, 100 on the comfort band, 0 at >=rh_ceiling."""
    if humidity <= config.rh_floor or humidity >= config.rh_ceiling:
        return 0.0
    if config.min_comfortable_hum <= humidity <= config.max_comfortable_hum:
        return 100.0
    if humidity < config.min_comfortable_hum:
        score = (
            100.0
            * (humidity - config.rh_floor)
            / (config.min_comfortable_hum - config.rh_floor)
        )
    else:
        score = (
            100.0
            * (config.rh_ceiling - humidity)
            / (config.rh_ceiling - config.max_comfortable_hum)
        )
    return max(0.0, min(100.0, score))


def evaluate_dp_score(dew_point: float, config: EngineConfig) -> float:
    """Score the dew point curve: 0 at <=dp_floor, 100 on the optimal band, 0 at >=dp_ceiling."""
    if dew_point <= config.dp_floor or dew_point >= config.dp_ceiling:
        return 0.0
    if config.dp_optimal_min <= dew_point <= config.dp_optimal_max:
        return 100.0
    if dew_point < config.dp_optimal_min:
        score = (
            100.0
            * (dew_point - config.dp_floor)
            / (config.dp_optimal_min - config.dp_floor)
        )
    else:
        score = (
            100.0
            * (config.dp_ceiling - dew_point)
            / (config.dp_ceiling - config.dp_optimal_max)
        )
    return max(0.0, min(100.0, score))


def _humidity_status(
    humidity: float, min_comfortable: float, max_comfortable: float
) -> str:
    if humidity < min_comfortable:
        return "dry"
    if humidity > max_comfortable:
        return "humid"
    return "comfortable"


def evaluate_humidity(
    temperature: float | None, humidity: float | None, config: EngineConfig
) -> PillarResult:
    """Evaluate the humidity pillar: RH+DP blend with T+RH, RH curve with only RH."""
    if humidity is None:
        return PillarResult(score=None, available=False, status="unknown", details={})

    rh_score = evaluate_rh_score(humidity, config)
    status = _humidity_status(
        humidity, config.min_comfortable_hum, config.max_comfortable_hum
    )

    if temperature is None:
        return PillarResult(
            score=rh_score,
            available=True,
            status=status,
            details={
                "dew_point": None,
                "rh_score": rh_score,
                "dp_score": None,
                "model": "rh_only",
            },
        )

    dew_point = calculate_dew_point(temperature, humidity)
    dp_score = evaluate_dp_score(dew_point, config)
    score = config.rh_dp_blend * rh_score + (1.0 - config.rh_dp_blend) * dp_score
    return PillarResult(
        score=score,
        available=True,
        status=status,
        details={
            "dew_point": dew_point,
            "rh_score": rh_score,
            "dp_score": dp_score,
            "model": "rh_dp",
        },
    )


def evaluate_humidity_status(
    humidity: float,
    min_comfortable: float = 40.0,
    max_comfortable: float = 60.0,
) -> str:
    """Evaluate humidity comfort status."""
    return _humidity_status(humidity, min_comfortable, max_comfortable)
