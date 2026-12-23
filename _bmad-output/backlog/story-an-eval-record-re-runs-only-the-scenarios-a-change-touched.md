---
id: 14
type: story
title: "An eval record re-runs only the scenarios a change touched"
parent: none
covers: []
after: [13]
assignee: ""
refined: true
hitl: false
risk: high
---

# An eval record re-runs only the scenarios a change touched

## Description

Today, any change under `skills/` makes the next record re-run every scenario of every skill. That cost $197.21 in epic 9, for two fixes that each touched only two skills.

After this story, a record keeps every scenario pass that is still valid and re-runs only the rest, as AD-13 (Records, Valid pass, Coverage, What a record runs) and AD-14 (the eval-record check, Release, Epic close) now say. A pass is valid while every skill the scenario installs, its folder, the runner and the pins are unchanged.

CI still needs one passing record for the current skill content. That record may now be scoped, as long as its coverage covers every skill at its current hash. A release still needs a full record.

## Requirements

1. **Each skill has its own hash, and the skills share a descriptions hash** (AD-13 Records)
   **Given** the repo
   **When** `tools/eval_record.py` computes the hashes
   **Then** each skill's hash covers the same files and exclusions as the whole skills hash, limited to `skills/<skill>/`, with repo-relative paths, in one shared function
   **And** the descriptions hash covers every skill's frontmatter `name` and `description`, parsed as `validate_skills.py` parses them, in name order
   **And** changing a file in one skill changes only that skill's hash and the whole hash. A change to a description also changes the descriptions hash.

2. **A record is schema 2 and holds what a later run needs to judge its passes** (AD-13 Records)
   **Given** any run of `tools/run_evals.py`
   **When** it writes its record
   **Then** the record has `schema: 2`, the whole skills hash, each skill's hash, the descriptions hash, its `mode` (`full`, `scoped` or `retry`), the test project's HEAD, and the hashes of `run_scenarios.py`, `arms.toml` and `tools/rpcn_versions.txt`
   **And** each scenario entry holds its `install` list, the hash of each skill it installs, its folder's hash, its result and whether it was run or carried
   **And** the record lists the skills it covers, each at its hash
   **And** its file name carries the date, the 12-character whole-hash prefix and the mode, so a scoped and a full record of the same day and hash never overwrite each other.

3. **A scoped run re-runs only scenarios with no valid pass** (AD-13 Valid pass, What a record runs)
   **Given** a committed passing schema-2 record, then a change to one skill
   **When** `tools/run_evals.py` runs with no mode flag
   **Then** it runs the whole trigger suite
   **And** it runs every gated scenario that installs the changed skill, including chains and `npx_*` scenarios that install it beside others
   **And** it runs every scenario whose folder changed or that is new
   **And** it carries every other scenario's valid pass from committed records, and names each carried pass and its source record in the record
   **And** a change to `run_scenarios.py`, `arms.toml` or the pins makes no pass valid, so every gated scenario runs.
   **And** with `--plan`, it prints the trigger suite, the scenarios it would run and the passes it would carry, and starts no session.

4. **Coverage is computed and stated** (AD-13 Coverage)
   **Given** a run's own results and the passes it carried
   **When** the record is written
   **Then** it covers a skill only when every gated scenario that installs that skill has a valid pass
   **And** ungated scenarios (`gate = false`) and `compare` scenarios never count toward coverage
   **And** the record passes only when it covers every skill, the trigger gate passes, and every scenario it ran passes, as AD-13 Gate says today.

5. **The full and retry modes keep their meaning** (AD-13 What a record runs)
   **Given** any state
   **When** `--full` is given
   **Then** every scenario runs and nothing is carried. `--with-compare` is still a separate flag, and `--full` does not imply it.
   **When** `--retry` is given
   **Then** it re-runs the failed scenarios and every scenario without a valid pass, and carries the rest, as in the scoped mode
   **And** neither a scoped nor a retry record ever counts as `full`.

6. **The run refuses when its inputs are unsafe** (AD-13, AD-2)
   **Given** the `sync_shared` drift check reports drift, or a file sits directly under `skills/` outside every skill folder
   **When** `tools/run_evals.py` starts, or `tools/eval_record_check.py` runs
   **Then** the run refuses before any paid session, naming the problem
   **And** the check fails on a file directly under `skills/`.

7. **CI accepts one record that covers every skill** (AD-14 the eval-record check)
   **Given** the committed records
   **When** `tools/eval_record_check.py` runs in CI, with no test project and no network
   **Then** it passes when one passing record has the current whole skills hash, and either:
     - it is schema 2, lists every current skill at its current hash as covered, and has the current descriptions hash; or
     - it is schema 1, which counts only by that whole-hash match.
   **And** it fails, naming each uncovered skill, when no record does.

8. **A release still needs a full record** (AD-14 Release)
   **Given** only scoped or retry records for the current whole hash
   **When** `tools/release.py` checks for a record
   **Then** it refuses, and it accepts only a passing `mode: full` record of either schema for that hash.

9. **The proof runs on real records** (with the user's go-ahead, paid)
   **Given** the merged change
   **When** the user runs one full schema-2 record, then makes a one-skill change and runs one scoped record
   **Then** both pass
   **And** the scoped record runs only the trigger suite and the scenarios that criterion 3 names.

## Boundaries

- Must not change:
  - the test project's `run_scenarios.py` and its scenarios (`run_evals.py` reads `install` and `gate` from each `expect.toml` itself);
  - AD-13's Repetition and Gate thresholds;
  - the trigger cases;
  - the schema-1 records already committed, which stay valid by whole-hash match.
- Must not change: `--resume` resumes an interrupted run as before.

## Constraints

- Agent sessions run on the newest pin, and checks run on both pins. Eval records run 2 times per case, and CI has no Claude credentials.
- The full record stays available, and is required for a release, and from epic 10 on for an epic's close (user, 2026-12-18 and 2026-12-23).

## References

- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-13 (Records, Valid pass, Coverage, What a record runs) and AD-14 (CI and release)
- review — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/reviews/review-ad13-ad14-per-skill.md`
- retrospective — `_bmad-output/initiative-rpcn-skills/tickets/epic-component-questions/epic-component-questions-retrospective.md`, F5 and A4

## Notes

- Decision (2026-12-18, user): added to the backlog, and the full-test option is kept for a final end-to-end run.
- After 13: both change `run_evals.py`. 13 is the smaller, safer step.
- Epic 9 retro A4 (2026-12-23): two skill fixes cost $197.21 of full re-runs in epic 9, because `--retry` refuses a changed skills hash: bug 15 cost $88.12 and the batch D fix $109.09.
- Decision (2026-12-23, user): AD-13 and AD-14 were amended with the architect. One record must cover every skill at its current hash, carrying valid passes. It is not a separate record per skill, because that let two merged branches pass with a chain never run on both new versions. Comparison scenarios are outside coverage. The title changed to match, and the file was renamed.
- Expected saving: about half a full run for a fix to two skills, more for a fix to one small skill (rpcn-explain installs 11 of 103 scenarios), and none for a change to a shared file, a stamp or a pin roll. Those change every skill's hash.
- The first schema-2 record must be full: schema-1 records hold no per-scenario hashes, so they have nothing to carry.
- High risk, so one check beyond the criteria: before the paid proof in criterion 9, run `--plan` after a one-skill change, and show the user the list of scenarios it would run.
- Size: this changes `run_evals.py`, `eval_record.py`, `eval_record_check.py`, `release.py`, their tests and `evals/README.md`. It fits one build session, but the plan step should confirm that.
