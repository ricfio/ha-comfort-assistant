from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from custom_components.comfort_assistant.engine.safety import (
    evaluate_safety,
    update_mold_exposure,
)
from custom_components.comfort_assistant.engine.types import (
    EngineConfig,
    EngineState,
    MoldRisk,
)

CONFIG = EngineConfig()


class TestUpdateMoldExposure:
    def test_decay_half_life_24h(self) -> None:
        # E=40 dopo 24 h senza letture: 40*exp(-ln2*24/24) = 20
        e = update_mold_exposure(40.0, None, timedelta(hours=24), CONFIG)
        assert e == pytest.approx(20.0, abs=1e-9)

    def test_decay_uses_real_dt_not_capped(self) -> None:
        # RH assente, dt 12 h: 40*2^-0.5 ~= 28.28 (con decay troncato a 30 min: ~39.43)
        e = update_mold_exposure(40.0, None, timedelta(hours=12), CONFIG)
        assert e == pytest.approx(40.0 * 2.0**-0.5, abs=1e-9)

    def test_accumulation_capped_at_30_min(self) -> None:
        # dt 12 h con RH 90%: accum = max(0, 90-70) * min(12h, 30min) = 20 * 0.5 = 10
        e = update_mold_exposure(0.0, 90.0, timedelta(hours=12), CONFIG)
        assert e == pytest.approx(10.0)

    def test_accumulation_adds_to_decayed(self) -> None:
        # prior 40, dt 1 h, RH 80: decayed = 40*2^(-1/24) ~= 38.86; accum = 10*0.5 = 5
        e = update_mold_exposure(40.0, 80.0, timedelta(hours=1), CONFIG)
        assert e == pytest.approx(40.0 * 2.0 ** (-1 / 24) + 5.0, abs=1e-9)

    def test_dt_none_returns_prior(self) -> None:
        assert update_mold_exposure(40.0, 90.0, None, CONFIG) == 40.0

    def test_dt_zero_or_negative_returns_prior(self) -> None:
        assert update_mold_exposure(40.0, 90.0, timedelta(0), CONFIG) == 40.0
        assert update_mold_exposure(40.0, 90.0, timedelta(hours=-1), CONFIG) == 40.0

    def test_rh_below_medium_no_accumulation(self) -> None:
        # RH 60 < mold_medium 70: solo decadimento
        e = update_mold_exposure(40.0, 60.0, timedelta(hours=1), CONFIG)
        assert e == pytest.approx(40.0 * 2.0 ** (-1 / 24), abs=1e-9)


class TestHourlySequence:
    def test_rh_80_hourly_reaches_medium_exposure_within_5h(self) -> None:
        # D20: RH 80% a step orari, accum troncato a 30 min -> 5 %·h/step.
        # E: 5, 9.86, 14.58, 19.16, 23.62 -> E >= 20 solo allo step 5.
        exposure = 0.0
        expected = [5.0, 9.86, 14.58, 19.16, 23.62]
        for step, exp_value in enumerate(expected, start=1):
            exposure = update_mold_exposure(exposure, 80.0, timedelta(hours=1), CONFIG)
            assert exposure == pytest.approx(exp_value, abs=0.01), f"step {step}"
        assert exposure >= CONFIG.exposure_medium

    def test_rh_80_hourly_risk_medium_immediately(self) -> None:
        # RH 80 > mold_high 75: fast path -> MEDIUM dal primo step (D15)
        result = evaluate_safety(None, 80.0, EngineState(), timedelta(hours=1), CONFIG)
        assert result.mold_risk == MoldRisk.MEDIUM
        assert result.mold_exposure == pytest.approx(5.0, abs=0.01)

    def test_rh_76_medium_immediate_never_high(self) -> None:
        # RH 76%: MEDIUM immediato (fast path) e mai HIGH da solo (D15):
        # 10 step orari -> E ~= 26.4 < 60
        state = EngineState()
        result = evaluate_safety(None, 76.0, state, timedelta(0), CONFIG)
        assert result.mold_risk == MoldRisk.MEDIUM
        for _ in range(10):
            state = replace(
                state,
                mold_exposure=result.mold_exposure,
                mold_risk=result.mold_risk,
            )
            result = evaluate_safety(None, 76.0, state, timedelta(hours=1), CONFIG)
            assert result.mold_risk == MoldRisk.MEDIUM
        assert result.mold_exposure == pytest.approx(26.44, abs=0.1)


class TestHysteresis:
    def test_high_to_medium_below_55(self) -> None:
        # prior HIGH, E=60 -> dt 24h: E=30; discesa: 30 < 55 -> MEDIUM
        state = EngineState(mold_exposure=60.0, mold_risk=MoldRisk.HIGH)
        result = evaluate_safety(None, None, state, timedelta(hours=24), CONFIG)
        assert result.mold_risk == MoldRisk.MEDIUM
        assert result.mold_exposure == pytest.approx(30.0, abs=1e-9)
        assert result.applied_cap == CONFIG.mold_cap_medium

    def test_high_stays_at_or_above_55(self) -> None:
        # prior HIGH, E=60 -> dt 1h: E=58.29 >= 55 -> resta HIGH
        state = EngineState(mold_exposure=60.0, mold_risk=MoldRisk.HIGH)
        result = evaluate_safety(None, None, state, timedelta(hours=1), CONFIG)
        assert result.mold_risk == MoldRisk.HIGH
        assert result.mold_exposure == pytest.approx(58.29, abs=0.01)
        assert result.applied_cap == CONFIG.mold_cap_high

    def test_high_to_low_below_15_without_fast_path(self) -> None:
        # prior HIGH, E=20 -> dt 24h: E=10 < 15 e niente fast path -> LOW
        state = EngineState(mold_exposure=20.0, mold_risk=MoldRisk.HIGH)
        result = evaluate_safety(None, None, state, timedelta(hours=24), CONFIG)
        assert result.mold_risk == MoldRisk.LOW
        assert result.applied_cap is None

    def test_medium_to_low_below_15(self) -> None:
        state = EngineState(mold_exposure=20.0, mold_risk=MoldRisk.MEDIUM)
        result = evaluate_safety(None, None, state, timedelta(hours=24), CONFIG)
        assert result.mold_risk == MoldRisk.LOW
        assert result.applied_cap is None

    def test_medium_stays_between_15_and_20(self) -> None:
        # prior MEDIUM, E=20 -> dt 8h: E=15.87; discesa: 15.87 >= 15 -> resta MEDIUM
        state = EngineState(mold_exposure=20.0, mold_risk=MoldRisk.MEDIUM)
        result = evaluate_safety(None, None, state, timedelta(hours=8), CONFIG)
        assert result.mold_risk == MoldRisk.MEDIUM
        assert result.mold_exposure == pytest.approx(15.87, abs=0.01)

    def test_high_descent_to_low_blocked_by_fast_path(self) -> None:
        # prior HIGH, E=14 (<15) ma RH 76 > mold_high: fast path blocca la discesa a LOW
        state = EngineState(mold_exposure=14.0, mold_risk=MoldRisk.HIGH)
        result = evaluate_safety(None, 76.0, state, timedelta(0), CONFIG)
        assert result.mold_risk == MoldRisk.MEDIUM


class TestRiskTargets:
    def test_high_reached_by_integral(self) -> None:
        # prior MEDIUM E=60, RH 80, dt 1h: E = 58.29 + 5 = 63.29 >= 60 -> HIGH
        state = EngineState(mold_exposure=60.0, mold_risk=MoldRisk.MEDIUM)
        result = evaluate_safety(None, 80.0, state, timedelta(hours=1), CONFIG)
        assert result.mold_risk == MoldRisk.HIGH
        assert result.applied_cap == CONFIG.mold_cap_high

    def test_medium_reached_by_integral_without_fast_path(self) -> None:
        # prior LOW E=20, RH 72 (<75), dt 1h: E = 19.43 + 1 = 20.43 >= 20 -> MEDIUM
        state = EngineState(mold_exposure=20.0, mold_risk=MoldRisk.LOW)
        result = evaluate_safety(None, 72.0, state, timedelta(hours=1), CONFIG)
        assert result.mold_risk == MoldRisk.MEDIUM
        assert result.applied_cap == CONFIG.mold_cap_medium

    def test_low_baseline(self) -> None:
        # E basso, niente fast path -> LOW, cap None
        result = evaluate_safety(None, 50.0, EngineState(), timedelta(hours=1), CONFIG)
        assert result.mold_risk == MoldRisk.LOW
        assert result.applied_cap is None
        assert result.mold_exposure == 0.0


class TestFirstEvaluation:
    def test_no_rh_low(self) -> None:
        # D23: prima valutazione senza RH -> LOW
        result = evaluate_safety(None, None, EngineState(), None, CONFIG)
        assert result.mold_risk == MoldRisk.LOW
        assert result.mold_exposure == 0.0
        assert result.applied_cap is None

    def test_rh_present_low_risk(self) -> None:
        result = evaluate_safety(None, 50.0, EngineState(), None, CONFIG)
        assert result.mold_risk == MoldRisk.LOW

    def test_rh_present_high_fast_path(self) -> None:
        # prima valutazione con RH 80: fast path -> MEDIUM anche con E=0
        result = evaluate_safety(None, 80.0, EngineState(), None, CONFIG)
        assert result.mold_risk == MoldRisk.MEDIUM
        assert result.mold_exposure == 0.0  # dt None -> nessun accumulo
        assert result.applied_cap == CONFIG.mold_cap_medium


class TestCondensationMargin:
    def test_margin_with_psychrometrics_dew_point(self) -> None:
        # 22C/50%: dp 11.09 -> margin 10.91; 20C/100%: dp 20.00 -> margin 0.0
        state = EngineState()
        r1 = evaluate_safety(22.0, 50.0, state, None, CONFIG)
        assert r1.condensation_margin == 10.91
        r2 = evaluate_safety(20.0, 100.0, state, None, CONFIG)
        assert r2.condensation_margin == 0.0

    def test_margin_none_without_t_or_rh(self) -> None:
        state = EngineState()
        r = evaluate_safety(None, 50.0, state, None, CONFIG)
        assert r.condensation_margin is None
        r = evaluate_safety(22.0, None, state, None, CONFIG)
        assert r.condensation_margin is None
        r = evaluate_safety(None, None, state, None, CONFIG)
        assert r.condensation_margin is None
