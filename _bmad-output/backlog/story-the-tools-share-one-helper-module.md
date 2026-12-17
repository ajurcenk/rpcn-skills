---
id: 12
type: story
title: "The tools share one helper module"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: low
---

# The tools share one helper module

## Description

Epic 4's tools each re-solve the same problems:
- X.Y.Z parsing is copied three times.
- So are reading `plugin.json` and the SKILL.md stamp rewrite.
- The runner seam, the argument-parser helper and the GitHub access are copied too.

`pin_roll.py` also has no `--root` and uses different exit codes from the other tools. This story moves the shared code into one helper module under `tools/`, and gives `pin_roll.py` the common CLI conventions. Behaviour does not change. It changes `tools/` only.

## Requirements

Verify:
- Every `tools/` suite passes unchanged on both pins, apart from tests that import a moved name.
- Each copy named in the retro's F16 exists once.
- `pin_roll.py --root` works.

## Boundaries

- Must not change: any tool's output, exit codes (beyond `pin_roll`'s setup errors moving to exit 2), or the files it writes.

## References

- retrospective — _bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync-retrospective.md, Findings F16, F18, F19; Action items A5

## Notes

- Decision (2026-12-16): one of A5's four stories, the lowest priority (user: "Start the next step"). Best after story 9, which edits `pin_roll.py`.
