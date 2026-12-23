---
id: 17
type: story
title: "The source index and the eval runner close their edge cases"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: low
---

# The source index and the eval runner close their edge cases

## Description

These are the low-priority edge cases from the epic 9 retrospective (retro A6). The lenses found each one in code, and none has happened in a run. Pick, with the user, which ones to fix and which to document:

- **RCL reuse check (F11).** A deterministic runner check: fail when any 6-word run of an RCL fixture's comments appears in the reply.
- **Between-pins lookup (F14).** A binary between two pins (such as 4.112.0) gets the floor pin's source index, so a component added since the floor is "component not indexed". Either look it up in the newest pin's index too, verified by the registration check, or make the message say the index is behind.
- **A third build-tag limit (F15).** Any positive build tag (`linux`, `cgo`) skips a file, so a `!linux` stub could be indexed silently. Evaluate the expression for the target platform, or document it in `gen_refs`.
- **`EVAL_`-only base URL (F17).** Only `EVAL_RPCN_SOURCE_BASE_URL` overrides the source base, as AD-4's note says, not the plain `RPCN_SOURCE_BASE_URL`.
- **Retry and gate (F18–F20):**
  - `--retry` also refuses when the test project's `skills-lock.json` changed;
  - a missing result for an ungated scenario stays ungated;
  - a record with no gated row doesn't pass;
  - a carried row is marked as carried.
- **Runner `[answer]` edge cases (F21):**
  - a label's id needs a right boundary;
  - an empty reply fails a table that has only `must_not_match`;
  - `{fixtures}` is URL-quoted inside a `file://` base.
- **Whitespace (retro A3).** `reply_contains` collapses whitespace, so a label wrapped across lines still matches.

Verify: an offline test for each item fixed, in `tools/tests/` or the test project's `tests/`. Run all `tools/` suites on both pins, and the test project's tests.

## References

- retrospective — `_bmad-output/initiative-rpcn-skills/tickets/epic-component-questions/epic-component-questions-retrospective.md`, findings F11, F14, F15, F17–F21 and actions A3 and A6
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-4, AD-10, AD-13

## Notes

- Decision (2026-12-23, user): opened from the epic 9 retro's A6, at low priority.
- A change to the test project's `run_scenarios.py` (F19–F21 and the whitespace item) makes `--retry` refuse. So the next record after it must be a full run: land these items just before a record that is full anyway.
