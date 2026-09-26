from __future__ import annotations

from datetime import timedelta

import pytest

from custom_components.comfort.engine.air_quality import (
    evaluate_air_quality,
    evaluate_co2_curve,
    update_co2_ema,
)
from custom_components.comfort.engine.legacy import evaluate_co2_status
from custom_components.comfort.engine.types import EngineConfig

CONFIG = EngineConfig()
TAU = CONFIG.co2_ema_tau  # 45 min

# Valori numerici attesi calcolati a mano dalla definizione di EMA
# (alpha = 1 - exp(-dt/tau)) e dalla curva CO2 a tratti del prompt (sez. 6).


class TestCO2Curve:
    """Punti di controllo e monotonia della curva CO2."""

    @pytest.mark.parametrize(
        "ppm, expected",
        [
            (0, 100.0),
            (400, 100.0),
            (800, 100.0),
            (900, 95.0),
            (1000, 90.0),
            (1250, 75.0),
            (1500, 60.0),
            (1750, 45.0),
            (2000, 30.0),
            (3500, 15.0),
            (5000, 0.0),
            (6000, 0.0),
        ],
    )
    def test_control_points(self, ppm: float, expected: float) -> None:
        assert evaluate_co2_curve(ppm, CONFIG) == pytest.approx(expected, abs=0.01)

    def test_monotonic(self) -> None:
        scores = [evaluate_co2_curve(ppm, CONFIG) for ppm in range(0, 10001, 50)]
        assert all(a >= b for a, b in zip(scores, scores[1:]))


class TestCO2EMA:
    """Regole None/dt dell'EMA."""

    def test_none_reading_keeps_prior(self) -> None:
        assert update_co2_ema(400.0, None, timedelta(minutes=5), TAU) == 400.0

    def test_first_eval_returns_reading(self) -> None:
        assert update_co2_ema(None, 1600.0, timedelta(minutes=5), TAU) == 1600.0

    def test_dt_none_returns_reading(self) -> None:
        assert update_co2_ema(400.0, 1600.0, None, TAU) == 1600.0

    def test_dt_nonpositive_returns_reading(self) -> None:
        assert update_co2_ema(400.0, 1600.0, timedelta(0), TAU) == 1600.0
        assert update_co2_ema(400.0, 1600.0, timedelta(minutes=-5), TAU) == 1600.0

    def test_step_after_tau(self) -> None:
        # 400 + (1 - e^-1) * 1200 = 1158.5447
        ema = update_co2_ema(400.0, 1600.0, TAU, TAU)
        assert ema == pytest.approx(1158.5447, abs=0.01)

    def test_step_after_three_tau(self) -> None:
        # 400 + (1 - e^-3) * 1200 = 1540.2555
        ema = update_co2_ema(400.0, 1600.0, 3 * TAU, TAU)
        assert ema == pytest.approx(1540.2555, abs=0.01)


class TestAirQualityPillar:
    """Pilastro = min(score_instant, score_EMA), status legacy invariato."""

    def test_unavailable_keeps_ema(self) -> None:
        result, ema = evaluate_air_quality(None, 400.0, timedelta(minutes=60), CONFIG)
        assert result.score is None
        assert result.available is False
        assert result.status == "unknown"
        assert result.details == {}
        assert ema == 400.0

    def test_first_eval(self) -> None:
        result, ema = evaluate_air_quality(400.0, None, None, CONFIG)
        assert ema == 400.0
        assert result.available is True
        assert result.status == "optimal"
        assert result.score == pytest.approx(100.0, abs=0.01)
        assert result.details["co2_instant"] == 400.0
        assert result.details["co2_ema"] == 400.0
        assert result.details["score_instant"] == pytest.approx(100.0, abs=0.01)
        assert result.details["score_ema"] == pytest.approx(100.0, abs=0.01)

    def test_dt_none_treated_as_first_eval(self) -> None:
        result, ema = evaluate_air_quality(1600.0, 400.0, None, CONFIG)
        assert ema == 1600.0
        assert result.score == pytest.approx(54.0, abs=0.01)

    def test_step_after_tau(self) -> None:
        _, ema0 = evaluate_air_quality(400.0, None, None, CONFIG)
        result, ema = evaluate_air_quality(1600.0, ema0, TAU, CONFIG)
        assert ema == pytest.approx(1158.5447, abs=0.01)
        assert result.details["co2_ema"] == pytest.approx(1158.5447, abs=0.01)
        # score_instant(1600) = 54; score_ema(1158.5447) = 90 - 0.06 * 158.5447
        assert result.details["score_instant"] == pytest.approx(54.0, abs=0.01)
        assert result.details["score_ema"] == pytest.approx(80.4873, abs=0.01)
        assert result.score == pytest.approx(54.0, abs=0.01)
        assert result.status == "critical"

    def test_step_after_three_tau(self) -> None:
        result, ema = evaluate_air_quality(1600.0, 400.0, 3 * TAU, CONFIG)
        assert ema == pytest.approx(1540.2555, abs=0.01)
        # score_ema(1540.2555) = 60 - 0.06 * 40.2555
        assert result.details["score_ema"] == pytest.approx(57.5847, abs=0.01)
        assert result.score == pytest.approx(54.0, abs=0.01)

    def test_spike_score_30_and_ema_recovery(self) -> None:
        # D24: baseline 400, spike 2000 ppm per 2 min -> score 30; rientro a
        # 400: istantaneo 100 ma EMA trattenuta ~466.5, con recupero graduale
        # nel valore EMA (lo score resta 100: curva piatta sotto 800).
        _, ema0 = evaluate_air_quality(400.0, None, None, CONFIG)
        spike, ema1 = evaluate_air_quality(2000.0, ema0, timedelta(minutes=2), CONFIG)
        # EMA = 400 + (1 - e^(-2/45)) * 1600 = 469.5540
        assert ema1 == pytest.approx(469.5540, abs=0.01)
        assert spike.details["score_instant"] == pytest.approx(30.0, abs=0.01)
        assert spike.details["score_ema"] == pytest.approx(100.0, abs=0.01)
        assert spike.score == pytest.approx(30.0, abs=0.01)

        back, ema2 = evaluate_air_quality(400.0, ema1, timedelta(minutes=2), CONFIG)
        # EMA = 469.5540 + (1 - e^(-2/45)) * (400 - 469.5540) = 466.5304
        assert ema2 == pytest.approx(466.5304, abs=0.01)
        assert back.details["score_instant"] == pytest.approx(100.0, abs=0.01)
        assert back.score == pytest.approx(100.0, abs=0.01)

        # Decadimento graduale dell'EMA verso 400.
        _, ema3 = evaluate_air_quality(400.0, ema2, TAU, CONFIG)
        # 466.5304 + (1 - e^-1) * (400 - 466.5304) = 424.4752
        assert ema3 == pytest.approx(424.4752, abs=0.01)
        _, ema4 = evaluate_air_quality(400.0, ema3, TAU, CONFIG)
        # 424.4752 + (1 - e^-1) * (400 - 424.4752) = 409.0039
        assert ema4 == pytest.approx(409.0039, abs=0.01)
        assert ema4 > 400.0

    def test_sustained_exposure_score_recovery(self) -> None:
        # D24: con esposizione sostenuta sopra 800 lo score resta penalizzato
        # dopo il rientro a 400, con recupero graduale (~45-90 min).
        _, ema0 = evaluate_air_quality(400.0, None, None, CONFIG)
        _, ema1 = evaluate_air_quality(1600.0, ema0, 3 * TAU, CONFIG)
        assert ema1 == pytest.approx(1540.2555, abs=0.01)

        result, ema2 = evaluate_air_quality(400.0, ema1, timedelta(minutes=10), CONFIG)
        # EMA = 1540.2555 + (1 - e^(-10/45)) * (400 - 1540.2555) = 1313.0452
        assert ema2 == pytest.approx(1313.0452, abs=0.01)
        assert result.details["score_instant"] == pytest.approx(100.0, abs=0.01)
        # score_ema(1313.0452) = 90 - 0.06 * 313.0452
        assert result.details["score_ema"] == pytest.approx(71.2173, abs=0.01)
        assert result.score == pytest.approx(71.2173, abs=0.01)

        result, ema3 = evaluate_air_quality(400.0, ema2, TAU, CONFIG)
        # EMA = 1313.0452 + (1 - e^-1) * (400 - 1313.0452) = 735.8906
        assert ema3 == pytest.approx(735.8906, abs=0.01)
        assert result.score == pytest.approx(100.0, abs=0.01)

    def test_co2_none_holds_then_resumes(self) -> None:
        # 7.7: EMA ferma durante il buco (nessun decadimento artificiale),
        # alla ripresa la lettura fresca domina (alpha sul dt reale).
        _, ema0 = evaluate_air_quality(400.0, None, None, CONFIG)
        _, ema1 = evaluate_air_quality(None, ema0, timedelta(minutes=60), CONFIG)
        assert ema1 == 400.0
        result, ema2 = evaluate_air_quality(1600.0, ema1, timedelta(minutes=60), CONFIG)
        # alpha = 1 - e^(-60/45) = 0.7364; EMA = 400 + 0.7364 * 1200 = 1283.6834
        assert ema2 == pytest.approx(1283.6834, abs=0.01)
        assert result.details["co2_ema"] == pytest.approx(1283.6834, abs=0.01)
        assert result.details["score_instant"] == pytest.approx(54.0, abs=0.01)
        assert result.score == pytest.approx(54.0, abs=0.01)


class TestCO2Status:
    """Lo status del pilastro resta quello del legacy evaluate_co2_status."""

    @pytest.mark.parametrize(
        "ppm, expected",
        [
            (799.0, "optimal"),
            (800.0, "acceptable"),
            (1000.0, "acceptable"),
            (1001.0, "high"),
            (1500.0, "high"),
            (1501.0, "critical"),
        ],
    )
    def test_matches_legacy(self, ppm: float, expected: str) -> None:
        result, _ = evaluate_air_quality(ppm, None, None, CONFIG)
        assert result.status == expected
        assert result.status == evaluate_co2_status(ppm)
