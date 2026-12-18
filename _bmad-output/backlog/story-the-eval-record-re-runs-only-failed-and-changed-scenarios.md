---
id: 13
type: story
title: "The eval record re-runs only failed and changed scenarios"
parent: none
covers: []
after: []
assignee: ""
refined: true
hitl: false
risk: medium
---

# The eval record re-runs only failed and changed scenarios

## Description

On 2026-12-18 the batch A record for story 9.1 failed on one wording check in one scenario (`rpcn-author__design_not_ready`, 1/2). After the check was loosened in the test project, the only way to a passing record was a full re-run, about $100 and 45 minutes. `tools/run_evals.py --resume` couldn't help, for two reasons:
- it refuses once the test project's HEAD has changed;
- it reuses failed scenario runs as well as passed ones.

This story adds a retry mode to `tools/run_evals.py`. With the same skills hash, it reuses the last record's complete trigger cases and passing scenario runs. It re-runs:
- every scenario that failed;
- every scenario whose files changed in the test project since that run (`scenarios/<name>/`);
- every scenario, if anything else that decides the result changed: the runner, its tests' fixtures, the Claude version, or a binary pin.

The written record says which runs it carried over, and from which earlier run.

The full run stays the default, unchanged: `run_evals.py` with no retry flag runs every trigger case and scenario. Epic closure and a release always use a full run.

## Requirements

Verify:
- Offline tests in `tools/tests/test_run_evals.py` (or beside it) cover:
  - a retry after one failed scenario re-runs only that scenario;
  - a changed scenario folder is re-run;
  - a changed runner forces a full run;
  - a different skills hash refuses;
  - the record names the carried-over runs.
- `eval_record_check.py` accepts a retried record, and the record still shows 2 runs per case.
- A full run with no flag behaves as today.

1. **A retry re-runs only what failed or changed**
   **Given** a finished run for the current skills hash, whose runs folder is complete, and a test project that has moved on since
   **When** `run_evals.py --retry` runs
   **Then** it re-runs every scenario with a failed run, every scenario whose `scenarios/<name>/` folder changed since that run, every new scenario, and every trigger case that was wrong or whose case folder changed
   **And** every other run is carried over

2. **A retry refuses what it can't carry**
   **Given** a different skills hash, a different runs count or compare setting, a different Claude version or binary pins, a runner that changed (`run_scenarios.py`), or tracked changes in the test project
   **When** `--retry` runs
   **Then** it exits 2 and names what differs, telling the maintainer to run a full record

3. **The record says what it carried**
   **Given** a retried record
   **When** it is written
   **Then** it says `mode: retry`, names the earlier record and its runs folder, lists the carried and re-run scenarios (each re-run with its reason), and reports what the retry itself cost beside the total
   **And** a full run's record says `mode: full`

4. **A release uses a full record**
   **Given** the only passing record for the current skills hash is a retry
   **When** `tools/release.py` prepares a release
   **Then** it refuses and asks for a full record. `eval_record_check.py` (CI) still accepts a retried record

## Constraints

- Agent sessions run on the newest pin. Eval records run 2 times per case, and CI has no Claude credentials.
- The full record stays available and is the default (user, 2026-12-18).

## References

- tool — `tools/run_evals.py` (`--resume`, about l.77-110), `tools/eval_record.py`, `tools/eval_record_check.py`
- evidence — `evals/results/2026-12-18-c622f50b94fd.failed-135908.json` (gitignored), the batch A failure

## Notes

- Decision (2026-12-18, user): added to the backlog, and the full-test option is kept for a final end-to-end run.
- Risk medium: it changes what a passing record proves, so carried-over runs must be named in the record.
