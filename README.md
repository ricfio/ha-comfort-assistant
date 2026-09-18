# Comfort Assistant for Home Assistant

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Comfort Assistant** is an advanced Home Assistant custom integration that dynamically generates room and home-level comfort sensors using Home Assistant's **Area Registry** (zero hardcoded IDs) and rigorous psychrometric calculations.

---

## Features

- **Dynamic Area Registry Discovery**: Automatically discovers areas configured in Home Assistant and creates dedicated comfort sensors for each.
- **Advanced Psychrometrics**: Computes absolute humidity, dew point, and delta absolute humidity (`delta_ah`).
- **Comprehensive Evaluation Engine**: Assesses temperature status, relative humidity status, mold risk, and ventilation advice.
- **Unified Decision Model**: Implements a 5-tier room-level priority hierarchy for actionable advice (`suggested_action`).
- **Home-Level Aggregates & Status**: Aggregates comfort data across all areas into summary sensors (`sensor.comfort_home_status`).
- **Bilingual Support**: Fully localized in English and Italian (`en`, `it`).

---

## Installation

### Manual Installation
1. Copy the `custom_components/comfort` directory into your Home Assistant `config/custom_components/` directory.
2. Restart Home Assistant.

---

## Configuration

Configure the integration directly through the Home Assistant UI:
1. Go to **Settings** > **Devices & Services** > **Integrations**.
2. Click **Add Integration** and search for **Comfort Assistant**.
3. Follow the setup wizard to configure outdoor sensors, target areas, and custom thresholds.

---

## Documentation

Explore the detailed documentation in [docs/](docs/):
- [Decision Model & Priority Hierarchy](docs/decision_model.md)
- [Area Sensors Specification](docs/area_sensors.md)

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
