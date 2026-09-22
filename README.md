# Comfort Assistant for Home Assistant

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Comfort Assistant** (`comfort`) is an advanced Home Assistant custom integration that dynamically generates room and home-level comfort sensors and interactive threshold number entities using Home Assistant's **Area Registry** (zero hardcoded IDs) and rigorous psychrometric calculations.

---

## Features

- **Dynamic Area Registry Discovery**: Automatically discovers areas configured in Home Assistant and creates dedicated physical & derived comfort sensors for each.
- **Advanced Psychrometrics**: Computes absolute humidity, dew point, and delta absolute humidity (`delta_ah`).
- **Comprehensive Evaluation Engine**: Assesses temperature status, relative humidity status, mold risk, and ventilation advice.
- **Unified Decision Model**: Implements a 5-tier room-level priority hierarchy for actionable advice (`suggested_action`).
- **Interactive Threshold Number Entities**: Dynamic tuning of comfort bounds (temperature/humidity thresholds) directly via Home Assistant UI/entities (`number.py`).
- **Window Sensor Support**: Optional window sensor tracking per area, integrated into alerts and ventilation suggestions.
- **Home-Level Aggregates**: Aggregates comfort data across all configured areas into summary sensors (`sensor.comfort_home_temperature`, `sensor.comfort_home_relative_humidity`, etc.).
- **Config Entry Diagnostics**: Full Home Assistant diagnostics support for troubleshooting and bug reporting (`diagnostics.py`).
- **Bilingual Support**: Fully localized in English and Italian (`en`, `it`).

---

## Architecture & Core Modules

- `__init__.py`: Component setup, initialization, and single-instance restriction.
- `sensor.py`: Sensor platform entry point and coordinator data coordination.
- `number.py`: Interactive threshold number entities for dynamic user configuration.
- `coordinator.py`: Centralized `ComfortDataUpdateCoordinator` managing state listeners and psychrometric updates.
- `engine.py`: Pure evaluation engine for comfort status, mold risk, and ventilation advice.
- `psychrometrics.py`: Psychrometric formulas (absolute humidity, dew point, delta absolute humidity).
- `helpers.py`: Setup helpers, validation, formatting utilities, and Area Registry querying.
- `entities/`: Sub-package containing isolated sensor entity classes and reusable metric mixins (`area/`, `group/`, `outdoor/`, `metrics.py`).
- `config_flow.py`: UI configuration and options flows.
- `diagnostics.py`: Config entry diagnostics support.

---

## Installation & Configuration

### Installation
1. Copy the `custom_components/comfort` directory into your Home Assistant `config/custom_components/` directory.
2. Restart Home Assistant.

### Configuration
Configure the integration directly through the Home Assistant UI:
1. Go to **Settings** > **Devices & Services** > **Integrations**.
2. Click **Add Integration** and search for **Comfort Assistant**.
3. Follow the setup wizard to configure outdoor sensors, target areas, window sensors, and custom comfort thresholds. Options can be adjusted anytime via the integration's **Configure** menu (Options Flow).

---

## Development & Testing

This project includes a robust test suite (`tests/`) and code quality tooling:
- Run tests with coverage: `make test`
- Run linters and type checking: `make lint`
- Auto-format code: `make format`

---

## Area Advice Sensor (`sensor.comfort_<area>_advice`)

The area advice sensor provides actionable recommendations for room climate control (heating, cooling, dehumidification, ventilation, and window management) based on psychrometric evaluations, temperature/humidity thresholds, mold risk, and real-time window sensor status.

### Main State (`native_value`)
- **`state`** (`str`): Concise imperative advice action based on priority hierarchy (`none`, `open_window`, `close_window`, `heat`, `cool`, `dehumidify`, `ventilate`, `unknown`).

### Supported Attributes (`extra_state_attributes`)
- **`count`** (`int`): Total count of active advice recommendations across all evaluated dimensions.
- **`window_advice`** (`str`): Window state recommendation (`ok`, `open`, `close`, `unknown`).
- **`heating`** (`str`): Heating recommendation (`ok`, `heating`, `unknown`).
- **`cooling`** (`str`): Cooling recommendation (`ok`, `cooling`, `unknown`).
- **`dehumidification`** (`str`): Dehumidification recommendation (`ok`, `dehumidification`, `unknown`).
- **`ventilation`** (`str`): Ventilation recommendation (`ok`, `ventilate`, `unknown`).

---

## Documentation

Explore the detailed documentation in [docs/](docs/):
- [Decision Model & Priority Hierarchy](docs/decision_model.md)
- [Area Sensors Specification](docs/area_sensors.md)

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
