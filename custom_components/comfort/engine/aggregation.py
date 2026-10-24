from __future__ import annotations

import math
from datetime import timedelta

from .types import (
    AreaSnapshot,
    EngineConfig,
    ExpectedInputs,
    MoldRisk,
    PillarResult,
    SafetyResult,
    ScoreLevel,
)

# Costanti del motore, non opzioni (D13).
LEVEL_THRESHOLDS: dict[ScoreLevel, float] = {
    ScoreLevel.EXCELLENT: 85.0,
    ScoreLevel.GOOD: 70.0,
    ScoreLevel.MODERATE: 50.0,
    ScoreLevel.POOR: 35.0,
}
LEVEL_HYSTERESIS = 3.0
CONFIDENCE_WEIGHTS: dict[str, float] = {
    "temperature": 0.35,
    "humidity": 0.35,
    "co2": 0.20,
    "outdoor": 0.10,
}

# Ordine di severità, dalla migliore alla peggiore: ScoreLevel è uno StrEnum,
# quindi i confronti d'ordine passano da questa tupla (gli >= sui membri
# confronterebbero i valori stringa, stesso problema di _rank in safety.py).
_LEVEL_ORDER: tuple[ScoreLevel, ...] = (
    ScoreLevel.EXCELLENT,
    ScoreLevel.GOOD,
    ScoreLevel.MODERATE,
    ScoreLevel.POOR,
    ScoreLevel.CRITICAL,
)


def calculate_raw_score(
    thermal: PillarResult,
    humidity: PillarResult,
    air_quality: PillarResult,
    config: EngineConfig,
) -> float | None:
    """Media pesata dei pilastri disponibili, rinormalizzata (7.3).

    Computabile solo se almeno uno tra termico e igrometrico è disponibile:
    mai uno score dalla sola CO₂.
    """
    if not thermal.available and not humidity.available:
        return None

    contributions = (
        (thermal.score, config.weights.thermal),
        (humidity.score, config.weights.humidity),
        (air_quality.score, config.weights.air),
    )
    weighted = 0.0
    total_weight = 0.0
    for score, weight in contributions:
        if score is None:
            continue
        weighted += score * weight
        total_weight += weight
    if total_weight <= 0:
        return None
    return weighted / total_weight


def apply_safety_cap(
    score: float | None, safety: SafetyResult
) -> tuple[float | None, float | None]:
    """Cap di sicurezza sullo score (7.4, passo 1): min(score, applied_cap).

    Restituisce (score con cap, cap): il cap è restituito anche con score None
    così il chiamante può comunque applicare il tetto del cap al livello.
    """
    cap = safety.applied_cap
    if score is None or cap is None:
        return score, cap
    return min(score, cap), cap


def calculate_confidence(snapshot: AreaSnapshot, expected: ExpectedInputs) -> float:
    """Confidenza pesata sugli input attesi (7.6): presenti / attesi, in [0, 1].

    Se expected è tutto False si usa il set standard (tutti gli input attesi:
    T+RH 0.70, CO₂ 0.20, outdoor 0.10). Per outdoor "presente" richiede
    temperatura e umidità entrambe presenti.
    """
    present = {
        "temperature": snapshot.temperature is not None,
        "humidity": snapshot.humidity is not None,
        "co2": snapshot.co2_ppm is not None,
        "outdoor": (
            snapshot.outdoor.temperature is not None
            and snapshot.outdoor.humidity is not None
        ),
    }
    expected_flags = {
        "temperature": expected.temperature,
        "humidity": expected.humidity,
        "co2": expected.co2,
        "outdoor": expected.outdoor,
    }
    if not any(expected_flags.values()):
        expected_flags = dict.fromkeys(expected_flags, True)

    total_expected = sum(
        CONFIDENCE_WEIGHTS[key] for key, on in expected_flags.items() if on
    )
    total_present = sum(
        CONFIDENCE_WEIGHTS[key]
        for key, on in expected_flags.items()
        if on and present[key]
    )
    return total_present / total_expected


def smooth_score(
    prior: float | None,
    current_capped: float,
    dt: timedelta | None,
    applied_cap: float | None,
    config: EngineConfig,
) -> float:
    """Smoothing dello score con cap (7.4, passo 2).

    Prima valutazione / dt None / <= 0 → current_capped; τ 5 min quando lo
    score peggiora, 20 min quando migliora; il risultato è riclampato dal cap
    (lo smoothed_score salvato nello stato è il valore post-cap).
    """
    if prior is None or dt is None or dt <= timedelta(0):
        smoothed = current_capped
    else:
        worsens = current_capped < prior
        tau = config.smoothing_tau_down if worsens else config.smoothing_tau_up
        alpha = 1.0 - math.exp(-dt.total_seconds() / tau.total_seconds())
        smoothed = prior + alpha * (current_capped - prior)
    if applied_cap is not None:
        smoothed = min(smoothed, applied_cap)
    return smoothed


def _direct_level(score: float) -> ScoreLevel:
    if score >= LEVEL_THRESHOLDS[ScoreLevel.EXCELLENT]:
        return ScoreLevel.EXCELLENT
    if score >= LEVEL_THRESHOLDS[ScoreLevel.GOOD]:
        return ScoreLevel.GOOD
    if score >= LEVEL_THRESHOLDS[ScoreLevel.MODERATE]:
        return ScoreLevel.MODERATE
    if score >= LEVEL_THRESHOLDS[ScoreLevel.POOR]:
        return ScoreLevel.POOR
    return ScoreLevel.CRITICAL


def quantize_level(
    score: float,
    prior_level: ScoreLevel | None,
    applied_cap: float | None = None,
    hysteresis: float = LEVEL_HYSTERESIS,
) -> ScoreLevel:
    """Livello dallo score con isteresi e tetto del cap (7.4-7.5).

    prior None/UNKNOWN → assegnazione diretta. Salita e discesa di un livello
    alla volta, ripetibili per salti multipli; nella banda isteresi si mantiene
    il livello. Con un cap, il livello non può mai essere migliore del livello
    diretto del cap: l'isteresi non può scavalcarlo.
    """
    if prior_level is None or prior_level is ScoreLevel.UNKNOWN:
        level = _direct_level(score)
    else:
        index = _LEVEL_ORDER.index(prior_level)
        while (
            index > 0
            and score >= LEVEL_THRESHOLDS[_LEVEL_ORDER[index - 1]] + hysteresis
        ):
            index -= 1
        while (
            index < len(_LEVEL_ORDER) - 1
            and score < LEVEL_THRESHOLDS[_LEVEL_ORDER[index]] - hysteresis
        ):
            index += 1
        level = _LEVEL_ORDER[index]

    if applied_cap is not None:
        ceiling = _direct_level(applied_cap)
        if _LEVEL_ORDER.index(ceiling) > _LEVEL_ORDER.index(level):
            level = ceiling
    return level


def collect_issues(
    thermal: PillarResult,
    humidity: PillarResult,
    air_quality: PillarResult,
    safety: SafetyResult,
    config: EngineConfig,
) -> list[str]:
    """Issues machine-readable nell'ordine stabile di 7.9."""
    issues: list[str] = []
    if thermal.status == "cold":
        issues.append("thermal_cold")
    if thermal.status == "hot":
        issues.append("thermal_hot")
    if not thermal.available:
        issues.append("thermal_unavailable")
    if humidity.status == "dry":
        issues.append("humidity_dry")
    if humidity.status == "humid":
        issues.append("humidity_humid")
    if safety.mold_risk == MoldRisk.MEDIUM:
        issues.append("mold_risk_medium")
    if safety.mold_risk == MoldRisk.HIGH:
        issues.append("mold_risk_high")
    if air_quality.status == "high":
        issues.append("co2_high")
    if air_quality.status == "critical":
        issues.append("co2_critical")
    if (
        safety.condensation_margin is not None
        and safety.condensation_margin < config.condensation_warning
    ):
        issues.append("condensation_risk")
    return issues
