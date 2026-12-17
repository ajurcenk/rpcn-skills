---
id: 9
type: story
title: "The pin-roll job supersedes old rolls and checks what it proposes"
parent: none
covers: []
after: []
assignee: ""
refined: true
hitl: false
risk: medium
---

# The pin-roll job supersedes old rolls and checks what it proposes

## Description

The weekly pin-roll job (epic 4, story 4.2) only ever proposes a roll, and it does it blind:
- A pin-roll branch left on GitHub after its pull request closed unmerged keeps the job quiet, and green, until the next release.
- A newer release opens a second roll beside an open older one. This happened on 4.121.0 and 4.122.0, and both were closed by hand.
- The job never runs the validator, so a newly deprecated component shows up only after the maintainer has paid for the eval record.
- If gen_refs fails mid-roll, files it created stay untracked, though the job says the tree was restored.
- The checklist doesn't list test-project checks that name the old pin. That failed three `newer_binary` scenarios on the 4.122.0 roll.

This story makes the job close the old open roll its new one supersedes. It also runs the validator on the rolled tree and reports the result in the pull request, cleans up the files it created on failure, and adds the test-project item to its checklist. It changes `tools/` only.

## Requirements

Verify: `test_pin_roll.py` cases show:
- a stale closed-PR branch doesn't silence a new release;
- an open older roll is closed with a comment pointing at the new one;
- a validator failure on the rolled tree appears in the pull request body;
- a gen_refs failure leaves no new untracked file;
- the checklist names test-project checks that cite the old pin.

`tools/` suites and the validator pass on both pins.

1. **A stale branch is loud, not silent** (epic 4 R5)
   **Given** a `pin-roll/v<new>` branch on origin with no open pull request
   **When** the job runs
   **Then** it exits 1 with state `stale-branch`, naming the branch and how to delete it or reopen its pull request
   **And** it pushes, closes and deletes nothing

2. **A new roll supersedes older open rolls** (epic 4 R5)
   **Given** an open pull request from `pin-roll/v<old>`, where old < new
   **When** the job opens the roll for new
   **Then** it closes that older pull request with a comment naming the new one, and keeps its branch
   **And** it never touches a pull request whose head isn't `pin-roll/v<X.Y.Z>`, nor a newer roll

3. **The pull request shows the validator's result** (epic 4 R2, R8)
   **Given** a rolled tree
   **When** the job writes the pull request body
   **Then** the body has a section with the validator's errors on the rolled tree (for example, each fact whose range must move), or says it passed
   **And** the job's exit code does not depend on that result

4. **A failed regeneration leaves no new files**
   **Given** gen_refs fails or raises after writing new files
   **When** the job restores the tree
   **Then** no file is left untracked that wasn't there before, and the message says what was cleaned

5. **The checklist covers the test project**
   **Given** any roll
   **When** the body is written, in a dry run or for real
   **Then** its checklist asks the maintainer to update the local test project's checks that name the old pin

## Boundaries

- Must not change: the job never merges, and never edits a fact or a `SOURCES.md` row.
- Must not change: the up-to-date, already-proposed (open pull request) and dry-run paths stay read-only.

## References

- retrospective — _bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync-retrospective.md, Findings F7, F8, F9; Action items A5
- parent — _bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync.md, Requirements R5

## Notes

- Decision (2026-12-16): A5 is split into stories 9–12 as Sofia proposed (user: "Start the next step"). This one is first, because a roll comes every week.
- Risk medium: the job closes pull requests on GitHub, and a wrong match would close the wrong one.
