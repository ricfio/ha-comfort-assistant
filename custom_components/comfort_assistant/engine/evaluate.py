from __future__ import annotations

from datetime import timedelta

from ..psychrometrics import calculate_absolute_humidity, calculate_dew_point
from .advice import (
    evaluate_advice,
    evaluate_alerts,
    evaluate_suggested_action,
    evaluate_ventilation_advice,
)
from .aggregation import (
    LEVEL_HYSTERESIS,
    apply_safety_cap,
    calculate_confidence,
    calculate_raw_score,
    collect_issues,
    quantize_level,
    smooth_score,
)
from .air_quality import evaluate_air_quality
from .humidity import evaluate_humidity
from .safety import evaluate_safety
from .thermal import evaluate_thermal
from .types import (
    AreaEvaluation,
    AreaSnapshot,
    EngineConfig,
    EngineState,
    ScoreLevel,
)


def evaluate(
    snapshot: AreaSnapshot,
    config: EngineConfig,
    state: EngineState | None = None,
) -> AreaEvaluation:
    """Evaluate room comfort deterministically through the mandatory pipeline (Fase 7)."""
    current_state = state if state is not None else EngineState()

    # 1. Delta time (dt)
    dt: timedelta | None = None
    if current_state.last_evaluated_at is not None:
        dt = snapshot.measured_at - current_state.last_evaluated_at
        if dt.total_seconds() <= 0:
            dt = timedelta(0)

    # 2. Pillars
    thermal = evaluate_thermal(snapshot.temperature, snapshot.humidity, config)
    humidity = evaluate_humidity(snapshot.temperature, snapshot.humidity, config)
    air_quality, new_ema = evaluate_air_quality(
        snapshot.co2_ppm, current_state.co2_ema, dt, config
    )

    # 3. Safety
    safety = evaluate_safety(
        snapshot.temperature, snapshot.humidity, current_state, dt, config
    )

    # 4. Raw score
    raw_score = calculate_raw_score(thermal, humidity, air_quality, config)

    # 5. Cap
    capped_score, applied_cap = apply_safety_cap(raw_score, safety)

    # 6. Smoothing & Level
    if raw_score is None:
        smoothed_score = None
        score = None
        score_raw = None
        level = ScoreLevel.UNKNOWN
    else:
        assert capped_score is not None
        base_for_smooth = capped_score
        smoothed_score = smooth_score(
            current_state.smoothed_score, base_for_smooth, dt, applied_cap, config
        )
        score = round(smoothed_score)
        score_raw = round(capped_score)
        level = quantize_level(
            smoothed_score,
            current_state.level,
            applied_cap,
            hysteresis=LEVEL_HYSTERESIS,
        )

    # 8. Confidence
    confidence = calculate_confidence(snapshot, config.expected)

    # 9. Derived metrics
    temperature_status = thermal.status
    humidity_status = humidity.status
    co2_status = air_quality.status
    # Semantica legacy: la ventilazione richiede T e RH; altrimenti "unknown".
    ventilation_advice = (
        evaluate_ventilation_advice(
            snapshot.temperature,
            snapshot.humidity,
            snapshot.outdoor.temperature,
            snapshot.outdoor.humidity,
            config.vent_tolerance,
        )
        if (snapshot.temperature is not None and snapshot.humidity is not None)
        else "unknown"
    )
    absolute_humidity = (
        calculate_absolute_humidity(snapshot.temperature, snapshot.humidity)
        if (snapshot.temperature is not None and snapshot.humidity is not None)
        else None
    )
    dew_point = (
        calculate_dew_point(snapshot.temperature, snapshot.humidity)
        if (snapshot.temperature is not None and snapshot.humidity is not None)
        else None
    )
    temperature_delta = (
        round(snapshot.temperature - snapshot.outdoor.temperature, 2)
        if (
            snapshot.temperature is not None
            and snapshot.outdoor.temperature is not None
        )
        else None
    )
    humidity_absolute_delta = None
    if (
        absolute_humidity is not None
        and snapshot.outdoor.temperature is not None
        and snapshot.outdoor.humidity is not None
    ):
        ext_abs_hum = calculate_absolute_humidity(
            snapshot.outdoor.temperature, snapshot.outdoor.humidity
        )
        humidity_absolute_delta = round(absolute_humidity - ext_abs_hum, 2)

    # 10. Ventilation advice, alerts, advice
    alerts = evaluate_alerts(snapshot, config, safety)
    advice = evaluate_advice(snapshot, config, safety.mold_risk, alerts.ventilation)

    # 11. Suggested action
    suggested_action = evaluate_suggested_action(snapshot, config, safety, advice)

    # 12. Issues
    issues = collect_issues(thermal, humidity, air_quality, safety, config)

    # 13. New state
    new_state = EngineState(
        mold_exposure=safety.mold_exposure,
        mold_risk=safety.mold_risk,
        co2_ema=new_ema,
        smoothed_score=smoothed_score,
        level=level,
        last_evaluated_at=snapshot.measured_at,
    )

    return AreaEvaluation(
        score=score,
        score_raw=score_raw,
        level=level,
        confidence=confidence,
        thermal=thermal,
        humidity=humidity,
        air_quality=air_quality,
        safety=safety,
        alerts=alerts,
        advice=advice,
        suggested_action=suggested_action,
        issues=issues,
        temperature_status=temperature_status,
        humidity_status=humidity_status,
        co2_status=co2_status,
        ventilation_advice=ventilation_advice,
        absolute_humidity=absolute_humidity,
        dew_point=dew_point,
        temperature_delta=temperature_delta,
        humidity_absolute_delta=humidity_absolute_delta,
        state=new_state,
    )
