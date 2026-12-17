---
id: 11
type: story
title: "rpcn-author's change proposals stay in their lane and go stale with their note"
parent: none
covers: []
after: []
assignee: ""
refined: true
hitl: false
risk: medium
---

# rpcn-author's change proposals stay in their lane and go stale with their note

## Description

The A4 review of the architecture spine (2026-12-15) found four gaps in rpcn-author's change mode (epic 8):
- M1: AD-6 doesn't limit which files Author may apply diffs to. A future Tune or Deploy proposal could make Author write another skill's file.
- M2: a `change@1` proposal doesn't count the design note it read as an input, so it stays `ready` after that note changes, and Author could apply a stale change.
- M3: a new request overwrites an unapplied proposal with no record.
- rpcn-author doesn't ship `handoff-header.md`, though `change-format.md` points at it.

This story fixes all four:
- AD-6 names the files Author may apply diffs to.
- A proposal lists every file it read, a design note included, so a changed note makes it stale.
- Before overwriting an unapplied proposal, Author says so in the reply, and notes it in the status block when headless.
- rpcn-author ships `handoff-header.md` through `shared.txt`.

It changes `skills/` and the spine, so it needs scenarios and an eval record.

## Requirements

Verify:
- Scenarios in the local test project pass 2/2: a proposal goes stale after its design note changes, and overwriting an unapplied proposal is reported.
- `sync_shared --check` shows the header file in rpcn-author.
- The validator passes, and the shared eval record passes.

1. **AD-6 names what Author may apply**
   **Given** a report or proposal with diffs
   **When** a skill reads AD-6's Proposing changes rule
   **Then** it names the files Author may apply diffs to: the second row of the Files and writers table, plus, from Author's own proposal only, the note's Deviations rows and `updated:` line
   **And** a diff against any other file is reported and never applied

2. **A proposal goes stale with its design note**
   **Given** a headless change run that read a ready design note
   **When** rpcn-author writes `<name>.change.md`
   **Then** `inputs` lists the note, even with no diff against it
   **And** once the note changes, `hash --check` reports the proposal not ready, so Step 7 applies nothing

3. **Writing over an unapplied proposal is reported**
   **Given** `<name>.change.md` exists and every one of its inputs still matches
   **When** a headless change run writes a new proposal over it
   **Then** the reply names the old proposal and quotes its Request
   **And** the status block's `open_questions` says so, and the run is not `blocked`

4. **rpcn-author ships the header doc**
   **Given** `change-format.md` says its header follows `handoff-header.md`
   **When** `sync_shared` runs
   **Then** `skills/rpcn-author/references/handoff-header.md` is a copy of `tools/shared/formats/handoff-header.md`

## Constraints

- rpcn-author's SKILL.md has 22 characters of room, so the directions live in `references/change.md` and `change-format.md`.

## References

- review — _bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/reviews/review-adversarial-a4.md, findings M1–M3
- review — _bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/reviews/review-currency-a4.md, finding 4
- architecture — _bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md, AD-6

## Notes

- Decision (2026-12-16): one of A5's four stories (user: "Start the next step"). Its record can be shared with the next story that changes `skills/`.
- Risk medium: it changes how Author applies and replaces proposals.
