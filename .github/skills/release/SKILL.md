---
name: comfort-assistant-release
description: Prepare and validate a Comfort Assistant release when the task involves versioning, changelog updates, release readiness, HACS publication, or pre-release checks.
---

# Comfort Assistant release workflow

Use this skill for release preparation and release-readiness reviews. Keep
`AGENTS.md` as the repository-wide authority and use
`docs/release/checklist.md` as the current release checklist.

## Before acting

- Read `AGENTS.md`, `docs/release/checklist.md`, `README.md`,
  `CONTRIBUTING.md`, and `CHANGELOG.md`.
- Read `.github/skills/home-assistant-integration/SKILL.md` when the release
  involves Home Assistant, HACS, CI, or integration validation.
- Inspect Git status, current branch, current manifest version, workflows, and
  repository metadata. Preserve unrelated changes.
- Ask for the target version if it was not supplied.

## Release procedure

1. Compare the requested scope with the implementation and documentation.
2. Update only the required release documentation and changelog entries.
3. Change versions only with `make bump-version VERSION=X.Y.Z` (including
   supported prerelease forms). Keep `manifest.json` and `pyproject.toml`
   identical.
4. Run the relevant local checks, then the complete release checklist when
   preparing a publication.
5. Review the complete diff, Git status, and generated file list.
6. Report passed checks, unavailable checks, blockers, and remaining gaps.

## Validation expectations

For a release candidate, validate tests, Ruff, formatting, mypy, translations,
manifest/YAML files, engine purity, HACS, hassfest, and installation in the
minimum supported Home Assistant version when the environment permits it.
Do not claim release readiness while a blocking check is pending or unavailable.

## Safety and authorization

- Do not run `git add`, `git commit`, `git init`, remote configuration, or
  `git push`; the user performs those operations.
- Do not delete files, entities, or code without explicit approval.
- Do not modify dashboard examples without explicit approval.
- Never expose credentials, tokens, personal data, complete diagnostics, or
  unredacted payloads.
- End each release iteration with one Conventional Commit proposal based on
  the actual diff.
