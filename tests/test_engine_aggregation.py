from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from custom_components.comfort_assistant.engine.aggregation import (
    CONFIDENCE_WEIGHTS,
    LEVEL_HYSTERESIS,
    LEVEL_THRESHOLDS,
    apply_safety_cap,
    calculate_confidence,
    calculate_raw_score,
    collect_issues,
    quantize_level,
    smooth_score,
)
from custom_components.comfort_assistant.engine.types import (
    AreaSnapshot,
    EngineConfig,
    ExpectedInputs,
    MoldRisk,
    OutdoorConditions,
    PillarResult,
    SafetyResult,
    ScoreLevel,
    Weights,
)

CONFIG = EngineConfig()

# Valori numerici attesi calcolati a mano dalle formule del prompt
# (sez. 6-7.9) e pinnati nei commenti dei singoli test.


def pillar(
    score: float | None,
    available: bool = True,
    status: str = "comfortable",
) -> PillarResult:
    return PillarResult(score=score, available=available, status=status, details={})


def safety(
    mold_risk: MoldRisk = MoldRisk.LOW,
    applied_cap: float | None = None,
    condensation_margin: float | None = None,
) -> SafetyResult:
    return SafetyResult(
        mold_risk=mold_risk,
        mold_exposure=0.0,
        condensation_margin=condensation_margin,
        applied_cap=applied_cap,
    )


def snapshot(
    temperature: float | None = 21.0,
    humidity: float | None = 50.0,
    co2_ppm: float | None = 600.0,
    outdoor: OutdoorConditions | None = None,
) -> AreaSnapshot:
    return AreaSnapshot(
        measured_at=datetime(2026, 9, 26, 12, 0, tzinfo=timezone.utc),
        temperature=temperature,
        humidity=humidity,
        co2_ppm=co2_ppm,
        outdoor=outdoor if outdoor is not None else OutdoorConditions(),
    )


class TestConstants:
    """Costanti del motore pinnate a D13 (non opzioni)."""

    def test_level_thresholds(self) -> None:
        assert LEVEL_THRESHOLDS == {
            ScoreLevel.EXCELLENT: 85.0,
            ScoreLevel.GOOD: 70.0,
            ScoreLevel.MODERATE: 50.0,
            ScoreLevel.POOR: 35.0,
        }

    def test_level_hysteresis(self) -> None:
        assert LEVEL_HYSTERESIS == 3.0

    def test_confidence_weights(self) -> None:
        assert CONFIDENCE_WEIGHTS == {
            "temperature": 0.35,
            "humidity": 0.35,
            "co2": 0.20,
            "outdoor": 0.10,
        }
        assert sum(CONFIDENCE_WEIGHTS.values()) == pytest.approx(1.0)


class TestRawScore:
    """Media pesata rinormalizzata sui pilastri disponibili (7.3)."""

    def test_renormalization(self) -> None:
        # (80 * 0.4 + 60 * 0.3) / 0.7 = 71.4286
        raw = calculate_raw_score(
            pillar(80.0), pillar(60.0), pillar(None, available=False), CONFIG
        )
        assert raw == pytest.approx(71.4286, abs=0.01)

    def test_all_pillars(self) -> None:
        # (80 * 0.4 + 60 * 0.3 + 90 * 0.3) / 1.0 = 77.0
        raw = calculate_raw_score(pillar(80.0), pillar(60.0), pillar(90.0), CONFIG)
        assert raw == pytest.approx(77.0, abs=0.01)

    def test_thermal_only(self) -> None:
        raw = calculate_raw_score(
            pillar(80.0),
            pillar(None, available=False),
            pillar(None, available=False),
            CONFIG,
        )
        assert raw == pytest.approx(80.0, abs=0.01)

    def test_air_only_is_none(self) -> None:
        # Mai uno score dalla sola CO2 (7.3).
        raw = calculate_raw_score(
            pillar(None, available=False),
            pillar(None, available=False),
            pillar(100.0, status="optimal"),
            CONFIG,
        )
        assert raw is None

    def test_zero_weights_is_none(self) -> None:
        config = EngineConfig(weights=Weights(thermal=0.0, humidity=0.0, air=0.0))
        raw = calculate_raw_score(pillar(80.0), pillar(60.0), pillar(90.0), config)
        assert raw is None


class TestSafetyCap:
    """Cap di sicurezza (7.4, passo 1)."""

    def test_cap_high(self) -> None:
        capped, cap = apply_safety_cap(100.0, safety(MoldRisk.HIGH, 34.0))
        assert capped == 34.0
        assert cap == 34.0

    def test_cap_medium(self) -> None:
        capped, cap = apply_safety_cap(90.0, safety(MoldRisk.MEDIUM, 69.0))
        assert capped == 69.0
        assert cap == 69.0

    def test_score_below_cap_unchanged(self) -> None:
        capped, cap = apply_safety_cap(50.0, safety(MoldRisk.LOW, None))
        assert capped == 50.0
        assert cap is None

    def test_none_score_returns_none_with_cap(self) -> None:
        capped, cap = apply_safety_cap(None, safety(MoldRisk.MEDIUM, 69.0))
        assert capped is None
        assert cap == 69.0


class TestCapAndLevel:
    """Pipeline cap -> livello sui casi del prompt (Fase 5)."""

    def test_raw_100_high_is_critical(self) -> None:
        capped, cap = apply_safety_cap(100.0, safety(MoldRisk.HIGH, 34.0))
        assert capped == 34.0
        assert quantize_level(capped, None, cap) == ScoreLevel.CRITICAL

    def test_raw_90_medium_is_moderate(self) -> None:
        capped, cap = apply_safety_cap(90.0, safety(MoldRisk.MEDIUM, 69.0))
        assert capped == 69.0
        assert quantize_level(capped, None, cap) == ScoreLevel.MODERATE


class TestConfidence:
    """Confidenza pesata sugli input attesi (7.6)."""

    def test_all_expected_present(self) -> None:
        expected = ExpectedInputs(temperature=True, humidity=True)
        assert calculate_confidence(snapshot(), expected) == pytest.approx(1.0)

    def test_co2_expected_missing(self) -> None:
        # 0.70 / 0.90 = 0.7778
        expected = ExpectedInputs(temperature=True, humidity=True, co2=True)
        result = calculate_confidence(snapshot(co2_ppm=None), expected)
        assert result == pytest.approx(0.7778, abs=0.01)

    def test_no_expected_uses_standard_set(self) -> None:
        # Set standard: T+RH 0.70, CO2 0.20, outdoor 0.10.
        # Con T+RH+CO2 presenti e outdoor assente: 0.90 / 1.0 = 0.90.
        assert calculate_confidence(snapshot(), ExpectedInputs()) == pytest.approx(
            0.90, abs=0.01
        )

    def test_no_expected_thermal_rh_only(self) -> None:
        # Solo T+RH presenti: 0.70 / 1.0 = 0.70.
        assert calculate_confidence(snapshot(co2_ppm=None), ExpectedInputs()) == (
            pytest.approx(0.70, abs=0.01)
        )

    def test_outdoor_requires_both_values(self) -> None:
        expected = ExpectedInputs(outdoor=True)
        assert calculate_confidence(snapshot(), expected) == 0.0
        partial = OutdoorConditions(temperature=15.0, humidity=None)
        assert calculate_confidence(snapshot(outdoor=partial), expected) == 0.0
        full = OutdoorConditions(temperature=15.0, humidity=60.0)
        assert calculate_confidence(snapshot(outdoor=full), expected) == pytest.approx(
            1.0
        )


class TestSmoothing:
    """Smoothing con tau asimmetrico e cap (7.4, passo 2)."""

    def test_first_evaluation(self) -> None:
        assert smooth_score(None, 71.0, None, None, CONFIG) == 71.0

    def test_dt_none_treated_as_first_evaluation(self) -> None:
        assert smooth_score(50.0, 71.0, None, None, CONFIG) == 71.0

    def test_dt_nonpositive_treated_as_first_evaluation(self) -> None:
        assert smooth_score(50.0, 71.0, timedelta(0), None, CONFIG) == 71.0
        assert smooth_score(50.0, 71.0, timedelta(minutes=-5), None, CONFIG) == 71.0

    def test_crash_uses_tau_down(self) -> None:
        # 100 + (1 - e^-1) * (50 - 100) = 68.3940
        smoothed = smooth_score(100.0, 50.0, timedelta(minutes=5), None, CONFIG)
        assert smoothed == pytest.approx(68.3940, abs=0.01)

    def test_rise_uses_tau_up(self) -> None:
        # 50 + (1 - e^(-5/20)) * (100 - 50) = 61.0600
        smoothed = smooth_score(50.0, 100.0, timedelta(minutes=5), None, CONFIG)
        assert smoothed == pytest.approx(61.0600, abs=0.01)

    def test_cap_applied_to_smoothed(self) -> None:
        # 80 + (1 - e^(-5/20)) * (100 - 80) = 84.4240 -> riclampato a 69.
        smoothed = smooth_score(80.0, 100.0, timedelta(minutes=5), 69.0, CONFIG)
        assert smoothed == pytest.approx(69.0, abs=0.01)

    def test_cap_release_gradual(self) -> None:
        # D14: cap rilasciato, recupero graduale dal valore capped.
        # 34 + (1 - e^-1) * (100 - 34) = 75.7200
        smoothed = smooth_score(34.0, 100.0, timedelta(minutes=20), None, CONFIG)
        assert smoothed == pytest.approx(75.7200, abs=0.01)
        # Dal livello CRITICAL (era HIGH con cap), risalita a GOOD.
        assert quantize_level(smoothed, ScoreLevel.CRITICAL) == ScoreLevel.GOOD


class TestQuantizeLevel:
    """Livelli con isteresi e tetto del cap (7.4-7.5)."""

    @pytest.mark.parametrize(
        "score, expected",
        [
            (90.0, ScoreLevel.EXCELLENT),
            (85.0, ScoreLevel.EXCELLENT),
            (75.0, ScoreLevel.GOOD),
            (70.0, ScoreLevel.GOOD),
            (55.0, ScoreLevel.MODERATE),
            (50.0, ScoreLevel.MODERATE),
            (40.0, ScoreLevel.POOR),
            (35.0, ScoreLevel.POOR),
            (30.0, ScoreLevel.CRITICAL),
        ],
    )
    def test_direct_assignment(self, score: float, expected: ScoreLevel) -> None:
        assert quantize_level(score, None) == expected

    def test_unknown_prior_is_direct(self) -> None:
        assert quantize_level(90.0, ScoreLevel.UNKNOWN) == ScoreLevel.EXCELLENT

    def test_up_requires_threshold_plus_hysteresis(self) -> None:
        # 71 resta MODERATE (serve >= 73); 73 sale.
        assert quantize_level(71.0, ScoreLevel.MODERATE) == ScoreLevel.MODERATE
        assert quantize_level(73.0, ScoreLevel.MODERATE) == ScoreLevel.GOOD

    def test_down_requires_below_threshold_minus_hysteresis(self) -> None:
        # 68 e 67 restano GOOD (serve < 67); 66 scende.
        assert quantize_level(68.0, ScoreLevel.GOOD) == ScoreLevel.GOOD
        assert quantize_level(67.0, ScoreLevel.GOOD) == ScoreLevel.GOOD
        assert quantize_level(66.0, ScoreLevel.GOOD) == ScoreLevel.MODERATE

    def test_flapping_around_70_no_changes(self) -> None:
        # 69.5-70.5 senza cambi, sia da MODERATE sia da GOOD.
        for score in (69.5, 70.5):
            assert quantize_level(score, ScoreLevel.MODERATE) == ScoreLevel.MODERATE
            assert quantize_level(score, ScoreLevel.GOOD) == ScoreLevel.GOOD

    def test_multiple_jumps_up(self) -> None:
        assert quantize_level(88.0, ScoreLevel.POOR) == ScoreLevel.EXCELLENT
        assert quantize_level(90.0, ScoreLevel.CRITICAL) == ScoreLevel.EXCELLENT

    def test_multiple_jumps_down(self) -> None:
        assert quantize_level(30.0, ScoreLevel.EXCELLENT) == ScoreLevel.CRITICAL

    def test_cap_ceiling_with_prior(self) -> None:
        # Livello GOOD + cap 69 e score 69 -> MODERATE: l'isteresi non aggira il cap.
        assert quantize_level(69.0, ScoreLevel.GOOD, 69.0) == ScoreLevel.MODERATE
        # Idem POOR + cap 34 -> CRITICAL.
        assert quantize_level(34.0, ScoreLevel.POOR, 34.0) == ScoreLevel.CRITICAL

    def test_cap_ceiling_hysteresis_cannot_override(self) -> None:
        # 88 da GOOD sarebbe EXCELLENT, ma il cap 69 lo limita a MODERATE.
        assert quantize_level(88.0, ScoreLevel.GOOD, 69.0) == ScoreLevel.MODERATE
        # 73 da MODERATE sarebbe GOOD, ma il cap 34 lo limita a CRITICAL.
        assert quantize_level(73.0, ScoreLevel.MODERATE, 34.0) == ScoreLevel.CRITICAL

    def test_custom_hysteresis(self) -> None:
        # Isteresi 0 = livelli diretti dal prior.
        assert quantize_level(71.0, ScoreLevel.MODERATE, hysteresis=0.0) == (
            ScoreLevel.GOOD
        )
        assert quantize_level(68.0, ScoreLevel.GOOD, hysteresis=0.0) == (
            ScoreLevel.MODERATE
        )


class TestCollectIssues:
    """Issues machine-readable nell'ordine stabile di 7.9."""

    def test_clean_area(self) -> None:
        issues = collect_issues(
            pillar(100.0, status="comfortable"),
            pillar(100.0, status="comfortable"),
            pillar(100.0, status="optimal"),
            safety(),
            CONFIG,
        )
        assert issues == []

    @pytest.mark.parametrize(
        "status, issue",
        [("cold", "thermal_cold"), ("hot", "thermal_hot")],
    )
    def test_thermal_issues(self, status: str, issue: str) -> None:
        issues = collect_issues(
            pillar(0.0, status=status),
            pillar(100.0, status="comfortable"),
            pillar(100.0, status="optimal"),
            safety(),
            CONFIG,
        )
        assert issues == [issue]

    def test_thermal_unavailable(self) -> None:
        issues = collect_issues(
            pillar(None, available=False, status="unknown"),
            pillar(100.0, status="comfortable"),
            pillar(100.0, status="optimal"),
            safety(),
            CONFIG,
        )
        assert issues == ["thermal_unavailable"]

    @pytest.mark.parametrize(
        "status, issue",
        [("dry", "humidity_dry"), ("humid", "humidity_humid")],
    )
    def test_humidity_issues(self, status: str, issue: str) -> None:
        issues = collect_issues(
            pillar(100.0, status="comfortable"),
            pillar(0.0, status=status),
            pillar(100.0, status="optimal"),
            safety(),
            CONFIG,
        )
        assert issues == [issue]

    def test_mold_issues(self) -> None:
        issues = collect_issues(
            pillar(100.0),
            pillar(100.0),
            pillar(100.0, status="optimal"),
            safety(MoldRisk.MEDIUM, 69.0),
            CONFIG,
        )
        assert issues == ["mold_risk_medium"]
        issues = collect_issues(
            pillar(100.0),
            pillar(100.0),
            pillar(100.0, status="optimal"),
            safety(MoldRisk.HIGH, 34.0),
            CONFIG,
        )
        assert issues == ["mold_risk_high"]

    def test_co2_issues(self) -> None:
        issues = collect_issues(
            pillar(100.0),
            pillar(100.0),
            pillar(50.0, status="high"),
            safety(),
            CONFIG,
        )
        assert issues == ["co2_high"]
        issues = collect_issues(
            pillar(100.0),
            pillar(100.0),
            pillar(20.0, status="critical"),
            safety(),
            CONFIG,
        )
        assert issues == ["co2_critical"]

    def test_condensation_risk(self) -> None:
        issues = collect_issues(
            pillar(100.0),
            pillar(100.0),
            pillar(100.0, status="optimal"),
            safety(condensation_margin=2.0),
            CONFIG,
        )
        assert issues == ["condensation_risk"]
        # Margine pari alla soglia: nessun issue (warning se margin < 3).
        issues = collect_issues(
            pillar(100.0),
            pillar(100.0),
            pillar(100.0, status="optimal"),
            safety(condensation_margin=3.0),
            CONFIG,
        )
        assert issues == []

    def test_condensation_threshold_from_config(self) -> None:
        config = EngineConfig(condensation_warning=5.0)
        issues = collect_issues(
            pillar(100.0),
            pillar(100.0),
            pillar(100.0, status="optimal"),
            safety(condensation_margin=4.0),
            config,
        )
        assert issues == ["condensation_risk"]

    def test_stable_order_with_multiple_issues(self) -> None:
        # Ordine stabile anche con più issue contemporanee
        # (thermal_unavailable esclude thermal_cold/hot: status "unknown").
        issues = collect_issues(
            pillar(None, available=False, status="unknown"),
            pillar(0.0, status="humid"),
            pillar(20.0, status="critical"),
            safety(MoldRisk.HIGH, 34.0, condensation_margin=1.0),
            CONFIG,
        )
        assert issues == [
            "thermal_unavailable",
            "humidity_humid",
            "mold_risk_high",
            "co2_critical",
            "condensation_risk",
        ]
