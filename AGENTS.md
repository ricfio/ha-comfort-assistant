# Comfort Assistant — Agent Instructions

Home Assistant custom integration: `custom_components/comfort`.

## Architecture

- `coordinator.py`: state listeners and orchestration.
- `engine/`: pure comfort evaluation engine (HA-agnostic).
  - `legacy.py`: legacy evaluation functions (preserved for compatibility).
  - `types.py`: data contracts (enums, dataclasses) for the new engine.
  - `adapter.py`: pure parsing and snapshot/config building from HA states.
  - `psychrometrics.py`: pure psychrometric calculations (moved to parent).
  - `thermal.py`: PMV/PPD thermal pillar (Phase 2).
  - `humidity.py`: humidity pillar (Phase 3).
  - `safety.py`: mold safety with exposure integral (Phase 3).
  - `air_quality.py`: CO₂ air quality pillar (Phase 4).
  - `aggregation.py`: score aggregation, cap, smoothing, levels (Phase 5).
  - `advice.py`: unified advice, alerts, suggested_action (Phase 6).
  - `evaluate.py`: pipeline composition (Phase 7).
  - `__init__.py`: public API re-export (legacy + new contracts).
- `psychrometrics.py`: pure psychrometric calculations.
- `helpers.py`: setup, validation, formatting, Area Registry utilities.
- `entities/`: sensor entity implementations, grouped by area/group/outdoor.
- `config_flow.py`: Config Flow and Options Flow.
- `number.py`: configurable threshold entities.
- `const.py`: shared constants/defaults.
- `docs/decision_model.md`: room-level decision hierarchy.

Maintain strict separation of concerns:
- Coordinator orchestrates; it does not contain business logic.
- Engine and psychrometrics remain pure/testable.
- Entities expose HA state; they should not duplicate domain logic.
- Use Home Assistant Area Registry; never hardcode area IDs.

Allow only one `comfort` config entry per Home Assistant installation.

## Configuration

Configuration is UI-based (Config Flow/Options Flow) with optional YAML support.

Weather base: the configured weather entity (default `weather.forecast_home`).
Outdoor temperature/humidity may be overridden by configured entities.
Area temperature/humidity sensors: configured entity, else the sensor assigned to the area in the area registry. No implicit name-based fallback.

## Entities & Naming

- Area entities: `comfort_<area>_*`
- Home entities: `comfort_home_*`
- Preserve existing unique IDs and entity naming conventions.
- Avoid duplicate entity-name prefixes; use `_attr_has_entity_name = True` where appropriate.
- Never remove or rename existing entities without explicit user approval.

## Localization

Maintain both `en` and `it` translations.
Keep translation keys synchronized.
Do not hardcode user-facing strings.

## Dashboards

`examples/dashboard/`:
- `*.backup.yaml`: backups
- `*.example.yaml`: examples
- `*.develop.yaml`: development

Never modify dashboard files autonomously.
When explicitly asked to modify a dashboard, change only `*.develop.yaml`.

## Testing & Quality

After code changes, run the smallest relevant test set first, then broader tests when appropriate.

Available commands:

- `make test`
- `make lint`
- `make format`
- `make install`

Add/update tests for behavioral changes.
Prefer unit-testable pure logic.

## Agent Rules

- At the first interaction tell me always what ai model you are
- Be concise and operational.
- Inspect existing code before changing architecture or conventions.
- Make the smallest safe change that solves the task.
- Preserve backward compatibility unless explicitly requested otherwise.
- Do not delete files/entities/code without explicit approval.
- Keep changes scoped to the requested task.
- Update `TODO.md` only when relevant.
- Never run `git commit`.
- Run `git add` only when explicitly requested.
- When asked to prepare a commit, stage only files belonging to that commit and suggest a Conventional Commit message.
