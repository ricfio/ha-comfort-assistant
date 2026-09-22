# Area Sensors Specification & Reference

This document details the standardized 5-entity per area architecture implemented in the `comfort` custom integration.

## Overview
To prevent entity proliferation, each area registered in Home Assistant generates a standardized set of **5 core entities**, leveraging Home Assistant's Area Registry and a centralized `DataUpdateCoordinator`.

---

## Entity Schema (5 Entities per Area)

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
- **State:** Composed descriptive summary text concatenating active alerts or `"Nessun allarme"`
- **Icon:** `mdi:alert-circle`
- **Attributes (Boolean flags & Count):**
  - `count`: Total count of active alerts (`int`)
  - `mold_risk`: Boolean indicating active mold risk condition
  - `temperature_high`: Boolean flag for critical high temperature
  - `temperature_low`: Boolean flag for critical low temperature
  - `humidity_high`: Boolean flag for excessive humidity
  - `humidity_low`: Boolean flag for excessive dryness

### 6. Advice (`sensor.comfort_<area>_advice`)
- **Entity Category:** Diagnostic
- **State:** Concise imperative advice action (`none`, `open_window`, `close_window`, `heat`, `cool`, `dehumidify`, `ventilate`, `unknown`)
- **Icon:** Dynamic icon based on active advice (`mdi:fire`, `mdi:snowflake`, `mdi:water-percent`, `mdi:window-open-variant`, `mdi:window-closed-variant`, `mdi:check-circle-outline`)
- **Attributes:**
  - `count`: Total count of active advice recommendations (`int`)
  - `window_advice`: Window recommendation (`ok`, `open`, `close`, `unknown`)
  - `heating`: Heating recommendation (`ok`, `heating`, `unknown`)
  - `cooling`: Cooling recommendation (`ok`, `cooling`, `unknown`)
  - `dehumidification`: Dehumidification recommendation (`ok`, `dehumidification`, `unknown`)
  - `ventilation`: Ventilation recommendation (`ok`, `ventilate`, `unknown`)
