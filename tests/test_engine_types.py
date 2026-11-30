from __future__ import annotations

from datetime import timedelta

import pytest

from custom_components.comfort_assistant.engine.types import (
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


class TestWeights:
    """Test Weights dataclass."""

    def test_default_weights_sum_to_one(self):
        weights = Weights()
        assert abs(weights.thermal + weights.humidity + weights.air - 1.0) < 1e-9

    def test_custom_weights(self):
        weights = Weights(thermal=0.5, humidity=0.3, air=0.2)
        assert weights.thermal == 0.5
        assert weights.humidity == 0.3
        assert weights.air == 0.2


class TestExpectedInputs:
    """Test ExpectedInputs dataclass."""

    def test_defaults_all_false(self):
        expected = ExpectedInputs()
        assert expected.temperature is False
        assert expected.humidity is False
        assert expected.co2 is False
        assert expected.outdoor is False


class TestScoreLevel:
    """Test ScoreLevel enum."""

    def test_all_values(self):
        assert ScoreLevel.EXCELLENT == "excellent"
        assert ScoreLevel.GOOD == "good"
        assert ScoreLevel.MODERATE == "moderate"
        assert ScoreLevel.POOR == "poor"
        assert ScoreLevel.CRITICAL == "critical"
        assert ScoreLevel.UNKNOWN == "unknown"


class TestOutdoorConditions:
    """Test OutdoorConditions dataclass."""

    def test_defaults_none(self):
        outdoor = OutdoorConditions()
        assert outdoor.temperature is None
        assert outdoor.humidity is None

    def test_with_values(self):
        outdoor = OutdoorConditions(temperature=15.0, humidity=60.0)
        assert outdoor.temperature == 15.0
        assert outdoor.humidity == 60.0


class TestAreaSnapshot:
    """Test AreaSnapshot dataclass."""

    def test_required_measured_at(self):
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        snapshot = AreaSnapshot(measured_at=now)
        assert snapshot.measured_at == now
        assert snapshot.temperature is None
        assert snapshot.humidity is None
        assert snapshot.co2_ppm is None

    def test_with_all_fields(self):
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        outdoor = OutdoorConditions(temperature=10.0, humidity=50.0)
        snapshot = AreaSnapshot(
            measured_at=now,
            temperature=22.0,
            humidity=55.0,
            co2_ppm=800.0,
            window_state="open",
            window_open_for=timedelta(minutes=10),
            heating="on",
            cooling="off",
            dehumidification="off",
            presence=True,
            outdoor=outdoor,
        )
        assert snapshot.temperature == 22.0
        assert snapshot.humidity == 55.0
        assert snapshot.co2_ppm == 800.0


class TestEngineConfig:
    """Test EngineConfig dataclass with defaults from spec."""

    def test_thermal_defaults(self):
        config = EngineConfig()
        assert config.met == 1.0
        assert config.clo == 0.75
        assert config.min_comfortable_temp == 18.0
        assert config.max_comfortable_temp == 26.0
        assert config.band_margin == 6.0
        assert config.min_critical_temp == 16.0
        assert config.max_critical_temp == 28.0

    def test_humidity_defaults(self):
        config = EngineConfig()
        assert config.min_comfortable_hum == 40.0
        assert config.max_comfortable_hum == 60.0
        assert config.rh_floor == 20.0
        assert config.rh_ceiling == 85.0
        assert config.dp_floor == 5.0
        assert config.dp_optimal_min == 10.0
        assert config.dp_optimal_max == 16.0
        assert config.dp_ceiling == 24.0
        assert config.rh_dp_blend == 0.6
        assert config.condensation_warning == 3.0

    def test_air_defaults(self):
        config = EngineConfig()
        assert config.co2_optimal == 800.0
        assert config.co2_acceptable == 1000.0
        assert config.co2_high == 1500.0
        assert config.co2_poor == 2000.0
        assert config.co2_floor == 5000.0
        assert config.co2_ema_tau == timedelta(minutes=45)
        assert config.co2_advice_threshold == 1000.0

    def test_ventilation_defaults(self):
        config = EngineConfig()
        assert config.vent_tolerance == 1.5
        assert config.vent_min_hum == 60.0
        assert config.max_open_duration == timedelta(minutes=30)

    def test_mold_defaults(self):
        config = EngineConfig()
        assert config.mold_medium == 70.0
        assert config.mold_high == 75.0
        assert config.exposure_half_life == timedelta(hours=24)
        assert config.exposure_medium == 20.0
        assert config.exposure_high == 60.0
        assert config.exposure_hysteresis == 5.0
        assert config.max_accumulation_dt == timedelta(minutes=30)

    def test_aggregation_defaults(self):
        config = EngineConfig()
        assert config.weights.thermal == 0.40
        assert config.weights.humidity == 0.30
        assert config.weights.air == 0.30
        assert config.mold_cap_medium == 69.0
        assert config.mold_cap_high == 34.0

    def test_smoothing_defaults(self):
        config = EngineConfig()
        assert config.smoothing_tau_down == timedelta(minutes=5)
        assert config.smoothing_tau_up == timedelta(minutes=20)

    def test_confidence_defaults(self):
        config = EngineConfig()
        assert config.expected.temperature is False
        assert config.expected.humidity is False
        assert config.expected.co2 is False
        assert config.expected.outdoor is False

    def test_frozen(self):
        config = EngineConfig()
        with pytest.raises(AttributeError):
            config.met = 2.0


class TestEngineState:
    """Test EngineState dataclass."""

    def test_defaults(self):
        state = EngineState()
        assert state.mold_exposure == 0.0
        assert state.mold_risk is None
        assert state.co2_ema is None
        assert state.smoothed_score is None
        assert state.level is None
        assert state.last_evaluated_at is None

    def test_frozen(self):
        state = EngineState()
        with pytest.raises(AttributeError):
            state.mold_exposure = 1.0


class TestPillarResult:
    """Test PillarResult dataclass."""

    def test_creation(self):
        pillar = PillarResult(
            score=75.0,
            available=True,
            status="comfortable",
            details={"pmv": 0.2, "ppd": 6.0},
        )
        assert pillar.score == 75.0
        assert pillar.available is True
        assert pillar.status == "comfortable"
        assert pillar.details == {"pmv": 0.2, "ppd": 6.0}

    def test_frozen(self):
        pillar = PillarResult(score=50.0, available=True, status="ok", details={})
        with pytest.raises(AttributeError):
            pillar.score = 100.0


class TestSafetyResult:
    """Test SafetyResult dataclass."""

    def test_creation(self):
        from custom_components.comfort_assistant.engine.types import MoldRisk

        safety = SafetyResult(
            mold_risk=MoldRisk.MEDIUM,
            mold_exposure=25.0,
            condensation_margin=2.5,
            applied_cap=69.0,
        )
        assert safety.mold_risk == MoldRisk.MEDIUM
        assert safety.mold_exposure == 25.0
        assert safety.condensation_margin == 2.5
        assert safety.applied_cap == 69.0

    def test_frozen(self):
        from custom_components.comfort_assistant.engine.types import MoldRisk

        safety = SafetyResult(
            mold_risk=MoldRisk.LOW,
            mold_exposure=0.0,
            condensation_margin=None,
            applied_cap=None,
        )
        with pytest.raises(AttributeError):
            safety.mold_risk = MoldRisk.HIGH


class TestAreaEvaluation:
    """Test AreaEvaluation dataclass."""

    def test_creation_minimal(self):
        from custom_components.comfort_assistant.engine.types import (
            AreaAdvice,
            AreaAlerts,
            Level,
            MoldRisk,
            Ventilation,
            PillarResult,
            SafetyResult,
            ScoreLevel,
        )

        pillar = PillarResult(score=50.0, available=True, status="ok", details={})
        safety = SafetyResult(
            mold_risk=MoldRisk.LOW,
            mold_exposure=0.0,
            condensation_margin=None,
            applied_cap=None,
        )
        alerts = AreaAlerts(
            temperature=Level.OK,
            humidity=Level.OK,
            mold_risk=MoldRisk.OK,
            ventilation=Ventilation.OK,
        )
        advice = AreaAdvice(window_advice="ok")

        eval = AreaEvaluation(
            score=75,
            score_raw=80,
            level=ScoreLevel.GOOD,
            confidence=0.85,
            thermal=pillar,
            humidity=pillar,
            air_quality=pillar,
            safety=safety,
            alerts=alerts,
            advice=advice,
            suggested_action="none",
            issues=[],
            temperature_status="comfortable",
            humidity_status="comfortable",
            co2_status="optimal",
            ventilation_advice="neutral",
            absolute_humidity=8.5,
            dew_point=10.0,
            temperature_delta=2.0,
            humidity_absolute_delta=1.5,
            state=EngineState(),
        )
        assert eval.score == 75
        assert eval.level == ScoreLevel.GOOD
        assert eval.confidence == 0.85
