---
title: 'A release tool stamps and tags from a green main'
type: 'feature'
ticket: '6'
created: '2026-12-04'
status: 'done'
baseline_revision: '055213b907165eeaa3ba63b06ad211ef01fa5762'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Nothing cuts a release. Bumping `plugin.json` by hand turns the validator's `stamps` rule red (story 4.4), and the stamp commit changes `skills/`, so it needs its own passing eval record (AD-14). AD-12 wants a `v<version>` tag on a stamp commit on a green `main` (R6).

**Approach:** `tools/release.py` works in two steps (decision, user, 2026-12-04: a record per release, so the released bytes are the evaluated bytes).
- **`prepare <version>`** refuses unless the release preconditions hold. It then writes the version to `.claude-plugin/plugin.json`, every `skills/*/SKILL.md`'s `metadata.plugin-version` and `PLUGIN_VERSION` in `tools/shared/rpcn_check/rpcn_check.py`, and runs `sync_shared`. It then runs the validator and commits nothing. Its last line tells the maintainer to run `uv run tools/run_evals.py`.
- **`tag <version>`** re-checks the preconditions. It then requires that the tree's changes are exactly what `prepare <version>` writes plus one passing record matching the current skills hash. It commits them as one stamp commit and tags it `v<version>`.

The tool never pushes (the maintainer pushes `main` and the tag). It stamps only `plugin-version`. `rpcn-refs-version` belongs to `gen_refs` (decision, user, 2026-12-02).

## Boundaries & Constraints

**Always:**
- **Preconditions (both steps), each refused with its reason, exit 1:**
  - the branch is `main`;
  - `HEAD` equals `origin/main` after a fetch;
  - the newest CI run (workflow `ci.yml`) on `main` is for `HEAD` and concluded `success`, read with `gh run list`;
  - `<version>` is `X.Y.Z` and newer than `plugin.json`'s version;
  - no tag `v<version>` exists, locally or on `origin`.
- **Tree state:** `prepare` needs a clean tree (untracked files included). `tag` accepts only `prepare`'s files plus the one record under `evals/results/`; anything else is refused, and the extra files are named.
- **Stamp writing:** byte-preserving. Only the `plugin-version:` line in each SKILL.md's `metadata:` block, the `"version"` value in `plugin.json`, and the `PLUGIN_VERSION` line change. Copy `tools/gen_refs.py`'s SKILL.md line writer, its comment and blank-line handling included.
- **`prepare` failures:** a validator or `sync_shared` failure restores every file it wrote and exits 1.
- **`tag` after a commit:** if tagging fails, the commit stays and the message says how to tag by hand.
- **Output:** one JSON summary on stdout (`step`, `version`, `files`, `commit`, `tag`, `errors`), as `pin_roll.py` prints. Setup errors (no git, no `gh`, bad arguments) exit 2.
- **`retired.toml`:** unchanged, and its rule still holds (the validator runs).

**Never:**
- Push, run `tools/run_evals.py`, or call Claude. Change `rpcn-refs-version` or `REFS_VERSION`.
- The implementation agent never commits or pushes, and never runs `tools/run_evals.py`, the trigger suite or any paid session.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Prepare | Clean green `main`, `prepare 0.2.0` | `plugin.json`, 3 SKILL.md, `rpcn_check.py` and its 3 copies say `0.2.0`; validator passes; nothing committed | Exit 0 |
| Tag | After prepare plus a passing record for the new hash | One commit holding the stamps and the record; tag `v0.2.0` on it; nothing pushed | Exit 0 |
| Tag, no record | Stamps only, or a record for another hash | Refused: names the hash | Exit 1 |
| Tag, extra file | Another changed file | Refused: names it | Exit 1 |
| Dirty or off main | Prepare with a dirty tree, another branch, or `HEAD` ≠ `origin/main` | Refused with the reason | Exit 1 |
| Red CI | Newest run failed, still running, or for another commit | Refused | Exit 1 |
| Tagged or not newer | `v0.2.0` exists, or `0.1.0` / `0.0.9` | Refused | Exit 1 |
| Validator fails | A stamp write leaves the validator red | Files restored | Exit 1 |

</frozen-after-approval>

## Code Map

- `tools/pin_roll.py`: reuse its shape. `Proc`/`Runner` (96) and `make_runner` (128) for faking `git` and `gh` in tests, `_git_ok` (249), `vkey` (140), the JSON summary in `main` (425), and the restore-on-failure pattern in `run` (274).
- `tools/gen_refs.py`: `render_skill_md` (164) and `skill_md_files` (206) are the SKILL.md stamp writer to copy for `plugin-version`. `_REFS_LINE_RE` (80) and `render_rpcn_check` (154) are the pattern for the `PLUGIN_VERSION` line. Call `gen_refs`/`sync_shared` through their `run(root, check)` functions, not subprocesses.
- `tools/validate_skills.py`: call `run(root)` (629). The `stamps` rule (263, 284) is what must pass. `CONSTANT_RE` (95) reads the constant.
- `tools/sync_shared.py`: `run(root, check=False)` (154) copies `rpcn_check.py` into each skill.
- `tools/eval_record.py`: `skills_hash` (97) and `find_passing(root, full_hash)` (143) decide `tag`'s record check.
- `.github/workflows/ci.yml`: add a "release tests" step after the pin_roll tests (73), running `uv run tools/tests/test_release.py`.
- New `tools/tests/test_release.py`: a temporary git checkout with a bare `origin`, a fake `gh` runner and a minimal repo copy (plugin.json, three SKILL.md, `rpcn_check.py`, its copies, the index, `retired.toml`, `clash-list.txt`). One test per matrix row.
- `evals/README.md`: a short "Releasing" section with the two steps, the record between them, and the maintainer's push of `main` and the tag.

## Tasks & Acceptance

**Execution:**
- [x] `tools/release.py`: the preconditions, `prepare`, `tag`, the JSON summary and the docstring.
- [x] `tools/tests/test_release.py`: one test per matrix row.
- [x] `.github/workflows/ci.yml`: the release tests step.
- [x] `evals/README.md`: the Releasing section.

**Acceptance Criteria:**
- Given the real repo, when `uv run tools/release.py prepare 0.1.0` runs, then it is refused (not newer) and the tree is unchanged.
- Given all `tools/` suites, when they run on both pins, then they pass.

## Implementation Notes

- The fetch is `git fetch --no-tags origin`, so a tag that exists only on `origin` isn't pulled in; the `origin` check uses `git ls-remote`.
- `tag` rebuilds what `prepare` would write from `HEAD`'s content and compares each changed file byte for byte. It also runs the validator before committing. It makes an annotated tag.
- Every failing precondition is reported, not only the first.
- Review patches: HEAD is read as bytes; `fullmatch` for the version; a JSON summary on bad arguments; `--root` must be the checkout's top level. The validator-failure fixture is a SKILL.md whose `plugin-version` value sits on the next line, since the size cap only warns.

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-12-04: 6 findings, 0 high, 0 medium, 6 low, 0 false, 0 maybe-false

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | `tag` reads HEAD through a text-mode runner (locale decoding, universal newlines), while `prepare` reads bytes as UTF-8 | low | patch | Confirmed. Latent: every stamped file is LF today. Fix: read `git show HEAD:<rel>` as bytes and decode UTF-8, with no newline translation. |
| 2 | `_VERSION_RE` with `re.match` and `$` accepts `"0.2.0\n"` | low | patch | Confirmed. Fix: `re.fullmatch`, as `pin_roll.vkey` does. |
| 3 | Bad arguments exit 2 with no JSON summary | low | patch | Confirmed against the plan's Output rule. Fix: catch argparse's exit in `main` and print the summary with the usage error. |
| 4 | A `--root` inside another checkout passes the setup check and fails later with exit 1 | low | patch | Confirmed: `--show-toplevel`'s output is never compared. Fix: compare it with the resolved root; a mismatch is a setup error (exit 2). |
| 5 | Copies written by `sync_shared` other than `rpcn_check.py` are not restored | low | reject | Not reachable: `prepare` needs a clean tree at a green `HEAD`, and CI runs `sync_shared --check`, so no other copy can drift. |
| 6 | `test_validator_failure_restores_files` starts with a validator that's red at HEAD, so it doesn't cover "a stamp write leaves the validator red" | low | patch | Confirmed. Fix: a fixture where only the stamp turns it red, for example a SKILL.md near the 4,803 cap that a longer version pushes over. |

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.120.0/redpanda-connect uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q`: expected all pass.
- `uv run tools/validate_skills.py`, `uv run tools/gen_refs.py --check`, `uv run tools/sync_shared.py --check`: expected exit 0.
- No eval record: nothing under `skills/` changes.

Pushed: `055213b..748742d` on 2026-12-04; CI run 47401207178 green (release tests step included).
