---
id: 25
type: story
title: "A changelog and a version rule say what each release changes"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: low
---

# A changelog and a version rule say what each release changes

## Description

The repo stamps a version (0.1.0) into the plugin, every SKILL.md and `rpcn_check`, and the release tool checks only that a new version is newer (AD-12). There is no changelog, no release tag yet, and no rule for which part of the version a change moves. A description change is tested against the trigger record in CI (AD-14) but is not tied to the version, though the description decides when a skill fires. The `rpcn-refs-version` stamp moves with each pin roll, without a release. So anyone who pins an rpcn-skills commit, such as the VS Code extension, must read the git log to learn what changed and whether it breaks them.

This story adds `CHANGELOG.md` with an `Unreleased` section, and a version rule:
- **Changelog lines:** each story or bug build adds one line per changed skill, and the release turns `Unreleased` into `X.Y.Z — <date>`.
- **Version rule:**
  - **major:** a skill's description changed, a skill was added or retired, or a hand-off format changed (design note, test report, change file, status block; AD-6, AD-7, AD-8);
  - **minor:** new behaviour, new scenarios, or a pin roll;
  - **patch:** wording or fixes that change no trigger and no format.
- **Release check:** the release refuses a smaller bump than the change needs.

Verify:
1. `tools/` tests show the release refusing too small a bump for each tier, and turning `Unreleased` into the release's section.
2. A build's step adds its changelog line.
3. The validator and CI pass.

## References

- book — https://learning.oreilly.com/library/view/agent-skills/0642572327590/ch03.html, Agent Skills (Lucas Soares), chapter 3, "Version the Skill, Not Just the Output" and "Maintaining Skills in Production"
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-12 and AD-14

## Notes

- Source: chapter 3 of the book above, checked against the rpcn skills on 2026-12-24.
- Open question: the exact tiers above. Settle them with the user and Winston, and write them into AD-12 before the build.
- Open question: does the rule apply before 1.0? Semantic versioning lets a 0.x version break in a minor.
- Open question: does CI fail a change under `skills/` that adds no changelog line? If yes, AD-14 changes too.
- Open question: does a pin roll get its own changelog entry, since it moves `rpcn-refs-version` without a release?
- Open question: where the build adds its line. bmad-build's commit step is the natural place, but that is a BMad customization, not repo code.
- It changes `tools/` and the repo root, not `skills/`, so no eval record is needed unless the tiers change a skill's text.
