# Comfort Engine Architecture

## Purpose

The comfort engine evaluates one area at a time through a pure, deterministic
API:

```python
evaluate(snapshot, config, state=None) -> AreaEvaluation
```

The engine does not import Home Assistant or perform I/O. Home Assistant state
is translated by `engine/adapter.py`; the coordinator invokes the engine and
publishes the resulting data through entities.

## Evaluation pipeline

The fixed pipeline is:

```text
AreaSnapshot
  → thermal, humidity and air-quality pillars
  → mold safety and condensation
  → weighted aggregation
  → mold safety cap
  → score smoothing
  → score level with hysteresis
  → advice, alerts and suggested_action
  → AreaEvaluation + next EngineState
```

The score is an area-level value from 0 to 100. Available pillars are
renormalized when inputs are missing; a score is not produced from CO₂ alone.
The score is presence-neutral. Presence only lowers the CO₂ threshold used by
ventilation advice to 80% of its configured value.

## Module responsibilities

- `types.py`: immutable contracts and enums.
- `adapter.py`: parsing Home Assistant values into snapshots and engine config.
- `thermal.py`: PMV/PPD and temperature-band fallback.
- `humidity.py`: relative-humidity/dew-point pillar.
- `air_quality.py`: CO₂ curve and EMA.
- `safety.py`: mold exposure integral, hysteresis, condensation margin and cap.
- `aggregation.py`: weighted score, confidence, cap, smoothing, levels and issues.
- `advice.py`: alerts, advice, ventilation and prioritized action.
- `evaluate.py`: pipeline composition.
- `coordinator.py`: Home Assistant orchestration only.

## Pillars and safety

The thermal pillar uses PMV/PPD with `tr = ta`, zero air velocity, and fixed
`met`/`clo` configuration values. If only temperature is available it falls
back to the configured comfort band.

The humidity pillar combines relative humidity and dew point when both
temperature and humidity are available; with humidity alone it uses the RH
curve. Mold risk is an engineering exposure heuristic: excess humidity is
accumulated over time with decay. A medium or high mold risk caps the score at
69 or 34 respectively. This cap applies to raw, smoothed, exposed score and
level.

The CO₂ pillar uses a piecewise-linear curve and a 45-minute default EMA. Its
score is the minimum of the instantaneous and EMA scores, making spikes
reactive and recovery gradual.

## State and persistence

`EngineState` contains mold exposure, mold risk, CO₂ EMA, smoothed score,
current level and the last evaluation timestamp. The coordinator persists and
restores this state with Home Assistant `Store`; the reset-history action clears
both measurement history and engine state.

## Public result and entities

`AreaEvaluation` contains the overall score, level, confidence, safety result,
alerts, advice, issues and derived metrics. Detailed pillar diagnostics are
published by their corresponding temperature, humidity and CO₂ sensors. The
area score sensor is intentionally focused on the aggregate result, safety,
confidence and prioritized action. See [area sensor specification](area_sensors.md)
for the entity contract and [decision model](decision_model.md) for advice
priority rules.

## Known limitations

- Mean radiant temperature equals air temperature and air velocity is assumed
  to be zero.
- No house-level score is computed.
- PM2.5, VOC and adaptive EN 16798-1 modeling are outside the current scope.
- The score can be computed without the thermal pillar, but confidence is
  reduced and `thermal_unavailable` is reported.
