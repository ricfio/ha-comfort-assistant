# Comfort Assistant Integration for Home Assistant

## Overview

Home Assistant Custom Integration: **`comfort`** (`custom_components/comfort`).  

This component dynamically generates room and home-level comfort sensors and interactive number entities using Home Assistant's **Area Registry** (no hardcoded IDs) and advanced psychrometric calculations.

---

## Architecture & Core Modules

- [__init__.py](custom_components/comfort/__init__.py): Component setup and initialization (`async_setup`), enforcing single instance restriction.
- [sensor.py](custom_components/comfort/sensor.py): Entry point for the sensor platform, coordinating setup (`async_setup_platform`), data coordinator initialization, and entity registration.
- [number.py](custom_components/comfort/number.py): Entry point for the number platform, providing interactive threshold number entities for dynamic user configuration of comfort bounds.
- [coordinator.py](custom_components/comfort/coordinator.py): Centralized `ComfortDataUpdateCoordinator` managing state change listeners for internal area sensors, external sensors, and weather entities, and orchestrating psychrometric updates.
- [engine.py](custom_components/comfort/engine.py): Pure evaluation engine for comfort metrics (temperature status, humidity status, mold risk, and ventilation advice).
- [psychrometrics.py](custom_components/comfort/psychrometrics.py): Psychrometric calculations (absolute humidity, dew point, delta absolute humidity).
- [helpers.py](custom_components/comfort/helpers.py): Setup helpers, configuration validation, formatting utilities, and Area Registry querying/filtering.
- [const.py](custom_components/comfort/const.py): Shared constants, configuration keys, and defaults.
- [entities/](custom_components/comfort/entities/): Dedicated sub-package containing isolated sensor entity classes and mixins:
  - [entities/area/](custom_components/comfort/entities/area/): Area-registry physical & derived metrics sensors (`ComfortAreaTemperatureSensor`, `ComfortAreaHumiditySensor`, `ComfortAreaAbsoluteHumiditySensor`, `ComfortAreaDewPointSensor`, `ComfortAreaAlertsSensor`, `ComfortAreaActionsSensor`, `ComfortAreaWindowSensor`).
  - [entities/outdoor_sensor.py](custom_components/comfort/entities/outdoor_sensor.py): Home outdoor sensors (`ComfortOutdoorSensor` for outdoor temperature, relative humidity, and absolute humidity).
  - [entities/group_sensor.py](custom_components/comfort/entities/group_sensor.py): Group-level aggregated average sensors (`ComfortGroupSensor`).
  - [entities/group_status_sensor.py](custom_components/comfort/entities/group_status_sensor.py): Home-level comfort status entity (`ComfortHomeStatusSensor` / `sensor.comfort_home_status`) acting as a rich state/attribute container with synthesized home actions, alerts, and room breakdowns.
  - [entities/group_base.py](custom_components/comfort/entities/group_base.py): Base class for group sensors (`ComfortBaseGroupSensor`).
  - [entities/metrics.py](custom_components/comfort/entities/metrics.py): Reusable metric mixins for DRY sensor definitions.
- [config_flow.py](custom_components/comfort/config_flow.py): Configuration and options flows for UI setup.
- [docs/decision_model.md](docs/decision_model.md): Detailed specification of the 5-tier room-level priority hierarchy for `suggested_action`.
- [translations/](custom_components/comfort/translations/) (`en.json`, `it.json`): Complete localization dictionaries for English and Italian.

---

## Design Principles & Decoupling (Fundamental)

- **Strict Decoupling**: Separation of concerns across specialized modules (coordination in `coordinator.py`, computation in `engine.py` and `psychrometrics.py`, helpers in `helpers.py`, and domain entity classes grouped under `entities/`).
- **Rich State Containers**: Home-level entities act as rich state/attribute containers, offering summary states while delegating detailed diagnostics, alerts, and room breakdowns to structured entity attributes.
- **Dynamic Discovery**: Zero hardcoding of area IDs; entities are dynamically bound to Home Assistant's Area Registry.
- **Single Instance Constraint**: Restricted to a single instance per Home Assistant installation (`f7dc504`).

---

## Configuration & Weather Base

- Configured via UI Config Flow / Options Flow (`config_flow.py`) and YAML (`comfort.yaml` / customizations).
- Requires `weather.forecast_home` as the weather base with optional temperature/humidity overrides and configured areas.

---

## Dashboard Naming Convention & Maintenance Rules (`examples/dashboard/`)

- `*.backup.yaml`: Backup dashboards.
- `*.example.yaml`: Official/example dashboards.
- `*.develop.yaml`: Development dashboards.
- **Rule**: Dashboard files under `examples/dashboard/` must be updated **only when explicitly requested** and never autonomously. Any requested dashboard changes must be performed **exclusively** on `*.develop.yaml` files.
- **Language Rule**: `CLAUDE.md` and `AGENTS.md` documentation guidelines.

---

## Testing & Quality Assurance (`tests/`)

The repository features a comprehensive unit and integration test suite (`tests/`) covering all core components, entities, config flows, and edge cases.

### Test Files
- [test_config_flow.py](tests/test_config_flow.py): UI config flow & options flow tests.
- [test_coordinator.py](tests/test_coordinator.py): Centralized coordinator and update listeners tests.
- [test_engine.py](tests/test_engine.py): Psychrometric thresholds, mold risk, ventilation advice, and decision model hierarchy tests.
- [test_entities.py](tests/test_entities.py): Metric mixins and outdoor/area sensor unique ID tests.
- [test_helpers.py](tests/test_helpers.py): Formatting, outdoor sensor validation, and area registry filtering tests.
- [test_integration.py](tests/test_integration.py): Full integration setup and platform loading tests.
- [test_number.py](tests/test_number.py): Interactive threshold number entities and service tests.
- [test_psychrometrics.py](tests/test_psychrometrics.py): Psychrometric math (absolute humidity, dew point, delta absolute humidity) tests.
- [conftest.py](tests/conftest.py): Shared pytest fixtures and Home Assistant test stubs.

### Test Commands (`Makefile`)
- `make test`: Run the full test suite with coverage (`pytest --cov=custom_components/comfort tests/ -v`).
- `make lint`: Run code quality checks (`ruff check`, `ruff format --check`, `mypy`).
- `make format`: Auto-format code with Ruff.
- `make install`: Install test and development dependencies (`requirements_test.txt`).

---

## Development Status & Objectives

1. **Dynamic Area Registry Integration**: Fully implemented. Generates room comfort sensors automatically from Home Assistant Areas.
2. **Measurements & Calculations**: Temperature, Humidity, Absolute Humidity, Dew Point, Delta Absolute Humidity (Completed & Tested).
3. **Classifications & Advice**: Temperature Status, Humidity Status, Ventilation Advice, Mold Risk (Completed & Tested).
4. **Unified Decision Model**: Room-level priority hierarchy fully implemented (`docs/decision_model.md`).
5. **Home-Level Aggregates & Status**: Dynamic aggregation and synthesis across all configured areas (`sensor.comfort_home_*`, `sensor.comfort_home_status`).
6. **Interactive Threshold Number Entities**: Dynamic tuning of comfort thresholds with full localization support (`number.py`).
7. **Comprehensive Unit & Integration Test Suite**: Full test coverage across all modules (`tests/`).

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
