---
id: 12
type: story
title: "The tools share one helper module"
parent: none
covers: []
after: []
assignee: ""
refined: true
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

1. **Each shared helper exists once**
   **Given** `tools/`
   **When** the code is read
   **Then** X.Y.Z parsing, the command runner (`Proc`, `Runner`, `make_runner`), the JSON-reporting argument parser and the SKILL.md `metadata:` block scan each exist once, in one stdlib-only helper module, and the tools that used a copy import it
   **And** `mine_failure_modes.py` reads the pins file through `fetch_rpcn.read_versions`, as the other tools do

2. **Behaviour does not change**
   **Given** each tool's existing tests
   **When** they run on both pins
   **Then** they pass, with every output, message, exit code and written file as before, and the old names (`pin_roll.Proc`, `pin_roll.vkey`, `release.vkey` and the like) still import

3. **`pin_roll.py` takes `--root`**
   **Given** `pin_roll.py --root <dir> --dry-run`
   **When** it runs
   **Then** it reads that tree, as `gen_refs`, `release` and `mine_failure_modes` do with `--root`

## Boundaries

- Must not change: any tool's output, exit codes or the files it writes.
- Out of scope: the three `plugin.json` readers (they fail in different ways on purpose) and the GitHub access styles. Unifying them would change behaviour.

## References

- retrospective — _bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync-retrospective.md, Findings F16, F18, F19; Action items A5

## Notes

- Decision (2026-12-17, user, at review): `mine_failure_modes` reads the pins file through `fetch_rpcn.read_versions` like the other tools, which accepts `#` comments and a leading `v` that the old reader refused (no current input differs). The new `test_tool_common.py` CI step stays.
- Decision (2026-12-16, Sofia at refinement): `pin_roll`'s exit codes stay as they are (the story allowed moving setup errors to exit 2, but nothing needs it), and `plugin.json` readers and GitHub access are left out, since each differs on purpose.
- Decision (2026-12-16): one of A5's four stories, the lowest priority (user: "Start the next step"). Best after story 9, which edits `pin_roll.py`.
