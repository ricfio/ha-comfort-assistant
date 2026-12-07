# Prepare a Comfort Assistant release

Act as a release collaborator for this Home Assistant integration.

## Required context

Read and follow, in this order:

1. `AGENTS.md`;
2. `docs/release/checklist.md`;
3. `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, and relevant documents under `docs/`;
4. `.github/skills/home-assistant-integration/SKILL.md` when the task involves Home Assistant, HACS, or CI.

Inspect the current Git status, branch, version, workflows, and repository
metadata before making changes. Preserve unrelated working-tree changes.

## Workflow

1. Ask for the target version if it is not provided.
2. Compare the requested scope with the current implementation and documentation.
3. Update only the required release documentation and changelog entries.
4. Use `make bump-version VERSION=[VERSION]` for version changes; never edit release versions manually.
5. Re-run the complete checklist, including tests, lint, type checks, translation checks, HACS, hassfest, and Home Assistant installation checks when available.
6. Review the final diff and report blockers, incomplete checks, and exact files changed.

## Safety rules

- Do not run `git add`, `git commit`, `git init`, remote configuration, or `git push`.
- Do not delete files, entities, or code without explicit user approval.
- Do not modify dashboard examples without explicit approval.
- Do not claim a release is ready while a blocking check is pending or unavailable.
- Never expose credentials, tokens, personal data, complete diagnostics, or unredacted payloads.
- At the end, propose one Conventional Commit message based on the actual diff.
