# Release checklist

Use this checklist for every Comfort Assistant release. Replace `[VERSION]`
with the exact version from `custom_components/comfort_assistant/manifest.json`.
The release is not ready until all blocking checks are complete or an explicit
maintainer decision documents the exception.

## Release scope

- [ ] Confirm the target version and release type (stable, beta, release candidate).
- [ ] Confirm the user-visible scope and affected entities, configuration, and migrations.
- [ ] Confirm known limitations and document them in the changelog and README when relevant.
- [ ] Confirm no planned but incomplete feature is presented as supported.

## Repository and metadata

- [ ] Confirm the working tree contains only intentional changes.
- [ ] Confirm no credentials, tokens, personal data, generated caches, or local AI prompts are included.
- [ ] Run `make bump-version VERSION=[VERSION]` to update `manifest.json` and `pyproject.toml` together.
- [ ] Confirm the two version fields are identical.
- [ ] Update `CHANGELOG.md` manually with user-visible changes, requirements, and limitations.
- [ ] Confirm README installation, configuration, removal, troubleshooting, and supported behavior are current.
- [ ] Confirm English and Italian translations are synchronized.

## Automated validation

- [ ] Recreate the environment with `make init` when dependencies or the environment are stale.
- [ ] Run `make test`.
- [ ] Run `make lint`.
- [ ] Run the translation, manifest, YAML, and engine-purity checks when applicable.
- [ ] Run `git diff --check`.
- [ ] Review the complete diff and generated file list.

## Home Assistant and HACS validation

- [ ] Pass the GitHub `quality.yml` workflow.
- [ ] Pass HACS validation in `validate.yml`.
- [ ] Pass hassfest in `validate.yml`.
- [ ] Install the candidate in Home Assistant `[MINIMUM_HA_VERSION]` or newer.
- [ ] Test setup, reload, unload, and removal.
- [ ] Test configured inputs, optional inputs, unavailable/invalid data, and diagnostics.
- [ ] Confirm entity IDs, unique IDs, translations, and device/area associations.
- [ ] Confirm no blocking errors appear in Home Assistant logs.

## Publication

- [ ] Confirm repository description, topics, issues, license, and brand assets on GitHub.
- [ ] Create the release tag `v[VERSION]` only after all checks pass.
- [ ] Publish the GitHub release with the changelog notes.
- [ ] Verify HACS/manual installation and the README links after publication.
- [ ] Record post-release issues and follow-up work for the next iteration.

## Blocking criteria

The following block publication unless explicitly accepted and documented:

- failing local tests, lint, type checks, HACS validation, or hassfest;
- reproducible defects in installation, configuration, entity creation, or core evaluation;
- inconsistent versions, translations, or release documentation;
- missing or invalid required brand assets;
- undisclosed credentials or personal data in the release contents.

Known model limitations, heuristic calculations, and non-predictive behavior are
not release blockers by themselves when clearly documented.
