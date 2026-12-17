---
id: 11
type: story
title: "rpcn-author's change proposals stay in their lane and go stale with their note"
parent: none
covers: []
after: []
assignee: ""
refined: false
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

## Constraints

- rpcn-author's SKILL.md has 22 characters of room, so the directions live in `references/change.md` and `change-format.md`.

## References

- review — _bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/reviews/review-adversarial-a4.md, findings M1–M3
- review — _bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/reviews/review-currency-a4.md, finding 4
- architecture — _bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md, AD-6

## Notes

- Decision (2026-12-16): one of A5's four stories (user: "Start the next step"). Its record can be shared with the next story that changes `skills/`.
- Risk medium: it changes how Author applies and replaces proposals.
