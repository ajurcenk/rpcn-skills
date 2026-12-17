---
title: 'The pin-roll job supersedes old rolls and checks what it proposes'
type: 'feature'
ticket: '9'
created: '2026-12-16'
status: 'built'
baseline_revision: 'f7630093927ee871fa5d05d9487077a22178e3c7'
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

**Problem:** The weekly pin-roll job proposes blind:
- A `pin-roll/v<new>` branch left without an open pull request silences it, and it shows green.
- A newer release opens a second roll beside the older open one.
- It never runs the validator.
- A gen_refs exception leaves new files untracked.
- Its checklist forgets the local test project's checks that name the old pin.

The 4.121.0 and 4.122.0 rolls hit three of these (epic 4 retro F7, F8 and F9).

**Approach:**
- **Stale branch:** when the new version's branch exists with no open pull request, fail loudly (exit 1, state `stale-branch`) instead of passing.
- **Supersede:** after opening the new pull request, close each open `pin-roll/v<older>` pull request with a comment naming the new one. Keep its branch.
- **Validator:** run it on the rolled tree, and put its result in the pull request body as information only.
- **Cleanup:** snapshot the untracked files before gen_refs, and remove only the new ones on failure.
- **Checklist:** add a test-project item.

## Boundaries & Constraints

**Always:**
- The job never merges.
- The up-to-date, open-pull-request and dry-run paths stay read-only, with no new `gh` call that writes.
- Closing touches only open pull requests whose head is exactly `pin-roll/v<X.Y.Z>` with X.Y.Z older than the new version. It never deletes a branch.
- The validator's result never changes the job's exit code: after story 7, a fresh roll always fails on fact ranges, and that is the point of showing it.

**Never:**
- No change to gen_refs, the validator's rules, `fetch_rpcn.py`, the workflow's triggers or its permissions (it already has `pull-requests: write`).
- No `gh pr merge` and no `gh pr review`.
- No branch deletion.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Stale branch | branch `pin-roll/v<new>` on origin, no open pull request | exit 1, state `stale-branch`, message names the branch and `git push origin --delete <branch>` or reopening | nothing pushed or closed |
| Open roll for new | open pull request for `pin-roll/v<new>` | exit 0, `already-proposed` (unchanged) | — |
| Supersede | open pull requests `pin-roll/v4.121.0` and `pin-roll/v4.122.0`, new 4.123.0 | both closed with a comment naming the new URL; branches kept | a refused close is reported in `message` and `errors`, exit stays 0, new pull request kept |
| Not ours | open pull requests `feature/x`, `pin-roll/v4.124.0` (newer), `pin-roll/vfoo` | untouched | — |
| Validator section | rolled tree with stale fact ranges | body has a "Validator on the rolled tree" section listing the errors (capped, like the mentions); clean says "passed" | validator crash: the section says it could not run, and why |
| Cleanup | gen_refs raises after creating `tools/shared/generated/new.json` | the file is gone, tracked files restored, message says what was removed | — |
| Checklist | any body (dry run or real) | an item to update test-project checks naming `v<old>` | — |

</frozen-after-approval>

## Code Map

- `tools/pin_roll.py`:
  - `already_proposed` (~270) checks `git ls-remote` for the branch, then `gh pr list --head <branch> --state open`. Split it into "open pull request" (`already-proposed`, unchanged) and "branch only" (the new `stale-branch` failure). Mind the order: today a branch alone returns already-proposed.
  - `run` (~288):
    - Supersede goes after `gh pr create` succeeds. Use `gh pr list --state open --json number,headRefName,url`, filter heads with `BRANCH_PREFIX` plus a strict X.Y.Z older than `new` (reuse `vkey`), then `gh pr close <n> --comment "Superseded by <url> (v<new>)."`. Never use `--delete-branch`. Record the closed numbers in the result, under a new key such as `superseded`.
    - The validator goes after `regen` succeeds and before `pr_body`. Import `validate_skills` and call `validate_skills.run(root)` in-process (`tools/` imports by `sys.path`, as gen_refs does). Collect the error messages, from the skills' `errors`, `evals` and `repo`, and pass them to `pr_body`.
    - Cleanup: before `regen`, record `git ls-files --others --exclude-standard`. In `restore`, `git clean -f --` the paths that are new since then, plus `written`. That fixes the `except Exception` path, where `gen` is `{}`.
  - `pr_body` (~215): add the test-project checklist item after the tested-pin item, and an optional validator section with a cap like `MAX_MENTIONS`. The dry run has no rolled tree, so it has no validator section.
- `tools/tests/test_pin_roll.py`:
  - `FakeRunner` (~73) answers commands from overrides.
  - `AlreadyProposedTest` (~320): `test_branch_exists` must change to expect `stale-branch` and exit 1. That is the intended behaviour change: update it, don't delete it.
  - `RealGitRestoreTest` (~411) uses real git, so it is the place for the cleanup case.
  - `NewerReleaseTest` (~164) asserts the exact verb list, so add the new `gh pr list` and `gh pr close` calls there.
  - Add tests for each matrix row.
- `.github/workflows/pin-roll.yml`: no change. It already has `pull-requests: write`, and the validator needs both binaries, which the workflow fetches.

## Tasks & Acceptance

**Execution:**
- [ ] `tools/pin_roll.py` -- the stale-branch state, supersede, the validator section, the untracked snapshot cleanup, the checklist item, and the docstring (steps and exit codes) -- the fix
- [ ] `tools/tests/test_pin_roll.py` -- a test per matrix row; update `test_branch_exists` and the verb-list assertions -- coverage

**Acceptance Criteria:**
- Given the edits, when every `tools/` suite runs on 4.100.0 and 4.123.0, and the validator and drift checks run, then all pass.
- Given `pin_roll.py --dry-run` against the live release list, when it runs, then it changes nothing, calls no writing `gh` command, and its body has the test-project item.

## Implementation Notes

- `already_proposed` became `existing_proposal`, which returns `("already-proposed" | "stale-branch", reason)`. It always calls `git ls-remote`, then `gh pr list --head`, so the read-only verb list is unchanged. An open pull request wins over the branch check. The stale-branch check also applies to `--dry-run`, which stays read-only.
- Supersede: `supersede()` and `older_rolls()` run only after `gh pr create` succeeds. The list call adds `--limit 200` to the plan's command, because gh's default of 30 could miss a roll. The head filter is `BRANCH_PREFIX` plus `vkey`, strictly older, and a number that is a real int. If listing or closing fails, the problem goes into `errors` and `message`, and the exit code stays 0. The result has a new `superseded` key (the closed numbers).
- Validator: it runs through a new `validator` seam (`validate_tree`), which imports `validate_skills` lazily. If pyyaml is missing, the body reports it instead of the job crashing. Any exception, or a validator exit 2, becomes "could not run: <why>". Only errors are listed, not warnings, capped at `MAX_VALIDATOR_ERRORS = 80`. The result has a new `validator` key.
- `pin_roll.py`'s script header now needs Python >=3.11 and pyyaml, because `validate_skills` uses `tomllib` and `yaml`. `test_pin_roll.py`'s header also moved to >=3.11. The workflow is unchanged.
- Cleanup: the job runs `git ls-files -z --others --exclude-standard` before `regen` (after the fetch). `restore` checks the tree out first, then computes the files that are new since that snapshot, runs `git clean -f` on them plus `written`, and lists them in the message ("Removed the new files: …").
- Checklist item text: it names `../rpcn-test-skills` and the `newer_binary` scenarios, and says to run `uv run tests/test_run_scenarios.py` before the eval record.
- Verification: the full `tools/` suite passed on both pins (609 passed), and validate, gen_refs --check and sync_shared --check all exit 0. A live `--dry-run` returned `up-to-date`, because 4.123.0 is the newest release. The planned path was run once more with only the release query faked (4.124.0): calls were `git ls-remote` and `gh pr list` only, the body had the test-project item and no validator section, and the tree was unchanged.

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-12-16: 8 findings, 0 high, 2 medium, 5 low, 1 false, 0 maybe-false

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | `evals/README.md` still says the job skips a version whose branch exists, and lacks the new checklist items | low | patch | Confirmed at README ~260-273: the doc contradicts the docstring. |
| 2 | `restore()` can `git clean` an untracked file that existed before the run and that gen_refs overwrote | medium | patch | Confirmed: `targets` unions `written` without filtering out the pre-run snapshot. The intent says only new files go. |
| 3 | `restore()` reports "Removed the new files" when `git clean` failed | low | patch | Confirmed: the message is built from `new_files` either way. |
| 4 | Supersede can close a fork's pull request whose branch is named `pin-roll/vX.Y.Z` | medium | patch | Confirmed: the `--json` fields are `number,headRefName,url`, with no owner or cross-repo flag. Fix: `isCrossRepository`. |
| 5 | Every full-roll test runs the real validator by default | low | patch | Confirmed at test ~159. The outcome depends on unrelated validator setup. |
| 6 | `test_real_validator_on_this_repo_runs` fails on a fresh checkout without `components.json` | false | reject | `components.json` is tracked (`git ls-files`), so a fresh checkout has it. |
| 7 | The listing-failure test doesn't assert `errors` or `superseded` | low | patch | Confirmed: it only checks exit 0 and `message`. |
| 8 | No test for the exact matrix row, or for the `url is None` fallback | low | patch | Confirmed: SupersedeTest uses 4.116/4.117.1→4.118.0. |

## Design Notes

- **Why the stale branch fails instead of deleting it:** a pin-roll branch may hold maintainer commits (the 4.122.0 re-proof did). Deleting it would lose work, so the job goes red and lets the maintainer choose.
- **Why a closed roll keeps its branch:** for the same reason. The comment points at the new roll.

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.123.0/redpanda-connect uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q` -- expected: all pass
- `uv run tools/validate_skills.py`, `uv run tools/gen_refs.py --check`, `uv run tools/sync_shared.py --check` -- expected: exit 0
- `uv run tools/pin_roll.py --dry-run` -- expected: `up-to-date` or `planned`, nothing written
