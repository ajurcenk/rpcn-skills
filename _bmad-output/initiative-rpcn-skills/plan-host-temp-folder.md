---
title: 'Copies go in the temp folder the host names, else /tmp'
type: 'feature'
ticket: ''
created: '2026-12-08'
status: 'built'
baseline_revision: 'c8c750b10858601cf864a73c7304dfc990efdf01'
route: 'oneshot'
route_source: 'auto'
risk: 'low'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** rpcn-test (`dry-run.md`, `fix-check.md`) and rpcn-author (`change.md` section 4) fix `<system temp dir>` as `/tmp`. The RPCN VS Code extension sets the agent's `TMPDIR` to a folder of its own, names it in its prompt, and denies writes to `/tmp`. So in the extension, the dry run, the fix checks and author's diff checks can't write their copies. This is the optional part of the extension's change request `rename-the-samples-file.md` (2026-12-08). The samples-file rename there is superseded and is not done; the user chose this part only.

**Approach:**
- In all three places, `<system temp dir>` becomes the temp folder the host names (such as a `TMPDIR` its prompt gives), else `/tmp` (on Windows, `%TEMP%`).
- Keep "never run a command to learn it or the session ID", the session-ID folder names, the 8-random-letters fallback, and "never beside the pipeline".
- No SKILL.md change. The fix goes in the shared eval record with 4.8, 4.10 and 4.9.

</frozen-after-approval>

## Implementation Notes

Oneshot: the same short wording in three reference files.

## Review Triage Log

Pass 1 (quick lens), 2026-12-08: 3 findings, 0 high, 0 medium, 1 low, 2 false.

- low, patched: `change.md` section 4 was only partly rewrapped; it's now rewrapped.
- false: "the temp folder the host names" also covers Claude Code's own session temp folder (its scratchpad). That is the rule's intent: a host-named temp folder is outside the run folder, as `/tmp` is. The shared eval record runs on it. When `TMPDIR` is set but not named, the copies still go to `/tmp`: the extension names its folder in its prompt (the change request).
- false: no verification results recorded, and no eval record. Not a defect: verification passed (validator, sync, 581 tests on both pins), and the record is shared with 4.8, 4.10 and 4.9 by design.

## Verification

**Commands:**
- `uv run tools/validate_skills.py`, `uv run tools/sync_shared.py --check` -- expected: exit 0
- `RPCN_TEST_BINARIES=/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.120.0/redpanda-connect uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q` -- expected: all pass
