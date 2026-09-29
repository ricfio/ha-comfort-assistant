from __future__ import annotations

# Re-export legacy API (enums, dataclasses, evaluation functions)
from .legacy import (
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
    evaluate_area_advice,
    evaluate_area_alerts,
    evaluate_co2_status,
    evaluate_humidity_status,
    evaluate_mold_risk,
    evaluate_suggested_action,
    evaluate_temperature_status,
    evaluate_ventilation_advice,
)

# Re-export contracts (types)
from .types import (
    AreaEvaluation,
    AreaSnapshot,
    EngineConfig,
    EngineState,
    ExpectedInputs,
    OutdoorConditions,
    PillarResult,
    SafetyResult,
    ScoreLevel,
    Weights,
)

# Re-export evaluation pipeline
from .evaluate import evaluate

__all__ = [
    # Legacy enums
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
    # Legacy dataclasses
    "AreaAdvice",
    "AreaAlerts",
    # Legacy evaluation functions
    "evaluate_temperature_status",
    "evaluate_humidity_status",
    "evaluate_mold_risk",
    "evaluate_ventilation_advice",
    "evaluate_area_alerts",
    "evaluate_area_advice",
    "evaluate_co2_status",
    "evaluate_suggested_action",
    # New contracts
    "ScoreLevel",
    "OutdoorConditions",
    "AreaSnapshot",
    "Weights",
    "ExpectedInputs",
    "EngineConfig",
    "EngineState",
    "PillarResult",
    "SafetyResult",
    "AreaEvaluation",
    # Evaluation pipeline
    "evaluate",
]
