# Changelog

Notable user-facing changes are recorded here for each release.

## [Unreleased]

## [0.1.0] - Draft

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
- Final release date and scope must be confirmed after release-candidate validation.
