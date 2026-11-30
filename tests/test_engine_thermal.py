from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.comfort_assistant.engine.thermal import (
    calculate_ppd,
    calculate_pmv,
    evaluate_thermal,
)
from custom_components.comfort_assistant.engine.types import EngineConfig

CONFIG = EngineConfig()

# Fonte dei valori di riferimento: pythermalcomfort 4.6.0, pmv_ppd_iso con
# model="7730-2005" (ISO 7730:2005 Annex D), tr=ta, vr=0, wme=0,
# round_output=False, verificati offline in un ambiente temporaneo (mai
# importato dai test). Le piccole differenze residue (~0.003 PMV) derivano
# dalla formula di pressione di vapore (Magnus vs Antoine) e dalla
# tolleranza di convergenza di tcl.
ISO_7730_POINTS: list[tuple[float, float, float, float, float, float]] = [
    (22.0, 50.0, 1.0, 0.75, -0.80440, 18.64332),
    (26.0, 50.0, 1.0, 0.5, 0.02905, 5.01747),
    (17.0, 50.0, 1.0, 1.0, -1.68096, 60.72976),
    (30.0, 60.0, 1.0, 0.5, 1.67720, 60.52749),
    (24.0, 50.0, 1.0, 0.5, -0.74280, 16.61718),
    (28.0, 50.0, 1.0, 0.5, 0.79932, 18.47006),
    (32.0, 50.0, 1.0, 0.5, 2.32065, 88.88914),
    (20.0, 50.0, 1.2, 0.5, -1.43394, 47.32862),
]


class TestPMVPPDReference:
    """PMV/PPD pinnati contro la reference ISO 7730:2005."""

    @pytest.mark.parametrize(
        "ta, rh, met, clo, oracle_pmv, oracle_ppd", ISO_7730_POINTS
    )
    def test_matches_iso_7730_reference(
        self,
        ta: float,
        rh: float,
        met: float,
        clo: float,
        oracle_pmv: float,
        oracle_ppd: float,
    ) -> None:
        pmv = calculate_pmv(ta, rh, met, clo)
        ppd = calculate_ppd(pmv)
        assert pmv == pytest.approx(oracle_pmv, abs=0.01)
        assert ppd == pytest.approx(oracle_ppd, abs=0.5)


class TestPPD:
    def test_ppd_at_zero_is_five(self) -> None:
        # PPD(0) = 100 - 95*exp(0) = 5, minimo teorico (ISO 7730)
        assert calculate_ppd(0.0) == 5.0

    def test_ppd_at_clamped_extremes(self) -> None:
        # PPD(+-3) = 100 - 95*exp(-0.03353*81 - 0.2179*9) ~= 99.11
        assert calculate_ppd(3.0) == pytest.approx(99.0, abs=0.5)
        assert calculate_ppd(-3.0) == pytest.approx(99.0, abs=0.5)

    def test_ppd_clamps_pmv(self) -> None:
        assert calculate_ppd(10.0) == calculate_ppd(3.0)
        assert calculate_ppd(-10.0) == calculate_ppd(-3.0)


class TestMonotonicity:
    def test_warmer_is_less_comfortable_at_clo_05(self) -> None:
        # PMV cresce con T (24 <= 28 <= 32), lo score decresce
        pmvs = [calculate_pmv(t, 50.0, 1.0, 0.5) for t in (24.0, 28.0, 32.0)]
        assert pmvs[0] <= pmvs[1] <= pmvs[2]
        scores = [
            evaluate_thermal(t, 50.0, replace(CONFIG, clo=0.5)).score
            for t in (24.0, 28.0, 32.0)
        ]
        assert scores[0] >= scores[1] >= scores[2]


class TestScoreBounds:
    @pytest.mark.parametrize(
        "ta, rh",
        [
            (18.0, 30.0),
            (22.0, 50.0),
            (26.0, 60.0),
            (17.0, 50.0),
            (30.0, 60.0),
            (32.0, 50.0),
            (10.0, 80.0),
            (35.0, 20.0),
        ],
    )
    def test_score_always_in_0_100(self, ta: float, rh: float) -> None:
        score = evaluate_thermal(ta, rh, CONFIG).score
        assert score is not None
        assert 0.0 <= score <= 100.0


class TestBandFallback:
    def test_comfort_band_scores_100(self) -> None:
        assert evaluate_thermal(18.0, None, CONFIG).score == 100.0
        assert evaluate_thermal(26.0, None, CONFIG).score == 100.0

    def test_zero_at_and_beyond_margins(self) -> None:
        assert evaluate_thermal(12.0, None, CONFIG).score == 0.0
        assert evaluate_thermal(11.0, None, CONFIG).score == 0.0
        assert evaluate_thermal(32.0, None, CONFIG).score == 0.0
        assert evaluate_thermal(33.0, None, CONFIG).score == 0.0

    def test_linear_midpoints_score_50(self) -> None:
        # 15 = 18 - 3 (a meta' strada verso il margine 12) -> 50; 29 -> 50
        assert evaluate_thermal(15.0, None, CONFIG).score == 50.0
        assert evaluate_thermal(29.0, None, CONFIG).score == 50.0

    def test_band_details_model(self) -> None:
        result = evaluate_thermal(22.0, None, CONFIG)
        assert result.details == {"model": "band"}


class TestLadder:
    def test_full_inputs_use_pmv(self) -> None:
        result = evaluate_thermal(22.0, 50.0, CONFIG)
        assert result.available is True
        assert result.score is not None
        assert result.details["model"] == "pmv"
        assert "pmv" in result.details
        assert "ppd" in result.details

    def test_only_temperature_uses_band(self) -> None:
        result = evaluate_thermal(22.0, None, CONFIG)
        assert result.available is True
        assert result.score is not None
        assert result.details["model"] == "band"

    def test_only_humidity_unavailable(self) -> None:
        result = evaluate_thermal(None, 50.0, CONFIG)
        assert result.available is False
        assert result.score is None
        assert result.status == "unknown"

    def test_no_inputs_unavailable(self) -> None:
        result = evaluate_thermal(None, None, CONFIG)
        assert result.available is False
        assert result.score is None
        assert result.status == "unknown"


class TestTemperatureStatus:
    def test_status_follows_comfort_band(self) -> None:
        # Semantica legacy invariata (banda 18/26 configurabile)
        assert evaluate_thermal(17.0, 50.0, CONFIG).status == "cold"
        assert evaluate_thermal(18.0, 50.0, CONFIG).status == "comfortable"
        assert evaluate_thermal(26.0, 50.0, CONFIG).status == "comfortable"
        assert evaluate_thermal(27.0, 50.0, CONFIG).status == "hot"
        assert evaluate_thermal(15.0, None, CONFIG).status == "cold"
        assert evaluate_thermal(29.0, None, CONFIG).status == "hot"


class TestSanity:
    """Sanity di massima, non sostitutivi dei punti di reference."""

    def test_neutral_26_clo_05(self) -> None:
        result = evaluate_thermal(26.0, 50.0, replace(CONFIG, clo=0.5, met=1.0))
        assert result.details["pmv"] == pytest.approx(0.0, abs=0.05)

    def test_cold_17_clo_1(self) -> None:
        result = evaluate_thermal(17.0, 50.0, replace(CONFIG, clo=1.0))
        assert result.details["pmv"] < -1.0

    def test_hot_30_clo_05(self) -> None:
        result = evaluate_thermal(30.0, 60.0, replace(CONFIG, clo=0.5))
        assert result.details["pmv"] > 1.0
