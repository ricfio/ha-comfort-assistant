# Area Sensors Specification & Reference

This document details the standardized multi-entity per area architecture implemented in the `comfort` custom integration under the engine redesign.

## Overview
To provide comprehensive comfort evaluation without entity proliferation, each area registered in Home Assistant generates a standardized set of core entities (including temperature, relative humidity, absolute humidity, dew point, alerts, advice, and the new area comfort score sensor), leveraging Home Assistant's Area Registry and the agnostic evaluation engine.

---

## Entity Schema & Attributes

### 1. Temperature (`sensor.comfort_<area>_temperature`)
- **Device Class:** `temperature`
- **Unit of Measurement:** `°C`
- **Attributes:**
  - `delta`: Temperature difference vs external temperature (`float`)
  - `status`: Thermal classification (`cold`, `comfortable`, `hot`)
  - `source_entity`: Underlying physical temperature sensor entity ID

### 2. Relative Humidity (`sensor.comfort_<area>_relative_humidity`)
- **Device Class:** `humidity`
- **Unit of Measurement:** `%`
- **Attributes:**
  - `status`: Moisture classification (`dry`, `comfortable`, `humid`)
  - `source_entity`: Underlying physical humidity sensor entity ID

### 3. Absolute Humidity (`sensor.comfort_<area>_absolute_humidity`)
- **Entity Category:** `Diagnostic`
- **Unit of Measurement:** `g/m³`
- **Icon:** `mdi:water-opacity`
- **Attributes:**
  - `delta`: Absolute humidity difference vs external absolute humidity (`float`)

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
  - `suggested_action`: Pure prioritized environmental action (`none`, `monitor`, `ventilate`, `heating`, `cooling`, `dehumidify_or_heat`, `unknown`) as defined in D11.

### 7. Comfort Score (`sensor.comfort_<area>_score` — Fase 8)
- **State:** `0..100` (`int` / `None`)
- **Attributes:** `level`, `score_raw`, `confidence`, pillars (`thermal`, `humidity`, `air_quality`), `safety`, `issues`, `suggested_action`.
