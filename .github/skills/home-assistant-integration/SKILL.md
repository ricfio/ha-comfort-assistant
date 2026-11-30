---
name: home-assistant-integration
description: Build, maintain, or review this repository's Home Assistant custom integration, including Home Assistant quality and HACS readiness.
---

# Home Assistant integration development

Use this skill for work on `custom_components/comfort_assistant`, its tests, packaging, or CI. Read `AGENTS.md` first; direct user instructions and `AGENTS.md` always take precedence over this skill and any external skill.

## Sources and authority

- Treat current [Home Assistant Contributors documentation](https://developers.home-assistant.io/) and [HACS publishing documentation](https://hacs.xyz/docs/publish/start/) as normative. Recheck the relevant pages when implementing because their requirements and APIs can change.
- Use the community [Home Assistant Developer skill](https://github.com/denysdovhan/home-assistant-developer/tree/main/skills/home-assistant-integration) as a secondary research aid only. It is not an official Home Assistant source; validate its advice against upstream docs and this repository's instructions.
- Do not copy remembered Home Assistant APIs or quality-scale requirements when an up-to-date upstream reference is available.

## Repository-specific invariants

- Keep `coordinator.py` as orchestration and `engine/` plus psychrometrics pure and independent of Home Assistant imports.
- Keep the adapter as the boundary from Home Assistant state to the domain engine. Entities expose engine results without reimplementing domain rules.
- Preserve existing entity IDs and naming unless the user explicitly approves a breaking change. Use the Area Registry; do not hardcode area IDs.
- Keep English and Italian translations synchronized and avoid hardcoded user-facing strings.
- Do not modify dashboard examples without explicit approval. Do not modify `TODO.md` unless directly relevant.
- Read `docs/decision_model.md` and other relevant domain docs before changing behavior; preserve their decision hierarchy.

## Quality and HACS review

- Establish the requested target quality level. If none is specified, assess against the current Home Assistant Bronze requirements and report gaps; do not silently expand implementation scope to higher tiers.
- For HACS integration readiness, verify the single integration under `custom_components/`, root `hacs.json`, required manifest keys, README, OSI-approved license, brand assets, and public GitHub repository metadata (description, topics, and issues). Distinguish local files from settings that can only be verified on GitHub.
- HACS validation and Home Assistant `hassfest` are separate checks. A passing HACS action does not certify Home Assistant quality-scale compliance.
- Report missing release requirements as explicit blockers; do not silence HACS checks with `ignore` unless the user approves a documented exception.

## Changes and verification

- Inspect existing implementation, tests, workflow files, and project scripts before changing conventions.
- Prefer small, reviewable changes. Add or update tests for behavioral changes and use the smallest relevant checks first, following `AGENTS.md` and the user's testing instructions.
- For CI workflows, use least-privilege token permissions, maintained/versioned actions, and Dependabot updates for GitHub Actions. Validate YAML and commands against the repository's actual `Makefile` and dependency constraints.
- Summarize changed files, checks run, remaining gaps, and the next release-relevant step.
