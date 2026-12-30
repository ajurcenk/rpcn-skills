---
id: 38
type: story
title: "Roll the newest pin to the latest Connect release"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: low
---

# Roll the newest pin to the latest Connect release

## Description

The weekly pin-roll job found Redpanda Connect v4.125.0, newer than the newest pin 4.123.0, and opened pull request #7 (branch `pin-roll/v4.125.0`, 2026-12-28). It replaced the pin in `tools/rpcn_versions.txt`, regenerated the indexes and the `rpcn-refs-version` stamps, and left the maintainer's checklist: re-prove the `SOURCES.md` rows and the curated facts on the new pin and move their "Applies to" upper end, spot-check the source index, update the tested-pin wording and the test project's checks that name 4.123.0, then make an eval record on the branch. Its CI run waits for approval (`action_required`); a pull request opened with the workflow token starts no CI run.

The skills keep working meanwhile: `rpcn_check` reads every component and field from the binary the user runs, and a binary newer than the references gets the newer-binary warning. Curated facts stay labelled as proved up to 4.123.0.

This story rebases the pin-roll branch onto `main` (it starts at 1e8f0a7), works the checklist, merges the test project's parked branch `runner-buffer-fix` (the benchmark scoring fix for buffered pipelines) in the same change, and makes one full eval record, since the pin roll changes every skill's hash.

Verify: the checklist in pull request #7, the validator with no fact errors, `tools/` tests on 4.100.0 and the new pin, the test project's tests, then a passing full eval record pushed to the branch and CI green before merging.

## References

- pull request — https://github.com/ajurcenk/rpcn-skills/pull/7, "Left to the maintainer"
- workflow — `.github/workflows/pin-roll.yml`
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-12, AD-14 and AD-15

## Notes

- Decision (2026-12-30, the user): deferred; the skills come first.
- Do it before the next release or epic close, or sooner when a user reports a difference on a release after 4.123.0. If a newer release is out by then, roll to that one: the weekly job opens a new pull request for it.
- After the roll, agent sessions run on the new newest pin (`RPCN_BINARY`).
- The full record costs about $110; ask before running it.
