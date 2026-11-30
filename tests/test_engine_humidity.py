from __future__ import annotations

import pytest

from custom_components.comfort_assistant.engine.humidity import (
    evaluate_dp_score,
    evaluate_humidity,
    evaluate_rh_score,
)
from custom_components.comfort_assistant.engine.types import EngineConfig

CONFIG = EngineConfig()


class TestRHCurve:
    """Curva RH: 0 a <=20, 100 su [40,60], 0 a >=85, lineare (30->50, 70->60, 75->40)."""

    def test_zero_at_floor_and_below(self) -> None:
        assert evaluate_rh_score(20.0, CONFIG) == 0.0
        assert evaluate_rh_score(10.0, CONFIG) == 0.0
        assert evaluate_rh_score(0.0, CONFIG) == 0.0

    def test_hundred_on_comfort_band(self) -> None:
        assert evaluate_rh_score(40.0, CONFIG) == 100.0
        assert evaluate_rh_score(50.0, CONFIG) == 100.0
        assert evaluate_rh_score(60.0, CONFIG) == 100.0

    def test_zero_at_ceiling_and_above(self) -> None:
        assert evaluate_rh_score(85.0, CONFIG) == 0.0
        assert evaluate_rh_score(90.0, CONFIG) == 0.0
        assert evaluate_rh_score(100.0, CONFIG) == 0.0

    def test_pinned_linear_points(self) -> None:
        # 30 = midpoint 20->40 -> 50; 70 -> 100*(85-70)/25 = 60; 75 -> 40
        assert evaluate_rh_score(30.0, CONFIG) == 50.0
        assert evaluate_rh_score(70.0, CONFIG) == 60.0
        assert evaluate_rh_score(75.0, CONFIG) == 40.0


class TestDPCurve:
    """Curva DP: 0 a <=5, 100 su [10,16], 0 a >=24, lineare (20->50)."""

    def test_zero_at_floor_and_below(self) -> None:
        assert evaluate_dp_score(5.0, CONFIG) == 0.0
        assert evaluate_dp_score(3.0, CONFIG) == 0.0

    def test_hundred_on_optimal_band(self) -> None:
        assert evaluate_dp_score(10.0, CONFIG) == 100.0
        assert evaluate_dp_score(13.0, CONFIG) == 100.0
        assert evaluate_dp_score(16.0, CONFIG) == 100.0

    def test_zero_at_ceiling_and_above(self) -> None:
        assert evaluate_dp_score(24.0, CONFIG) == 0.0
        assert evaluate_dp_score(26.0, CONFIG) == 0.0

    def test_pinned_linear_point(self) -> None:
        # 20 -> 100*(24-20)/8 = 50
        assert evaluate_dp_score(20.0, CONFIG) == 50.0


class TestBlend:
    def test_comfort_blend_scores_100(self) -> None:
        # 22C/50%: rh_score 100 (in banda); dp 11.09 -> 100; blend = 0.6*100+0.4*100
        result = evaluate_humidity(22.0, 50.0, CONFIG)
        assert result.score == 100.0

    @pytest.mark.parametrize(
        "temperature, humidity, rh_score, dp_score, blend",
        [
            # 20C/RH 100%: dp = 20.00 esatto -> dp 50; rh 0 (>=85); blend = 0.4*50
            (20.0, 100.0, 0.0, 50.0, 20.0),
            # 40C/RH 60%: dp 30.72 -> 0 (>=24); rh 100; blend = 0.6*100
            (40.0, 60.0, 100.0, 0.0, 60.0),
        ],
    )
    def test_blend_weighting_hand_computed(
        self,
        temperature: float,
        humidity: float,
        rh_score: float,
        dp_score: float,
        blend: float,
    ) -> None:
        result = evaluate_humidity(temperature, humidity, CONFIG)
        assert result.details["rh_score"] == rh_score
        assert result.details["dp_score"] == dp_score
        assert result.score == blend


class TestLadder:
    def test_full_inputs_use_blend(self) -> None:
        result = evaluate_humidity(22.0, 50.0, CONFIG)
        assert result.available is True
        assert result.score is not None
        assert result.details["model"] == "rh_dp"
        assert result.details["dew_point"] == 11.09
        assert result.details["rh_score"] == 100.0
        assert result.details["dp_score"] == 100.0

    def test_only_humidity_uses_rh_curve(self) -> None:
        result = evaluate_humidity(None, 50.0, CONFIG)
        assert result.available is True
        assert result.score == 100.0
        assert result.details["model"] == "rh_only"
        assert result.details["dew_point"] is None
        assert result.details["dp_score"] is None
        assert result.details["rh_score"] == 100.0

    def test_only_temperature_unavailable(self) -> None:
        result = evaluate_humidity(22.0, None, CONFIG)
        assert result.available is False
        assert result.score is None
        assert result.status == "unknown"

    def test_no_inputs_unavailable(self) -> None:
        result = evaluate_humidity(None, None, CONFIG)
        assert result.available is False
        assert result.score is None
        assert result.status == "unknown"

    def test_details_keys_always_present_when_available(self) -> None:
        # D21: chiavi sempre presenti dew_point, rh_score, dp_score + model
        for result in (
            evaluate_humidity(22.0, 50.0, CONFIG),
            evaluate_humidity(None, 50.0, CONFIG),
        ):
            assert set(result.details) == {
                "dew_point",
                "rh_score",
                "dp_score",
                "model",
            }


class TestHumidityStatus:
    def test_status_follows_comfort_band(self) -> None:
        # Semantica legacy invariata (banda 40/60 configurabile)
        assert evaluate_humidity(22.0, 39.0, CONFIG).status == "dry"
        assert evaluate_humidity(22.0, 40.0, CONFIG).status == "comfortable"
        assert evaluate_humidity(22.0, 60.0, CONFIG).status == "comfortable"
        assert evaluate_humidity(22.0, 61.0, CONFIG).status == "humid"
        assert evaluate_humidity(None, 45.0, CONFIG).status == "comfortable"
        assert evaluate_humidity(None, 30.0, CONFIG).status == "dry"
        assert evaluate_humidity(None, 70.0, CONFIG).status == "humid"
