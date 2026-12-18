---
title: 'The eval record re-runs only failed and changed scenarios'
type: 'feature'
ticket: '13'
created: '2026-12-18'
status: 'built'
baseline_revision: '160013f4aed49393ba04bb43d32eac2a8d3df827'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A record passes only when every scenario passes 2/2. When one run fails, even on wording, the only way to a passing record is a full re-run, about $85. `run_evals.py --resume` refuses once the test project's HEAD moves, which fixing a check always does. It also keeps failed runs, because the runner's `--resume` reuses passed and failed runs alike.

**Approach:**
- A new `run_evals.py --retry` mode.
- For the current skills hash, it takes the last run's state: its test-project HEAD and its complete runs folder. It works out what changed with `git diff <old head>`, then re-runs only:
  - the scenarios with a failed run;
  - the scenarios whose folders changed;
  - new scenarios;
  - the trigger cases that were wrong, or whose case folders changed.
- It carries over everything else, and refuses anything it can't carry safely.
- The record says it was a retry and what was carried.
- A release requires a full record. The full run stays the default and is unchanged.

## Boundaries & Constraints

**Always:**
- **Default unchanged:** with no flag, `run_evals.py` behaves exactly as today. `--resume` keeps its current meaning, and `--retry` excludes `--resume`.
- **Refuse (exit 2), naming what differs, when:**
  - the full skills hash differs;
  - `--runs` or `--with-compare` differs;
  - the `claude --version` differs;
  - `tools/rpcn_versions.txt` differs;
  - the runner (`T/run_scenarios.py`) changed since the old head;
  - the test project has tracked changes (untracked files are ignored, as today);
  - the old runs folder's `results.json` is missing or incomplete.
- **Carrying runs over:** a pruned copy of the old `results.json`, without the scenarios that must re-run, is written to a new folder and handed to the runner's existing `--resume`. The runner keeps working as it does; no runner change. A comparison scenario re-runs whole.
- **Record fields:**
  - `mode`: `full` or `retry`;
  - for a retry, `retried_from`: the earlier record's file (when known), the old runs folder, the old test-project head, the carried scenarios, the re-run scenarios with reasons (`failed`, `changed`, `new`), and the carried and re-run trigger cases;
  - `retry_cost_usd` beside `cost_usd`. `cost_usd` stays the total of every run the record counts.
- `eval_record_check.py` accepts both modes. `tools/release.py` refuses a release whose only passing record for the hash is `mode: retry`, asking for a full record (user, 2026-12-18).
- Every new test is offline, using the existing fakes in `tools/tests/test_eval_record.py`.

**Never:**
- No change to the test project's runner, and no change to `skills/`.
- Never carry over a failed run.
- Never delete an old runs folder or state folder.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| One failed scenario | old run: 85 PASS, 1 FAIL; its expect.toml changed | only that scenario runs; the trigger is all carried; `mode: retry` | — |
| Changed scenario | another scenario's folder changed, and it passed | it re-runs (`changed`) | — |
| New scenario | a folder absent from the old results | it runs (`new`) | — |
| Removed scenario | in the old results, absent now | dropped, not carried | — |
| Wrong trigger case | the old gate has a failed run | that case re-runs with `--case` | — |
| Runner changed | `run_scenarios.py` differs from the old head | exit 2: "run a full record" | — |
| Different skills, Claude or pins | any of them | exit 2, naming it | — |
| No state | no state folder for the hash | exit 2: "no earlier run to retry" | — |
| Release on a retry record | only a retry record passes | release refuses | — |
| No flag | — | today's behaviour, `mode: full` | — |

</frozen-after-approval>

## Code Map

- **`tools/run_evals.py`:**
  - `state_dir()` (:534) holds `state.json`, `trigger.json` and `runs_dir`.
  - `MATCH_FIELDS` (:539-548) and `load_state` (:559-585) do the `--resume` comparison. The retry reuses `load_state`'s reading, with its own checks.
  - The runner is called at about :409-430, with `--resume <dir>` (:409-410) and the `on_runs_dir` callback.
  - Trigger reuse by case and `--case` calls: :307-338.
  - Record assembly: :607-613 and :669-692. Add `mode`, `retried_from` and `retry_cost_usd` there.
  - `state.json` gains `claude_version` and a hash of `tools/rpcn_versions.txt`, for later retries. An older state without them (such as today's `98bb0091aed5`) compares those two against the old record's `claude_version`, and against the pins file at the state's R `git_head` (`git show <head>:tools/rpcn_versions.txt`).
  - **Changed scenarios:** `git -C T diff --name-only <old head> HEAD -- scenarios/ run_scenarios.py`. Any path under `scenarios/<name>/` marks that name `changed`; `run_scenarios.py` refuses.
- **Runner `--resume`** (`T/run_scenarios.py:3731-3778`, `load_resume`, `reused_from`): it matches by name and keeps any run with a bool `passed`. Pruning the file is therefore enough to re-run a scenario.
- `tools/eval_record.py` `load_record` (:114-131) is unchanged, and older records without `mode` read as `full`. `tools/eval_record_check.py` is unchanged and accepts both modes; add a test for that.
- `tools/release.py` around :420-430: once `find_passing` finds the record, read it, and refuse when `mode == "retry"`.
- **Tests:** `tools/tests/test_eval_record.py`, with `RunEvalsHarness` (:390), `FAKE_CLAUDE` (:245), `FAKE_RUNNER` (:289, which honours `--resume` and `FAKE_SCENARIO_FAIL`) and `ResumeTests` (:748-983). Add `RetryTests` beside them. The harness's fake test project needs a git repo with two commits, for `git diff`.
- `tools/tests/test_release.py`: add the retry-record refusal.
- `evals/README.md`: document `--retry`, when to use it, and that a release needs a full record.

## Tasks & Acceptance

**Execution:**
- [x] `tools/run_evals.py`: add `--retry` with the refusals, the changed set, the pruned resume file, trigger case re-runs, and `mode` / `retried_from` / `retry_cost_usd`. The `state.json` additions too.
- [x] `tools/release.py`: refuse a retry-only record.
- [x] `tools/tests/test_eval_record.py` and `tools/tests/test_release.py`: one test per matrix row, plus `eval_record_check` accepting a retry record.
- [x] `evals/README.md`: the retry section.
- [ ] `tickets.py mark` is not run here. The story's done mark comes after the push.

**Acceptance Criteria:**
- Given every `tools/` suite on both pins, when they run, then all pass, apart from `eval_record_check` until the batch B record.
- Given `uv run tools/run_evals.py --help`, when it is read, then `--retry` is described, and the default is a full run.

## Implementation Notes

- `plan_retry()` in `tools/run_evals.py` works out the carried and re-run sets and every refusal before any paid step; `start_retry()` writes `<state>/retry-<stamp>/` (copies of the earlier `state.json` and `trigger.json`, and the pruned `results.json` handed to the runner's `--resume`).
- Beyond the plan's list: an untracked file newly inside `scenarios/<name>/` marks it `changed` (untracked files still never refuse); `retried_from` also lists `dropped_scenarios`; the state keeps a `retry` block, so a `--resume` of an interrupted retry still writes a `mode: retry` record; `state.json` gains `git_head` and `record` (the record file it wrote) beside `claude_version` and `rpcn_versions_sha256`.
- An older state finds its record as the newest record for the full hash written after the state's `started`.
- `retry_cost_usd` is `cost_usd` minus the carried runs' cost (the carried trigger cost is the saved `costUsd` minus the per-run cost of the cases not carried).
- Status parsing: `git()` strips output, so tracked-change paths are taken after the status letters, not at column 3.

## Plan Change Log

## Review Triage Log

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.123.0>`: run each `tools/` suite, as `.github/workflows/ci.yml` does. Expected: all pass.
- `uv run tools/validate_skills.py && uv run tools/sync_shared.py --check && uv run tools/gen_refs.py --check`. Expected: exit 0.

**Manual checks:**
- With the user's go-ahead (paid): `run_evals.py --retry` on today's failed batch B record. Expected: it re-runs only `rpcn-author__ask_existing`, plus any scenario the wording audit changed, and writes a passing `mode: retry` record.

## Review Triage Log

**Pass 1 (quick lens), 2026-12-18:** 9 findings: high 1, medium 5, low 3. All 9 are patched; none deferred or rejected.

| # | Finding | Verdict | Route | Action |
|---|---|---|---|---|
| 1 | Six refusal tests take the call mark after the run, so "nothing paid ran" is unproven | medium | patch | Take the mark before the call. |
| 2 | `arms.toml` changes aren't detected | medium | patch | Refuse on a change to `arms.toml`, as for `run_scenarios.py`. |
| 3 | A comparison counts as carried when the runner would re-run it (crashed, arms changed) | medium | patch | A retry re-runs every comparison scenario whole, and the record lists it under `rerun` with reason `comparison`. |
| 4 | Uncommitted tracked edits in the earlier run's own status are ignored | medium | patch | Refuse when the saved state's status lists tracked changes. |
| 5 | Untracked-file detection compares whole status lines | low | patch | Any untracked file under `scenarios/<name>/` now marks that scenario `changed` (`git status --porcelain -uall`). |
| 6 | A passing retry overwrites the same day's passing full record; release checks only the newest record | high | patch | `--retry` refuses when a passing record already exists for the hash. Release refuses only when no passing `mode: full` record exists for the hash. |
| 7 | The docs say an incomplete trigger JSON refuses; the code re-runs the case | low | patch | Fix the docs and the docstring to match the code: an incomplete case re-runs. |
| 8 | An interrupted retry leaves a state that a later `--retry` can't use | medium | patch | A later `--retry` falls back to the earlier complete state saved in the newest `retry-<stamp>/`. |
| 9 | Subtracting the carried trigger cost is never exercised | low | patch | Add a test with per-run `costUsd` in the fake trigger JSON. |
