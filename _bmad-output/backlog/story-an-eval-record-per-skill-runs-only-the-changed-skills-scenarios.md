---
id: 14
type: story
title: "An eval record per skill runs only the changed skills' scenarios"
parent: none
covers: []
after: [13]
assignee: ""
refined: false
hitl: false
risk: high
---

# An eval record per skill runs only the changed skills' scenarios

## Description

Today one hash covers all of `skills/` (`tools/eval_record.py` `skill_files`), so any change to any skill re-runs every scenario of every skill. That's about $88 of the record's ~$100, even when only one skill changed. For story 9.1, the rpcn-explain scenarios cost about $1.60, and the rest re-proved three unchanged skills.

This story gives each skill its own hash over its own folder, and its own scenario records:
- A record runs the full trigger suite every time (about $11), because routing depends on every description. It also runs the scenarios of each skill whose hash changed.
- A change to a shared file changes the copy in every skill that carries it, so those skills' scenarios all run. That is correct, not a gap. Shared files are `rpcn_check`, the facts, the formats and the failure modes.
- Cross-skill chains (`chain_*`, `npx_*`, comparisons) run when any skill they install changed.
- `eval_record_check.py` in CI passes when, for each skill, a passing record matches its current hash, and the trigger suite's record matches all current descriptions.

The full run stays available and is the default for epic closure and a release: a flag (for example `--full`) runs every scenario of every skill. A record says which it was.

## Requirements

Verify:
- Offline tests cover:
  - a change in one skill runs only its scenarios and the chains that install it;
  - a change to a shared source runs every skill that copies it;
  - the trigger suite always runs;
  - `--full` runs everything;
  - `eval_record_check` fails when any skill's hash has no passing record.
- One real scoped record and one full record pass. The spine's AD-13 and AD-14 are amended before the build (a `bmad-architecture` update).

## Constraints

- It needs an architecture decision first: AD-13 (evals) and AD-14 (CI and release) now tie one record to the whole `skills/` hash.
- The full record stays available, and is required before an epic closes and before a release (user, 2026-12-18).
- Agent sessions run on the newest pin, and eval records run 2 times per case. CI has no Claude credentials.

## References

- tool — `tools/eval_record.py` (`skill_files`, about l.89-103), `tools/run_evals.py` (`list_scenarios`, about l.141), `tools/eval_record_check.py`
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-13 and AD-14

## Notes

- Decision (2026-12-18, user): added to the backlog, and the full-test option is kept for a final end-to-end run.
- After 13: both change `run_evals.py`. 13 is the smaller, safer step.
- Estimated saving: roughly $150–200 across epic 9's remaining record batches C and D. Batch B changes the synced `rpcn_check` copy in every skill, so it would still run everything.
- Epic 9 retro A4 (2026-12-23): two skill fixes cost $197.21 of full re-runs in epic 9, because `--retry` refuses a changed skills hash: bug 15 cost $88.12 and the batch D fix $109.09. Next step: the AD-13 / AD-14 decision with the architect, then refine this story.
