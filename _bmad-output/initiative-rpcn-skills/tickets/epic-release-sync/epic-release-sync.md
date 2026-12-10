---
tracker_id: ""
type: epic
title: "Release sync, versioning and failure modes"
parent: initiative-rpcn-skills
covers: [R10, R11, R18]
sources: []
companions: [_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md]
after: []
refined: true
risk: medium
status: done
---

# Release sync, versioning and failure modes

## Description

Keeps the version 1 skills accurate over time. References regenerate for each RPCN release. CI blocks removed components and invalid skills. Releases carry a version stamp and a list of retired names. Failure-mode entries mined from `redpanda-data/connect` GitHub issues ship in the skills.

## Outcome

Developers can trust that the skills match the current RPCN release and know real pitfalls (initiative R10, R11, R18).

## Requirements

- R1 (parent R11; AD-11, AD-5): `tools/gen_refs.py` writes a component index for the newest pin into `tools/shared/generated/`. The index gives each category's components with their status (`stable`, `beta`, `experimental` or `deprecated`), and the components removed since the floor. Nobody edits it by hand. It is met when two runs on the same pin give identical bytes, and CI's drift check fails a hand edit.
- R2 (parent R11; AD-11): the validator scans every SKILL.md, hand-written reference and eval prompt, and fails on a deprecated or removed component (from the index) used as a component: in backticks, fenced code or YAML keys. Plain prose never matches. It is met by validator tests: `` `kafka` `` in a code span fails, and the two "Kafka Connect" trigger negatives pass.
- R3 (parent R18; AD-12): every SKILL.md carries `metadata.rpcn-refs-version`, and `rpcn_check`'s `REFS_VERSION` holds the same pin. The validator fails a `plugin-version` that differs from `.claude-plugin/plugin.json`, and an `rpcn-refs-version` that differs from the index's pin. It is met by validator tests and a green CI.
- R4 (parent R18; AD-12): each skill warns before using its references when `rpcn_check binary` reports `newer_than_refs: true`, naming both versions. It is met by a scenario per skill whose refs stamp is older than the binary.
- R5 (parent R11; AD-14): a weekly CI job detects a new RPCN release. It regenerates the index, rolls the newest pin in `tools/rpcn_versions.txt`, and opens a pull request it never merges. It is met by a dry run against a faked newer release that shows the branch's regenerated index and rolled pin.
- R6 (parent R18; AD-12): a release tool, run from a green `main`, makes a stamp commit (every SKILL.md's `plugin-version` and `rpcn-refs-version`) and tags it `v<version>`. `retired.toml` stays the list of names never reused. It is met by a run on a test checkout: the validator passes and the tag is on the stamp commit.
- R7 (parent R10; AD-11, AD-15): each skill has `references/failure-modes.md` with at least one entry. An entry has a Symptom, a Cause, a Fix, a Source (a `redpanda-data/connect` GitHub issue URL) and Fixed in (an RPCN version, or "open"). A tool proposes candidates from the repository's closed bug issues, and the user picks. Each entry's behaviour claim has a `SOURCES.md` row proved on 4.100.0 and the newest pin. It is met when the validator checks the entry shape and every version 1 skill has an entry.
- R8 (parent R10, R11; AD-2, AD-11, AD-15, 2026-12-05): behaviour facts that more than one skill uses live once in `tools/shared/facts/` in the AD-11 facts-only shape, and every failure-mode source in `tools/shared/failure-modes/`. A source-reading Proof names only components on `tools/shared/facts/outside-services.md`; any other fact is proved by a binary test on both pins. It is met when the validator fails a facts file out of shape or outside `facts/`, and a source-reading Proof for a component not on the list, and every `SOURCES.md` row passes.

## Constraints

- CI holds no Claude credentials, and evals run locally. Every change under `skills/` carries a passing eval record (AD-14), the weekly job's pull request included: the maintainer runs it.
- The index is built from the newest pin only (AD-5). Skills keep asking the installed binary for components and fields: the index serves the checks, not the skills.
- Shared files reach the skills only through `tools/shared` and `sync_shared` (AD-2).
- Every SKILL.md stays at or under 4,803 characters, and every description at or under 1,024. Today rpcn-author has 154 characters of room, rpcn-design 178 and rpcn-test 68, so the R4 warning is short or lives in a reference.
- Records run 2 times per case. Agent sessions run on the newest pin, and checks run on both pins.

## Done when

- After an RPCN release, references are regenerated within a week, and a change that mentions a removed component is blocked in CI.
- A skill warns when the installed binary is newer than its references' stamp.
- The validator blocks a merge with an invalid name, description or file reference.
- At least one curated failure-mode entry per version 1 skill ships, each naming its GitHub issue.

## Boundaries

- In: reference regeneration, the deprecated-component gate, the release stamp and binary-newer warning, the retired-names list, the skill validator in CI, and failure-mode entries curated by Aleksej.
- Out: new lifecycle skills, and failure-mode sources beyond GitHub.

## References

- parent — `_bmad-output/initiative-rpcn-skills/initiative-rpcn-skills.md`, section Requirements
- research — `_bmad-output/initiative-rpcn-skills/brief-rpcn-skills/addendum.md`
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`: AD-2, AD-5, AD-11, AD-12, AD-14, AD-15, AD-16

## Notes

- Decision (2026-11-28, user): the weekly pin-roll pull request gets its eval record from the maintainer, who runs `run_evals.py` locally. Generated files stay in the skills hash.
- Decision (2026-11-28, user): the generated references are an index for checks only. The validator's scan and `rpcn_check`'s `refs_version` read it; skills keep asking the binary. An offline skill reference was declined.
- Decision (2026-11-28, user): failure modes are curated by a tool proposing closed bug issues, and the user picks (hitl). Hand-picking only was declined.
- Decision (2026-11-28, user): the deprecated scan matches only code spans, fenced code and YAML keys. An allowlist was declined.
- Decision (2026-11-28, user): nine stories, with story 1 (`gen_refs` and `REFS_VERSION`) as the tracer and the weekly job next as the least certain. Records are grouped: story 1 alone, stories 4 and 5 together, stories 8 and 9 together. Stories 2, 3, 6 and 7 change only `tools/` and CI, so they need no record of their own.
- AD-11's deprecated-component scan must not flag the plain phrase "Kafka Connect" in two trigger negatives, or must exempt them: `evals/rpcn-test__miss_kafka_connect/prompt.md` (deferred from story 1.7) and `evals/rpcn-author__miss_kafka_connect/prompt.md` (deferred from story 2.4). Both are in `_bmad-output/initiative-rpcn-skills/deferred-work.md`; the second was handed here by epic 2's refactor sweep (2026-11-20).
- Decision (2026-12-05, user): a new story 10, "Shared facts follow the AD-11 shape", brings the 2026-12-05 cache work in line with AD-11 and AD-15 (R8). It goes after story 8, and the sweep (story 9) also waits on it. Folding it into the sweep was declined: the sweep stays cleanup-only. Stories 8, 10 and 9 share one eval record.
- Decision (2026-12-10, user): epic 4 is done. All 10 stories are done, and the retrospective (`epic-release-sync-retrospective.md`, verdict accepted-with-open-items) checked R1–R8 and Done when against the evidence. Its open items are tracked outside this epic:
  - A1, the next story, before the pin roll: a pin roll fails CI until every fact's "Applies to" range reaches the newest pin, and a `binary test:` Proof names a test that exists. The user decides whether it is standalone or goes in epic 9.
  - A2: close PR #3 (4.121.0) and roll to 4.122.0 from the current `main`, after A1.
  - A3: gitignore `evals/results/*.failed-*.json`.
  - A4 (proposed): the architect reconciles AD-12's Stamp rule with `release.py`, and adds `change@1` to AD-6.
  - A5 (proposed): a backlog story for the category-aware deprecated scan, the pin-roll lifecycle and a shared tools helper.
