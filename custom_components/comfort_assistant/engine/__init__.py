from __future__ import annotations

# Re-export contracts (types)
from .types import (
    AreaAdvice,
    AreaAlerts,
    CoolingAdvice,
    CoolingState,
    DehumidificationAdvice,
    DehumidificationState,
    HeatingAdvice,
    HeatingState,
    Level,
    MoldRisk,
    Ventilation,
    VentilationAdvice,
    WindowAdvice,
    WindowState,
    ScoreLevel,
    OutdoorConditions,
    AreaSnapshot,
    Weights,
    ExpectedInputs,
    EngineConfig,
    EngineState,
    PillarResult,
    SafetyResult,
    AreaEvaluation,
)

# Re-export evaluation functions and helpers
from .thermal import evaluate_temperature_status
from .humidity import evaluate_humidity_status
from .air_quality import evaluate_co2_status
from .safety import evaluate_mold_risk
from .advice import (
    evaluate_ventilation_advice,
    evaluate_alerts,
    evaluate_advice,
    evaluate_suggested_action,
)

# Re-export evaluation pipeline
from .evaluate import evaluate

__all__ = [
    # Enums
    "Level",
    "MoldRisk",
    "Ventilation",
    "WindowState",
    "HeatingState",
    "CoolingState",
    "DehumidificationState",
    "WindowAdvice",
    "HeatingAdvice",
    "CoolingAdvice",
    "DehumidificationAdvice",
    "VentilationAdvice",
    "ScoreLevel",
    # Dataclasses / Contracts
    "AreaAdvice",
    "AreaAlerts",
    "OutdoorConditions",
    "AreaSnapshot",
    "Weights",
    "ExpectedInputs",
    "EngineConfig",
    "EngineState",
    "PillarResult",
    "SafetyResult",
    "AreaEvaluation",
    # Evaluation functions & pipeline
    "evaluate_temperature_status",
    "evaluate_humidity_status",
    "evaluate_co2_status",
    "evaluate_mold_risk",
    "evaluate_ventilation_advice",
    "evaluate_alerts",
    "evaluate_advice",
    "evaluate_suggested_action",
    "evaluate",
]
