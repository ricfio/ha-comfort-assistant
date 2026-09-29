from __future__ import annotations

from datetime import datetime, timezone, timedelta
import pytest

from custom_components.comfort.engine import (
    evaluate,
    AreaSnapshot,
    EngineConfig,
    EngineState,
    ScoreLevel,
    MoldRisk,
    OutdoorConditions,
)
from custom_components.comfort.engine.legacy import (
    evaluate_temperature_status,
    evaluate_humidity_status,
    evaluate_co2_status,
    evaluate_ventilation_advice,
)


CONFIG = EngineConfig()
NOW = datetime(2026, 9, 29, 12, 0, 0, tzinfo=timezone.utc)


class TestEngineEvaluateScenarios:
    def test_scenario_ideal_room(self) -> None:
        """Stanza ideale: T 21°C, RH 50%, CO2 650 ppm -> score alto, EXCELLENT/GOOD, senza issue."""
        snapshot = AreaSnapshot(
            measured_at=NOW,
            temperature=21.0,
            humidity=50.0,
            co2_ppm=650.0,
        )
        evaluation = evaluate(snapshot, CONFIG)
        assert evaluation.score is not None
        assert evaluation.score >= 80
        assert evaluation.level in (ScoreLevel.EXCELLENT, ScoreLevel.GOOD)
        assert evaluation.thermal.available is True
        assert evaluation.humidity.available is True
        assert evaluation.air_quality.available is True
        assert evaluation.safety.mold_risk == MoldRisk.LOW
        assert evaluation.issues == []

    def test_scenario_cold_room(self) -> None:
        """Stanza fredda: T 14°C, RH 50% -> thermal cold, suggested_action heating, issue thermal_cold."""
        snapshot = AreaSnapshot(
            measured_at=NOW,
            temperature=14.0,
            humidity=50.0,
        )
        evaluation = evaluate(snapshot, CONFIG)
        assert evaluation.temperature_status == "cold"
        assert evaluation.suggested_action == "heating"
        assert "thermal_cold" in evaluation.issues

    def test_scenario_humid_mold_over_time(self) -> None:
        """Stanza umida nel tempo: RH 85% a step orari -> accumulo muffa (D4).

        Prima valutazione (dt None): nessun accumulo, fast path -> MEDIUM (D15).
        Step successivi: accum = max(0, 85-70) * min(1h, 30min) = 7.5 %·h/step,
        l'esposizione cresce e raggiunge la soglia MEDIUM (20 %·h) via integrale.
        """
        state = EngineState()
        t = NOW
        # Step 1: dt None -> esposizione 0, fast path (85 > 75) -> MEDIUM
        ev = evaluate(
            AreaSnapshot(measured_at=t, temperature=22.0, humidity=85.0), CONFIG, state
        )
        assert ev.safety.mold_exposure == 0.0
        assert ev.safety.mold_risk == MoldRisk.MEDIUM
        state = ev.state

        exposure_seen = [ev.safety.mold_exposure]
        for _ in range(4):
            t += timedelta(hours=1)
            ev = evaluate(
                AreaSnapshot(measured_at=t, temperature=22.0, humidity=85.0),
                CONFIG,
                state,
            )
            assert ev.safety.mold_exposure > exposure_seen[-1]
            assert ev.safety.mold_risk == MoldRisk.MEDIUM
            exposure_seen.append(ev.safety.mold_exposure)
            state = ev.state

        # Step 4: E ~= 28.74 >= exposure_medium
        assert exposure_seen[-1] >= CONFIG.exposure_medium
        assert exposure_seen[-1] == pytest.approx(28.74, abs=0.05)

    def test_scenario_high_co2(self) -> None:
        """CO2 alta: 2200 ppm -> air quality critical / high."""
        snapshot = AreaSnapshot(
            measured_at=NOW,
            temperature=21.0,
            humidity=50.0,
            co2_ppm=2200.0,
        )
        evaluation = evaluate(snapshot, CONFIG)
        assert evaluation.air_quality.available is True
        assert evaluation.co2_status == "critical"
        assert "co2_critical" in evaluation.issues or "co2_high" in evaluation.issues

    def test_scenario_missing_sensors(self) -> None:
        """Sensori mancanti (solo temperatura): humidity e co2 None -> fallback banda, confidenza ridotta."""
        snapshot = AreaSnapshot(
            measured_at=NOW,
            temperature=22.0,
            humidity=None,
            co2_ppm=None,
        )
        evaluation = evaluate(snapshot, CONFIG)
        assert evaluation.thermal.available is True
        assert evaluation.thermal.details["model"] == "band"
        assert evaluation.humidity.available is False
        assert evaluation.air_quality.available is False
        assert evaluation.confidence < 1.0
        assert evaluation.score is not None

    def test_scenario_all_absent(self) -> None:
        """Tutto assente: score None, livello UNKNOWN."""
        snapshot = AreaSnapshot(
            measured_at=NOW,
            temperature=None,
            humidity=None,
            co2_ppm=None,
        )
        evaluation = evaluate(snapshot, CONFIG)
        assert evaluation.score is None
        assert evaluation.score_raw is None
        assert evaluation.level == ScoreLevel.UNKNOWN
        assert evaluation.confidence == 0.0


class TestEngineEvaluateDeterminism:
    def test_determinism_and_dt_zero(self) -> None:
        """Verifica che chiamate multiple con identico snapshot/state diano lo stesso risultato, e che dt <= 0 sia gestito."""
        snapshot = AreaSnapshot(
            measured_at=NOW,
            temperature=21.0,
            humidity=50.0,
            co2_ppm=800.0,
        )
        state = EngineState(
            last_evaluated_at=NOW + timedelta(minutes=5)
        )  # dt negativo/zero

        ev1 = evaluate(snapshot, CONFIG, state)
        ev2 = evaluate(snapshot, CONFIG, state)

        assert ev1.score == ev2.score
        assert ev1.level == ev2.level
        assert ev1.safety.mold_exposure == ev2.safety.mold_exposure
        assert ev1.suggested_action == ev2.suggested_action


class TestEngineEvaluateParityAndDivergences:
    def test_legacy_parity_statuses(self) -> None:
        """Confronta status di temperatura, umidità, CO2 e ventilazione con le funzioni legacy."""
        temp, hum, co2 = 22.0, 55.0, 900.0
        ext_t, ext_h = 15.0, 60.0
        snapshot = AreaSnapshot(
            measured_at=NOW,
            temperature=temp,
            humidity=hum,
            co2_ppm=co2,
            outdoor=OutdoorConditions(temperature=ext_t, humidity=ext_h),
        )
        evaluation = evaluate(snapshot, CONFIG)

        assert evaluation.temperature_status == evaluate_temperature_status(
            temp, CONFIG.min_comfortable_temp, CONFIG.max_comfortable_temp
        )
        assert evaluation.humidity_status == evaluate_humidity_status(
            hum, CONFIG.min_comfortable_hum, CONFIG.max_comfortable_hum
        )
        assert evaluation.co2_status == evaluate_co2_status(co2)
        assert evaluation.ventilation_advice == evaluate_ventilation_advice(
            temp, hum, ext_t, ext_h, CONFIG.vent_tolerance
        )

    def test_documented_divergences_summary(self) -> None:
        """
        Documentazione ed esplicita verifica delle divergenze approvate rispetto al legacy:
        - D4: Muffa basata su integrale di esposizione con decadimento anziché soglia RH istantanea pura.
        - D23: Prima valutazione senza RH produce MoldRisk.LOW (invece di UNKNOWN).
        - D12: Presenza True riduce la soglia CO2 per la ventilazione (co2_advice_threshold * 0.8).
        """
        # D23: prima valutazione senza RH -> LOW
        snapshot_no_rh = AreaSnapshot(measured_at=NOW, temperature=21.0, humidity=None)
        eval_no_rh = evaluate(snapshot_no_rh, CONFIG)
        assert eval_no_rh.safety.mold_risk == MoldRisk.LOW

        # D12: presenza True attiva ventilazione CO2 anticipatamente (es. 850 ppm con soglia 1000 * 0.8 = 800)
        cfg_custom = EngineConfig(co2_advice_threshold=1000.0)
        snap_presence = AreaSnapshot(
            measured_at=NOW,
            temperature=21.0,
            humidity=50.0,
            co2_ppm=850.0,
            presence=True,
        )
        eval_pres = evaluate(snap_presence, cfg_custom)
        assert eval_pres.advice.ventilation == "ventilate"
