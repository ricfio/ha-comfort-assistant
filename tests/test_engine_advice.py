from __future__ import annotations

from datetime import datetime

from custom_components.comfort_assistant.engine.types import (
    AreaSnapshot,
    EngineConfig,
    SafetyResult,
    MoldRisk,
    HeatingState,
    Level,
    Ventilation,
    VentilationAdvice,
)
from custom_components.comfort_assistant.engine.advice import (
    evaluate_ventilation_advice,
    evaluate_alerts,
    evaluate_advice,
    evaluate_suggested_action,
)


def test_evaluate_ventilation_advice_pure():
    """Test absolute humidity comparison for ventilation advice."""
    # int absolute humidity higher than ext + tolerance -> ventilate
    assert (
        evaluate_ventilation_advice(22.0, 70.0, 10.0, 50.0, tolerance=1.5)
        == "ventilate"
    )
    # ext higher -> avoid
    assert evaluate_ventilation_advice(20.0, 50.0, 25.0, 80.0, tolerance=1.5) == "avoid"
    # equal -> neutral
    assert (
        evaluate_ventilation_advice(20.0, 50.0, 20.0, 50.0, tolerance=1.5) == "neutral"
    )
    # missing external data -> unknown
    assert evaluate_ventilation_advice(20.0, 50.0, None, None) == "unknown"


def test_evaluate_alerts_mold():
    """Test alerts evaluation with SafetyResult integration."""
    config = EngineConfig()
    snapshot = AreaSnapshot(
        measured_at=datetime(2026, 9, 28, 12, 0, 0),
        temperature=21.0,
        humidity=50.0,
        co2_ppm=700.0,
    )
    safety_low = SafetyResult(
        mold_risk=MoldRisk.LOW,
        mold_exposure=5.0,
        condensation_margin=5.0,
        applied_cap=None,
    )
    alerts = evaluate_alerts(snapshot, config, safety_low)
    assert alerts.mold_risk == MoldRisk.LOW
    assert alerts.temperature == Level.OK
    assert alerts.humidity == Level.OK
    assert alerts.co2 == Level.OK

    safety_high = SafetyResult(
        mold_risk=MoldRisk.HIGH,
        mold_exposure=65.0,
        condensation_margin=1.0,
        applied_cap=34.0,
    )
    alerts_high = evaluate_alerts(snapshot, config, safety_high)
    assert alerts_high.mold_risk == MoldRisk.HIGH


def test_evaluate_advice_and_presence_modulation():
    """Test advice evaluation and presence modulation (D12)."""
    config = EngineConfig(co2_advice_threshold=1000.0)
    # Without presence, CO2 850 ppm (< 1000) -> OK ventilation advice
    snapshot_no_presence = AreaSnapshot(
        measured_at=datetime(2026, 9, 28, 12, 0, 0),
        temperature=21.0,
        humidity=50.0,
        co2_ppm=850.0,
        presence=False,
    )
    safety = SafetyResult(
        mold_risk=MoldRisk.LOW,
        mold_exposure=0.0,
        condensation_margin=5.0,
        applied_cap=None,
    )
    advice_no_p = evaluate_advice(
        snapshot_no_presence, config, safety.mold_risk, Ventilation.OK
    )
    assert advice_no_p.ventilation == VentilationAdvice.OK

    # With presence=True, threshold becomes 1000 * 0.8 = 800.0. 850 ppm > 800 -> VENTILATE
    snapshot_presence = AreaSnapshot(
        measured_at=datetime(2026, 9, 28, 12, 0, 0),
        temperature=21.0,
        humidity=50.0,
        co2_ppm=850.0,
        presence=True,
    )
    advice_p = evaluate_advice(
        snapshot_presence, config, safety.mold_risk, Ventilation.OK
    )
    assert advice_p.ventilation == VentilationAdvice.VENTILATE


def test_evaluate_suggested_action_hierarchy_and_d16():
    """Test suggested action priority hierarchy (0-5) and D16 (HVAC ON does not suppress suggested_action)."""
    config = EngineConfig()

    # Guard: T and RH both None -> unknown
    snap_none = AreaSnapshot(measured_at=datetime(2026, 9, 28, 12, 0, 0))
    safety_low = SafetyResult(
        mold_risk=MoldRisk.LOW,
        mold_exposure=0.0,
        condensation_margin=5.0,
        applied_cap=None,
    )
    advice_dummy = evaluate_advice(snap_none, config, MoldRisk.LOW, Ventilation.OK)
    assert (
        evaluate_suggested_action(snap_none, config, safety_low, advice_dummy)
        == "unknown"
    )

    # P1: Mold HIGH -> dehumidify_or_heat
    safety_high = SafetyResult(
        mold_risk=MoldRisk.HIGH,
        mold_exposure=70.0,
        condensation_margin=0.5,
        applied_cap=34.0,
    )
    snap_mold = AreaSnapshot(
        measured_at=datetime(2026, 9, 28, 12, 0, 0), temperature=22.0, humidity=80.0
    )
    assert (
        evaluate_suggested_action(snap_mold, config, safety_high, advice_dummy)
        == "dehumidify_or_heat"
    )

    # P2: Critical Temp (< 16 -> heating, > 28 -> cooling)
    snap_cold = AreaSnapshot(
        measured_at=datetime(2026, 9, 28, 12, 0, 0), temperature=14.0, humidity=50.0
    )
    assert (
        evaluate_suggested_action(snap_cold, config, safety_low, advice_dummy)
        == "heating"
    )

    snap_hot = AreaSnapshot(
        measured_at=datetime(2026, 9, 28, 12, 0, 0), temperature=30.0, humidity=50.0
    )
    assert (
        evaluate_suggested_action(snap_hot, config, safety_low, advice_dummy)
        == "cooling"
    )

    # P3: Ventilation advice -> ventilate
    snap_norm = AreaSnapshot(
        measured_at=datetime(2026, 9, 28, 12, 0, 0),
        temperature=22.0,
        humidity=55.0,
        co2_ppm=1200.0,
    )
    advice_vent = evaluate_advice(
        snap_norm, config, MoldRisk.LOW, Ventilation.RECOMMENDED
    )
    assert (
        evaluate_suggested_action(snap_norm, config, safety_low, advice_vent)
        == "ventilate"
    )

    # P4: Optimal comfort -> none
    snap_opt = AreaSnapshot(
        measured_at=datetime(2026, 9, 28, 12, 0, 0), temperature=21.0, humidity=50.0
    )
    assert (
        evaluate_suggested_action(snap_opt, config, safety_low, advice_dummy) == "none"
    )

    # P5: Monitor (e.g. slightly dry or transitional) -> monitor
    snap_mon = AreaSnapshot(
        measured_at=datetime(2026, 9, 28, 12, 0, 0), temperature=21.0, humidity=30.0
    )
    assert (
        evaluate_suggested_action(snap_mon, config, safety_low, advice_dummy)
        == "monitor"
    )

    # D16 check: HVAC being ON does not suppress suggested_action in engine
    snap_hvac_on = AreaSnapshot(
        measured_at=datetime(2026, 9, 28, 12, 0, 0),
        temperature=14.0,
        humidity=50.0,
        heating=HeatingState.ON,
    )
    assert (
        evaluate_suggested_action(snap_hvac_on, config, safety_low, advice_dummy)
        == "heating"
    )
