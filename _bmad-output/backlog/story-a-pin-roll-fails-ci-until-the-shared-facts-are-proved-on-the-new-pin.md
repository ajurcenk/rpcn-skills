---
id: 7
type: story
title: "A pin roll fails CI until the shared facts are proved on the new pin"
parent: none
covers: []
after: []
assignee: ""
refined: true
hitl: false
risk: medium
---

# A pin roll fails CI until the shared facts are proved on the new pin

## Description

A roll moves the newest pin, `REFS_VERSION` and the SKILL.md stamps. Each shared fact's "Applies to" range keeps its old upper end, and nothing fails. So the roll can merge with green CI while the skills rely on facts never proved on the new pin, and the binary-newer warning stays quiet. This story does three things:
- The validator fails a fact whose range does not reach the index's pin.
- The pin-roll job's checklist names `tools/shared/facts/`.
- The validator fails a `binary test:` Proof that names no existing test.

It changes `tools/` only, and it lands before the 4.122.0 roll.

## Requirements

Verify:
- Validator tests show three things:
  - A fact whose "Applies to" upper end is below the index pin fails, and one equal to it passes.
  - A `binary test:` Proof naming a test that does not exist fails, and one naming an existing test passes.
  - Today's repository passes.
- Pin-roll tests show the pull request's checklist and its "lines naming" list cover `tools/shared/facts/`.
- All `tools/` suites pass on both pins.

1. **A fact's range reaches the pin** (epic 4 R8)
   **Given** a shared facts file whose entry says "Applies to: 4.100.0–X"
   **When** the validator runs with the component index at pin P
   **Then** it fails when X is not P, naming the fact id, X and P
   **And** it passes when X is P

2. **A binary-test Proof names a real test** (epic 4 R8)
   **Given** a fact whose Proof is `binary test: <name>`
   **When** the validator runs
   **Then** it fails when no test of that name exists in the rpcn_check test suite, naming the fact id and the test
   **And** it passes when the test exists

3. **The roll's checklist covers the facts** (epic 4 R5)
   **Given** a pin-roll proposal from pin N to pin M
   **When** the job writes the pull request body, in a dry run or for real
   **Then** its checklist asks the maintainer to re-prove each fact on M and move its "Applies to" upper end to M
   **And** its "lines naming N" list includes the matching lines in `tools/shared/facts/`

4. **Today's tree passes**
   **Given** the repository at this story's baseline
   **When** the validator and every `tools/` test suite run on both pins
   **Then** all pass with no change to any fact

## Boundaries

- Must not change: the facts' shape rules (AD-11) or the source-reading rule for outside services (AD-15, epic 4 R8).
- Must not change: the pin-roll job's never-merge behaviour and its existing checklist items.

## References

- retrospective — _bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync-retrospective.md, Findings F1 and F4, Action items A1
- parent — _bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync.md, Requirements R5 and R8
- architecture — _bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md, AD-11 and AD-15

## Notes

- Decision (2026-12-10): the user said "start A1" after Sofia recommended a standalone backlog story. It is standalone rather than in epic 9, so the 4.122.0 roll is not held up by epic 9's refinement.
- Risk medium: a wrong check either lets a roll merge with unproved facts or blocks every roll.
