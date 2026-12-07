# Agent Instructions

Home Assistant Custom Integration:

- name: Comfort Assistant
- domain: comfort
- folder: `custom_components/comfort_assistant`
- requirements:
  - minimum Home Assistant version: `2026.9.0`

## Architecture

- `coordinator.py`: state listeners and orchestration.
- `engine/`: pure comfort evaluation engine (HA-agnostic).
  - `types.py`: data contracts (enums, dataclasses) for the new engine.
  - `adapter.py`: pure parsing and snapshot/config building from HA states.
  - `psychrometrics.py`: pure psychrometric calculations (moved to parent).
  - `thermal.py`: PMV/PPD thermal pillar.
  - `humidity.py`: humidity pillar.
  - `safety.py`: mold safety with exposure integral.
  - `air_quality.py`: CO₂ air quality pillar.
  - `aggregation.py`: score aggregation, cap, smoothing, levels.
  - `advice.py`: unified advice, alerts, suggested_action.
  - `evaluate.py`: pipeline composition.
  - `__init__.py`: public API re-export (contracts + evaluation functions).
- `psychrometrics.py`: pure psychrometric calculations.
- `helpers.py`: setup, validation, formatting, Area Registry utilities.
- `entities/`: sensor entity implementations, grouped by area/group/outdoor.
- `config_flow.py`: Config Flow and Options Flow.
- `number.py`: configurable threshold entities.
- `const.py`: shared constants/defaults.

Maintain strict separation of concerns:
- Coordinator orchestrates; it does not contain business logic.
- `engine/` must not import Home Assistant modules.
- `adapter.py` is the boundary between Home Assistant state and the domain engine.
- Engine and psychrometrics remain pure/testable.
- Entities expose HA state; they should not duplicate domain logic.
- Use Home Assistant Area Registry; never hardcode area IDs.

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

- Ignore dashboards by default.
- Never modify them without explicit approval, even when code changes affect them.
- If updates may be required, ask before modifying.
- When approved, modify only `*.develop.yaml`.

## Testing & Quality

After code changes, run the smallest relevant test set first, then broader tests when appropriate.

Available commands:

- `make test`
- `make lint`
- `make format`
- `make install`

- Add or update tests for behavioral changes.
- Run relevant tests after changes.
- Prefer unit-testable pure logic.

## Release Versioning

- Keep the version in `pyproject.toml` exactly synchronized with
  `custom_components/comfort_assistant/manifest.json`.
- Do not change the project version manually. Update it only through the
  release/version bump script when available, or on explicit user request.

## Collaboration and Security

- Keep `main` stable and use short-lived `feature/*` or `fix/*` branches for
  reviewed changes.
- Use asynchronous Home Assistant APIs and never block the event loop with
  synchronous I/O.
- Keep comments and identifiers in English; keep comments concise and useful.
- Never include credentials, tokens, personal data, complete diagnostics, or
  unredacted entity payloads in logs, tests, documentation, or commits.
- Update `strings.json`, `translations/en.json`, and `translations/it.json`
  together whenever user-facing configuration text changes.
- Do not create commits autonomously. Propose a Conventional Commit message
  and wait for explicit user confirmation.

## Domain Rules

- Domain rules and decision logic are documented in `docs/`.
- Preserve documented decision hierarchies when modifying related logic.

## AI Workflow

- For Home Assistant integration, HACS, or CI work, read `.github/skills/home-assistant-integration/SKILL.md` as task-specific guidance. This skill supplements these instructions and does not override them or the user's current request.
- For release preparation, versioning, changelog, or release-readiness work, read `.github/skills/release/SKILL.md` and `docs/release/checklist.md`.
- The completed engine redesign is documented in `docs/engine_architecture.md`; it is not a separate execution workflow.

## Agent Rules

- Be concise and operational.
- At the first interaction tell me always what ai model you are and your real technical name.
- Inspect existing code before changing architecture or conventions.
- Make the smallest safe change within the requested scope.
- Do not preserve backward compatibility unless explicitly requested otherwise.
- Review the final diff for unintended changes.
- Never delete files, entities, or code without explicit approval.
- Do not modify `TODO.md` unless explicitly relevant to the task.
- Never run `git commit`.
- Run `git add` only when explicitly requested.
- At the end of each iteration, suggest a one-line Conventional Commit message based on the actual changes and an essential summary prompt for the next steps, if any.
- For commit preparation, stage only files relevant to that commit and base the Conventional Commit message on the diff from `HEAD`.
