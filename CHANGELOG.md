# Changelog

Notable user-facing changes are recorded here for each release.

## [Unreleased]

No unreleased changes.

## [0.3.0] - 2026-12-06

### Added

- Added detailed thermal, humidity, and CO₂ pillar attributes to their dedicated area metric sensors.
- Added persistence and restoration of engine history across Home Assistant reloads and restarts, including mold exposure, CO₂ smoothing, score smoothing, level, and timestamp.
- Added a reset-history control that clears measurement history and engine state.
- Added the engine architecture and area sensor documentation.

### Changed

- Kept the aggregate score sensor focused on score, confidence, safety, issues, and suggested action; pillar details are exposed by the corresponding metric sensors.

### Notes

- Home Assistant `2026.9.0` or newer is required.
- Mold exposure remains an engineering heuristic, not a biological measurement.
- Thermal comfort uses a PMV/PPD model with fixed assumptions for mean radiant temperature, air speed, clothing, and activity.

## [0.2.0] - 2026-11-30

### Changed

- Renamed the technical Home Assistant domain from `comfort` to `comfort_assistant`.
- Kept the shorter `comfort_` prefix for entity IDs through a dedicated entity-prefix constant.
- Moved the integration package to `custom_components/comfort_assistant/` and updated configuration, documentation, tests, and release metadata.

### Breaking changes

- This release uses the new `comfort_assistant` domain. Existing `comfort` configuration entries and YAML configuration require reconfiguration.
- Entity and device registry identifiers may need to be recreated after installing this pre-1.0 release.

### Notes

- Home Assistant `2026.9.0` or newer is required.
- Engine history is in memory and resets on Home Assistant restart or integration reload.

## [0.1.0] - 2026-11-30

### Added

- Initial public release of the Comfort Assistant Home Assistant integration.
- Area-based temperature, humidity, absolute humidity, dew point, CO₂, safety, score, alert, and advice entities, plus indoor aggregate and outdoor metrics.
- UI-based setup and options, optional YAML configuration, diagnostics, configurable thresholds, and English/Italian translations.
- Configurable measurement windows that expose recent change and average rate as informational attributes.

### Scope

- Comfort scores use available thermal, humidity, and air-quality inputs. Missing inputs reduce confidence or make a pillar unavailable; optional source entities are created only when configured.
- Advice responds to current conditions and configured thresholds. Measurement trends do not drive predictive advice in this release.

### Notes

- Home Assistant `2026.9.0` or newer is required.
- Engine history is in memory and resets on Home Assistant restart or integration reload.
- Thermal comfort uses a PMV/PPD model with fixed assumptions for mean radiant temperature, air speed, clothing, and activity.
