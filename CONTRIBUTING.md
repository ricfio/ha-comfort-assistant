# Contributing to Comfort Assistant

Thanks for helping improve this Home Assistant integration.

## Before opening an issue or pull request

- Use the issue templates and include the Comfort Assistant and Home Assistant versions.
- For sensor compatibility reports, include the sensor domain, state, unit, and area assignment when possible.
- Remove personal data and credentials from logs or diagnostics before sharing them.
- Never share credentials, tokens, personal data, complete diagnostics, or unredacted entity payloads.
- For code changes, keep the coordinator focused on orchestration and keep `engine/` independent of Home Assistant modules.
- Update both English and Italian translations when changing user-facing text.
- Add or update tests for behavior changes and avoid changing entity IDs without an approved migration plan.
- Do not modify dashboard files under `examples/dashboard/` without maintainer approval.

## Local development

Python dependencies and test constraints are listed in `requirements_test.txt`.

```bash
make init
make test
make lint
```

Run the relevant checks before submitting a pull request. Use `make format` to apply Ruff formatting.

Use short-lived `feature/*` or `fix/*` branches and keep `main` stable. Do not
commit credentials, generated caches, or local AI prompts.

## Release process

- Releases use semantic versioning. The version in `custom_components/comfort_assistant/manifest.json` must match the Git tag without its `v` prefix (for example, manifest `0.2.0` and tag `v0.2.0`).
- Update the manifest and `pyproject.toml` together with `make bump-version VERSION=X.Y.Z` (or an explicit prerelease such as `X.Y.Z-beta.1`). Do not edit release versions manually.
- Update `CHANGELOG.md` with the user-visible changes and known limitations.
- Run HACS validation, hassfest, the test suite, lint, and a Home Assistant installation check before publishing a full GitHub release.
- Do not claim a Home Assistant quality scale level until the current requirements for that level have been reviewed and met.
- Propose a Conventional Commit message and obtain explicit confirmation before creating a commit.
