# Comfort Assistant

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Quality](https://github.com/ricfio/ha-comfort-assistant/actions/workflows/quality.yml/badge.svg)](https://github.com/ricfio/ha-comfort-assistant/actions/workflows/quality.yml)
[![HACS and Home Assistant validation](https://github.com/ricfio/ha-comfort-assistant/actions/workflows/validate.yml/badge.svg)](https://github.com/ricfio/ha-comfort-assistant/actions/workflows/validate.yml)

[![Open Comfort Assistant in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ricfio&repository=ha-comfort-assistant&category=integration)
[![Start Comfort Assistant setup](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start?domain=comfort_assistant)

Comfort Assistant (`comfort_assistant`) is a Home Assistant custom integration for monitoring indoor comfort by area. It uses Home Assistant's Area Registry, configured sensors, psychrometric calculations, and a pure evaluation engine to expose comfort, safety, air-quality, and advice entities.

> Community custom integration. Not affiliated with or supported by Home Assistant.

The current stable release is `0.3.0`. Behavior and entity details may evolve before the project reaches `1.0.0`.

## Features

- Discovers Home Assistant areas without hardcoded area IDs.
- Exposes measured and derived room metrics, including absolute humidity and dew point.
- Evaluates thermal comfort, humidity, mold exposure, and CO₂ into room-level scores and advice.
- Supports optional window, presence, heating, cooling, and dehumidification sensors.
- Provides configurable thresholds, measurement change and rate attributes, indoor summaries, diagnostics, and English/Italian translations.

## Requirements

- Home Assistant `2026.9.0` or newer.
- One or more Home Assistant areas with temperature and/or humidity sensors assigned in the Area Registry or selected during setup.
- A weather entity for outdoor fallback data; `weather.forecast_home` is the default and can be changed during configuration.

CO₂, presence, window, heating, cooling, and dehumidification sensors are optional. Entities for these optional sources are created only when a source is configured. Without humidity data, moisture and mold assessments have reduced input data; unavailable evaluations are visible in the relevant entities and diagnostics.

## Installation

### HACS

If Comfort Assistant is not yet available in the HACS default catalog, add it as a custom integration repository:

1. In Home Assistant, open **HACS → Integrations → ⋮ → Custom repositories**.
2. Add `https://github.com/ricfio/ha-comfort-assistant` and select **Integration**.
3. Install Comfort Assistant and restart Home Assistant.
4. Open **Settings → Devices & services → Add integration**, then select **Comfort Assistant**.

[Open this repository in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=ricfio&repository=ha-comfort-assistant&category=integration) · [Start integration setup](https://my.home-assistant.io/redirect/config_flow_start?domain=comfort_assistant)

You can also use the HACS and setup buttons at the top of this page when your Home Assistant instance supports My Home Assistant links.

### Manual

1. Copy `custom_components/comfort_assistant/` into the `custom_components/` directory of your Home Assistant configuration.
2. Restart Home Assistant.
3. Add **Comfort Assistant** from **Settings → Devices & services**.

## Configuration

The setup flow selects the weather entity, optional outdoor sensors, and monitored areas. For each area, temperature and humidity can be configured explicitly or discovered from sensors assigned to that area in the Area Registry. Optional CO₂, presence, window, and climate-state sensors can also be selected. Thresholds and other supported options can be changed later from the integration's **Configure** menu.

There is no implicit name-based discovery for area temperature or humidity sensors. Assign sensors to an area or select them in the integration options.

## Entities and evaluation

The integration creates area-level entities (`comfort_<area>_*`), indoor aggregate summaries (`comfort_indoor_*`), and outdoor metrics. It creates room measurements when their temperature or humidity source is configured, and derived absolute humidity and dew point when both are available. The area score includes thermal, humidity, and air-quality pillars when their inputs are available, with mold safety caps and a confidence estimate. Configurable measurement windows expose recent change and average rate attributes; these are informational and do not drive predictive advice. See the [area sensor specification](docs/area_sensors.md) for entity attributes and the [decision model](docs/decision_model.md) for advice priority rules.

The evaluation engine is organized under `custom_components/comfort_assistant/engine/`. The coordinator handles Home Assistant state and orchestration; the adapter maps Home Assistant states into the pure engine's data contracts.

## Known limitations

- Mold exposure is an engineering heuristic, not a biological measurement.
- The thermal model assumes mean radiant temperature equals air temperature and uses fixed defaults for air velocity, clothing, and activity.
- Engine history, including mold exposure and CO₂ smoothing, is held in memory and resets when Home Assistant reloads the integration or restarts.
- Measurement change and rate attributes are informational; advice does not predict future conditions from trends.
- Missing sensors reduce evaluation confidence and can make individual pillars unavailable.

## Troubleshooting and support

If values are missing, check that the source sensors are available, have the expected units, and are assigned to the intended area. Include the Comfort Assistant version, Home Assistant version, affected area, relevant source entity IDs, and sanitized logs when reporting an issue. Do not post credentials, personal data, or unredacted diagnostics.

Use the GitHub issue templates for [bug reports](https://github.com/ricfio/ha-comfort-assistant/issues/new?template=bug_report.yml) and [sensor compatibility requests](https://github.com/ricfio/ha-comfort-assistant/issues/new?template=sensor_compatibility.yml).

## Removing the integration

1. Remove Comfort Assistant from **Settings → Devices & services**.
2. If installed manually, remove `custom_components/comfort_assistant/` and restart Home Assistant. If installed through HACS, uninstall it there and restart.

## Development

```bash
make init
make test
make lint
```

Use `make format` to apply Ruff formatting. See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution and release guidance.

## Documentation

- [Decision model and priority hierarchy](docs/decision_model.md)
- [Area sensors specification](docs/area_sensors.md)
- [Changelog](CHANGELOG.md)

## License

MIT; see [LICENSE](LICENSE).
