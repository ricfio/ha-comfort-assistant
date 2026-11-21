# Area Sensors Specification & Reference

This document details the standardized multi-entity per area architecture implemented in the `comfort` custom integration under the engine redesign, including scoring mechanics, pillar evaluations, assumptions, and known limitations.

## Overview
To provide comprehensive comfort evaluation without entity proliferation, each area registered in Home Assistant generates a standardized set of core entities (including temperature, relative humidity, absolute humidity, dew point, alerts, advice, and the area comfort score sensor), leveraging Home Assistant's Area Registry and the agnostic evaluation engine.

---

## Entity Schema & Attributes

### 1. Temperature (`sensor.comfort_<area>_temperature`)
- **Device Class:** `temperature`
- **Unit of Measurement:** `°C`
- **Attributes:**
  - `delta`: Temperature difference vs external temperature (`float`)
  - `status`: Thermal classification (`cold`, `comfortable`, `hot`)
  - `source_entity`: Underlying physical temperature sensor entity ID
  - `change_<window>m`: Difference from the reading at the configured window (`float`, °C; `null` until enough samples are available)
  - `trend_<window>m`: Average rate of change over that window (`float`, °C/min)

### 2. Relative Humidity (`sensor.comfort_<area>_relative_humidity`)
- **Device Class:** `humidity`
- **Unit of Measurement:** `%`
- **Attributes:**
  - `status`: Moisture classification (`dry`, `comfortable`, `humid`)
  - `source_entity`: Underlying physical humidity sensor entity ID
  - `change_<window>m`: Difference from the reading at the configured window (`float`, percentage points)
  - `trend_<window>m`: Average rate of change over that window (`float`, percentage points/min)
  - `score`: Humidity pillar score (`float` / `None` when unavailable)
  - `details`: Humidity pillar details (`dew_point`, `rh_score`, `dp_score`, `model`)

### 3. Absolute Humidity (`sensor.comfort_<area>_absolute_humidity`)
- **Entity Category:** `Diagnostic`
- **Unit of Measurement:** `g/m³`
- **Icon:** `mdi:water-opacity`
- **Attributes:**
  - `delta`: Absolute humidity difference vs external absolute humidity (`float`)

### CO₂ (`sensor.comfort_<area>_co2`)
- **Device Class:** `carbon_dioxide` when a source sensor is configured
- **Unit of Measurement:** `ppm`
- **Attributes:**
  - `change_<window>m`: Difference from the reading at the configured window (`float`, ppm)
  - `trend_<window>m`: Average rate of change over that window (`float`, ppm/min)

The three window durations are configurable in the integration options (defaults: 5, 15, and 30 minutes; each must be longer than the previous one). For each configured duration, the attributes use its value in the name, for example `change_5m` and `trend_5m`. Change is current minus the closest sample at or before the start of the window; trend is that change divided by the actual sample interval, in units per minute. Samples are held in memory, so attributes remain `null` until enough history exists and reset after an integration reload or when the configured windows change.

### 4. Dew Point (`sensor.comfort_<area>_dew_point`)
- **Device Class:** `temperature`
- **Entity Category:** `Diagnostic`
- **Unit of Measurement:** `°C`
- **Icon:** `mdi:thermometer-water`

### 5. Alerts (`sensor.comfort_<area>_alerts`)
- **State:** Composed descriptive summary text concatenating active alerts or `"Nessun alarme"`
- **Icon:** `mdi:alert-circle`
- **Attributes:**
  - `count`: Total count of active alerts (`int`)
  - `mold_risk`: Active mold risk condition (`MoldRisk`)
  - `temperature_high`: Boolean flag for critical high temperature
  - `temperature_low`: Boolean flag for critical low temperature
  - `humidity_high`: Boolean flag for excessive humidity
  - `humidity_low`: Boolean flag for excessive dryness

### 6. Advice (`sensor.comfort_<area>_advice`)
- **Entity Category:** `Diagnostic`
- **State:** Concise imperative advice action (`none`, `open_window`, `close_window`, `heat`, `cool`, `dehumidify`, `ventilate`, `unknown`)
- **Icon:** Dynamic icon based on active advice
- **Attributes:**
  - `count`: Total count of active advice recommendations (`int`)
  - `window_advice`: Window recommendation (`ok`, `open`, `close`, `unknown`)
  - `heating`: Heating recommendation (`ok`, `heating`, `unknown`)
  - `cooling`: Cooling recommendation (`ok`, `cooling`, `unknown`)
  - `dehumidification`: Dehumidification recommendation (`ok`, `dehumidification`, `unknown`)
  - `ventilation`: Ventilation recommendation (`ok`, `ventilate`, `unknown`)
  - `suggested_action`: Pure prioritized environmental action (`none`, `monitor`, `ventilate`, `heating`, `cooling`, `dehumidify_or_heat`, `unknown`) as defined in D11 (not suppressed by active HVAC states — Rule D16).

### 7. Comfort Score (`sensor.comfort_<area>_score`)
- **State:** `0..100` (`int` / `None` if unavailable)
- **State Class:** `MEASUREMENT`
- **Device Class:** None
- **Icon:** `mdi:gauge`
- **Attributes:**
  - `level`: Categorical score level (`excellent`, `good`, `moderate`, `poor`, `critical`, `unknown`) with hysteresis and safety cap protection.
  - `score_raw`: Pre-smoothing, post-safety-cap score (`int`).
  - `confidence`: Confidence score in `[0, 1]` based on expected vs present inputs.
  - `thermal`: Pillar result (`score`, `available`, `status`, `details`: `pmv`, `ppd`, `model`).
  - `air_quality`: Pillar result (`score`, `available`, `status`, `details`: `co2_instant`, `co2_ema`, `score_instant`, `score_ema`).
  - `safety`: Safety assessment (`mold_risk`, `mold_exposure`, `condensation_margin`, `applied_cap`).
  - `issues`: List of active machine-readable issue codes.
  - `suggested_action`: Current prioritized action.

---

## Engine Mechanics, Assumptions & Limitations

### 1. Thermal Pillar & PMV/PPD Model
- **Model:** Fanger / ISO 7730 PMV/PPD model.
- **Assumptions:** Mean radiant temperature equals air temperature ($t_r = t_a$), relative air velocity is zero ($v_{ar} = 0$), and metabolic rate ($met$) and clothing insulation ($clo$) use fixed population defaults ($met = 1.0$, $clo = 0.75$) unless configured otherwise.
- **Limitations:**
  - Valid primarily for $|PMV| \le 2$.
  - Humidity is accounted for **both** within the thermal PMV calculation (via water vapor pressure) **and** independently in the humidity pillar.
  - Temperature status (`temperature_status`) is based on the comfort band (18–26 °C) for backwards compatibility, whereas the score uses PMV; thus, `temperature_status` and score can diverge (Rule D17).
- **Fallback (Temperature-only):** If humidity is missing, falls back to a linear comfort band model.

### 2. Humidity Pillar & Safety (Mold Index)
- **Model:** Blend of Relative Humidity (RH) and Dew Point (DP) curves when T+RH are available; RH-only curve when only RH is available.
- **Mold Index:** Modeled as an engineering exposure integral with decay (half-life 24h) over excessive humidity ($\text{RH} > \text{mold\_medium}$). It is an **engineering heuristic**, not a biological measurement.
- **Missing RH Sensor:** If RH is absent, mold risk defaults to `LOW` on first evaluation (Rule D23), and safety pillars operate without moisture data.

### 3. Air Quality Pillar (CO₂)
- **Model:** Continuous piece-wise linear curve combined with an Exponential Moving Average ($\tau = 45\text{ min}$).
- **Score:** Pillar score = $\min(\text{score\_instantaneous}, \text{score\_EMA})$. This ensures high sensitivity to sudden pollution spikes while providing a **slow recovery** after ventilation (score remains penalized until EMA decays).

### 4. Presence Modulation (Rule D12)
- When `presence` is `True`, the CO₂ threshold for ventilation advice is multiplied by $0.8$ ($1000\text{ ppm} \times 0.8 = 800\text{ ppm}$). Presence does not alter scores, pillars, or alert priorities.

### 5. State Persistence & Reloads (Rule D10)
- `EngineState` (including mold exposure integral, CO₂ EMA, and smoothed score) **is not persisted** across Home Assistant reloads in v1. Upon reload, state resets (mold exposure restarts from zero).

### 6. Suggested Action (Rule D16)
- `suggested_action` reflects environmental need and is not suppressed by active HVAC devices.
