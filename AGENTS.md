# Comfort Assistant Integration for Home Assistant

## Overview

Home Assistant Custom Integration: **`comfort`** (`custom_components/comfort`).  

This component dynamically generates room and home-level comfort sensors using Home Assistant's **Area Registry** (no hardcoded IDs) and advanced psychrometric calculations.

---

## Architecture & Core Modules

- [__init__.py](__init__.py): Component setup and initialization (`async_setup`).
- [sensor.py](sensor.py): Entry point for the sensor platform, coordinating setup (`async_setup_platform`), data coordinator initialization, and entity registration.
- [coordinator.py](coordinator.py): Centralized `ComfortDataUpdateCoordinator` managing state change listeners for internal area sensors, external sensors, and weather entities, and orchestrating psychrometric updates.
- [engine.py](engine.py): Pure evaluation engine for comfort metrics (temperature status, humidity status, mold risk, and ventilation advice).
- [psychrometrics.py](psychrometrics.py): Psychrometric calculations (absolute humidity, dew point, delta absolute humidity).
- [helpers.py](helpers.py): Setup helpers, configuration validation, and Area Registry querying/filtering.
- [const.py](const.py): Shared constants, configuration keys, and defaults.
- [entities/](entities/): Dedicated sub-package containing isolated sensor entity classes:
  - [entities/area_sensor.py](entities/area_sensor.py): Area-registry physical & derived metrics sensors (`ComfortAreaTemperatureSensor`, `ComfortAreaHumiditySensor`, `ComfortAreaAbsoluteHumiditySensor`, `ComfortAreaDewPointSensor`, `ComfortAreaAlertsSensor`, `ComfortAreaActionsSensor`).
  - [entities/external_sensor.py](entities/external_sensor.py): Home external sensors (`ComfortExternalSensor` for external temperature, relative humidity, and absolute humidity).
  - [entities/home_sensor.py](entities/home_sensor.py): Home-level aggregated average sensors (`ComfortHomeSensor`).
  - [entities/home_status.py](entities/home_status.py): Home-level comfort status entity (`ComfortHomeStatusSensor` / `sensor.comfort_home_status`) acting as a rich state/attribute container with synthesized home actions, alerts, and room breakdowns.
- [docs/decision_model.md](docs/decision_model.md): Detailed specification of the 5-tier room-level priority hierarchy for `suggested_action`.
- [translations/](translations/) (`en.json`, `it.json`): Complete localization dictionaries for English and Italian.

---

## Design Principles & Decoupling (Fundamental)

- **Strict Decoupling**: Separation of concerns across specialized modules (coordination in `coordinator.py`, computation in `engine.py` and `psychrometrics.py`, helpers in `helpers.py`, and domain entity classes grouped under `entities/`).
- **Rich State Containers**: Home-level entities act as rich state/attribute containers, offering summary states while delegating detailed diagnostics, alerts, and room breakdowns to structured entity attributes.
- **Dynamic Discovery**: Zero hardcoding of area IDs; entities are dynamically bound to Home Assistant's Area Registry.

---

## Configuration & Weather Base

- Configured via YAML (`comfort.yaml` / customizations).
- Requires `weather.forecast_home` as the weather base with optional temperature/humidity overrides and a nested `internal.areas` list.

---

## Dashboard Naming Convention & Maintenance Rules (`examples/dashboard/`)

- `*.backup.yaml`: Backup dashboards.
- `*.example.yaml`: Official/example dashboards.
- `*.develop.yaml`: Development dashboards.
- **Rule**: Dashboard files under `examples/dashboard/` must be updated **only when explicitly requested** and never autonomously. Any requested dashboard changes must be performed **exclusively** on `*.develop.yaml` files.
- **Language Rule**: `CLAUDE.md` and `AGENTS.md` documentation guidelines.

---

## Development Status & Objectives

1. **Dynamic Area Registry Integration**: Fully implemented. Generates room comfort sensors automatically from Home Assistant Areas.
2. **Measurements & Calculations**: Temperature, Humidity, Absolute Humidity, Dew Point, Delta Absolute Humidity (Completed & Tested).
3. **Classifications & Advice**: Temperature Status, Humidity Status, Ventilation Advice, Mold Risk (Completed & Tested).
4. **Unified Decision Model**: Room-level priority hierarchy fully implemented (`docs/decision_model.md`).
5. **Home-Level Aggregates & Status (`sensor.comfort_home_*`, `sensor.comfort_home_status`)**: Dynamic aggregation and synthesis across all configured areas.

---

## Agent Guidelines & Best Practices

- **Be Laconic**: Keep responses short, concrete, and operational.
- **Strict Decoupling**: Maintain modular isolation across coordinator, engine, psychrometrics, and entity sub-packages.
- **Task Management (`TODO.md`)**: Track pending and upcoming tasks in `TODO.md`.
- **Safe Refactoring**: Never eliminate existing entities or files destructively without explicit requests.
- **Strict Naming & Convention**: Respect existing architecture, i18n keys, and naming patterns (`comfort_<area>_*`, `comfort_home_*`). Ensure entity naming flags (`_attr_has_entity_name = True` or proper `entity_id` handling) prevent double prefixes.
- **Bilingual Support**: Keep code changes clean, well-tested, and fully localized for both English (`en`) and Italian (`it`).
- **No Direct Commits**: Agents are strictly prohibited from executing `git commit`. Git commits will be performed exclusively by the user.
- **Explicit Staging (`git add`) & Commit Message**: The `git add` command must only be executed when explicitly requested by the user (e.g., "prepara commit"), staging solely the files corresponding to that specific commit and leaving out files intended for subsequent separate commits. At the end, suggest a conventional commit message (preferably single-line unless special details are required).
