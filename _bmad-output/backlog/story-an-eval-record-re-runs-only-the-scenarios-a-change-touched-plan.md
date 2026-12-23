---
title: 'An eval record re-runs only the scenarios a change touched'
type: 'feature'
ticket: '14'
created: '2026-12-23'
status: 'built'
baseline_revision: '5e4def1a703cab504d3357d4366fab73c28e6c41'
route: 'full'
route_source: 'auto'
risk: 'high'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/backlog/story-an-eval-record-re-runs-only-the-scenarios-a-change-touched.md'
  - '{project-root}/_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Any change under `skills/` makes the next record re-run every scenario (epic 9: $197.21 for two two-skill fixes). `--retry` refuses on any skills change.

**Approach:** Build AD-13 Records, Valid pass, Coverage and What a record runs, and AD-14's check, as story 14's nine criteria say. A record is schema 2 and keeps, for each scenario, what decides whether its pass is still valid. A default run re-runs only the gated scenarios with no valid pass, and copies the valid ones into the record. CI accepts one passing record whose coverage names every skill at its current hash.

## Boundaries & Constraints

**Always:**
- Story 14's criteria 1–8 hold, and the I/O matrix below.
- Schema-1 records stay readable, and count only by whole-hash match.
- `--resume` behaves as today.
- Every refusal happens before any paid step.
- Offline tests cover each matrix row, through `RunEvalsHarness` and `FAKE_RUNNER`.

**Never:**
- Change `../rpcn-test-skills` (its `run_scenarios.py`, scenarios or tests).
- Change anything under `skills/`.
- Run the record, the trigger suite, `run_scenarios.py` or any paid session.
- Make network calls or start containers.
- Commit or push.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| First schema-2 run | only schema-1 records | every scenario runs; record `mode: full` | — |
| One skill changed | passing schema-2 record; edit `skills/rpcn-test/` | runs the trigger suite, every gated scenario whose `install` has rpcn-test, and new or changed scenario folders. The rest are carried, with `carried_from`. `mode: scoped` | — |
| Chain | a scenario installs design+author; author changed | it re-runs | — |
| Shared-file change | the shared copy changes in every skill | every skill's scenarios run | — |
| Runner, arms or pins changed | the hash differs from the source record's | no pass is valid, so every gated scenario runs | — |
| `--runs` differs | source record at 1 run, now 2 | not valid, so it re-runs | — |
| Failed earlier attempt | `*.failed-*.json`, some rows pass | its valid passing rows can be carried | — |
| Ungated or compare scenario | `gate = false` / `[compare]` | never counted for coverage; ungated scenarios run every time | — |
| `--full` | any | every scenario runs, nothing carried, `mode: full`; `--with-compare` stays separate | — |
| `--plan` | any | prints triggers, the run list and the carried list (with sources), and the estimated scenario count; starts no session | refusals as for a run |
| Drift | `sync_shared --check` reports drift | refuses | names the drift and `sync_shared.py` |
| File under `skills/` | `skills/x.md` | run refuses; check fails | names the file |
| CI, schema 2 | passing record, current whole hash | passes when coverage lists every current skill at its hash and the descriptions hash matches | otherwise exit 1, naming each uncovered skill |
| CI, schema 1 | passing record at the whole hash | passes | — |
| Same day and hash | a scoped and a full record | distinct names `<date>-<hash12>-<mode>.json`; old names still found | — |
| Release | only scoped records | refuses | names the full-record need |

## Decisions (user, 2026-12-23)

- **Claude version:** a Claude Code version change does not invalidate a pass. The full records at epic close and release refresh them.
- **`--retry`:** it becomes an alias of the default run, kept for habit. Records say `full` when nothing was carried, else `scoped`. Old `mode: retry` records still read, and never satisfy a release. AD-13's mode list notes that `retry` is legacy.
- **Carry sources:** a valid pass may come from any record file in `evals/results/`, including the local, gitignored `*.failed-*` records.
- **Plan size:** the full plan is kept, at about 2,600 tokens.

</frozen-after-approval>

## Code Map

- `tools/eval_record.py`:
  - Today: `SCHEMA=1` (:31), `skill_files` (:89), `skills_hash` (:97), `record_path` (:110), `load_record` (:125, the schema check), `candidate_records` (:134, globs `*-<hash12>.json`), `find_passing` (:143).
  - Add `skill_names()`, `skill_hash(root, skill)` (the same loop over the files under `skills/<skill>/`), `stray_skill_files()` (`rel.count("/") == 1`) and `descriptions_hash()`.
  - Make `load_record` accept schema 1 and 2.
  - Make `record_path` take a mode. `candidate_records` matches the old and the new names, never `.failed-`.
- Frontmatter: `validate_skills.split_frontmatter` (:523) with `yaml.safe_load`, as `check_frontmatter` (:600-609) does. Add `pyyaml` to the PEP 723 headers of `run_evals.py` and `eval_record_check.py`.
- `tools/run_evals.py`:
  - Today:
    - `parse_args` (:580): `--with-compare` (:586), and a mutually exclusive `--resume` / `--retry` (:593-598);
    - `is_compare` (:163) and `list_scenarios` (:182);
    - `run_scenarios(... names, resume_from ...)` (:446);
    - `summarize` (:551);
    - `pins_hash` (:679), `RUNNER_FILES` (:727), `plan_retry` (:776), `start_retry` (:948);
    - in `main` (:972): the record keys (:986-1113), `mode` (:1110), the path and failed naming (:1118-1122).
  - New `plan_scoped()` reads `install` and `gate` from each `expect.toml` (`tomllib`). It computes each scenario's folder hash (in the test project: `git ls-files --cached --others --exclude-standard`, or a walk outside git), the runner hash and the valid sources. It returns the run and carry lists.
  - The runner gets only the run list (no `--resume` for carried rows). The carried rows are merged into the record's `scenarios`.
  - Drift check: `sync_shared.run(root, check=True)` (:154).
- `tools/eval_record_check.py` `check()` (:35-56): add the stray-file, coverage and descriptions checks for schema 2.
- `tools/release.py` `find_passing_full` (:402) and `tag()` (:435-445): keep the logic. Use the new candidates. A schema-2 `full` record qualifies.
- Tests:
  - `tools/tests/test_eval_record.py`:
    - Fixtures: `make_skills` (:54, one skill with no description: add two skills with descriptions), `record()` (:160), `RunEvalsHarness` (:405), `FAKE_RUNNER` (:293). The harness `expect.toml` files need `install`.
    - `only_record` (:448) needs the mode-suffix regex.
    - Existing tests: `ResumeTests` (:817), `RetryTests` (:1063).
  - `tools/tests/test_release.py`: `write_record` (:118), Tag tests (:285, :345, :354).
- `evals/README.md`: record naming (:146), Resume (:160), Retry (:200-249), CI (:266), Releasing (:389).
- `../rpcn-test-skills` (read only): `install` is required in `expect.toml` (`run_scenarios.py:208`); `gate` defaults to true (:248). Results carry no install list.

## Tasks & Acceptance

**Execution:**
- [x] `tools/eval_record.py` -- hashes, stray files, schema 1–2 loading, mode-aware names and candidates -- criteria 1, 2, 6, 7
- [x] `tools/run_evals.py` -- schema-2 record, `plan_scoped`, carry merge, coverage, `passed`, `--full`, `--plan`, drift and stray refusals; `--retry` as an alias (Decisions) -- criteria 2–6
- [x] `tools/eval_record_check.py` -- schema-2 coverage and descriptions checks; stray files -- criteria 6, 7
- [x] `tools/release.py` -- full-only on the new names -- criterion 8
- [x] `tools/tests/test_eval_record.py`, `tools/tests/test_release.py` -- one test per matrix row; update `ResumeTests` and `RetryTests`
- [x] `evals/README.md` -- modes, carrying, `--plan`, `--full`, CI rule, naming

**Acceptance Criteria:**
- Given every `tools/` suite on both pins and the test project's tests, when they run, then all pass.
- Given `uv run tools/run_evals.py --help`, when read, then the default scoped run, `--full` and `--plan` are described.
- Given the current repo with only schema-1 records, when `run_evals.py --plan` runs, then it lists every gated scenario to run and none carried.

## Design Notes

- **The validity key of a scenario row:**
  - the hash of each skill in its `install` list;
  - its folder hash;
  - the runner hash (`run_scenarios.py` + `arms.toml`);
  - the pins hash;
  - `runs`.

  A row is carried only when it `passed` and its whole key equals the current one.
- **`mode`** is `full` when nothing was carried, else `scoped`. A scoped run with nothing to carry writes `full`, so the first schema-2 record needs no flag.
- **The trigger suite runs on every run**, per AD-13. That supersedes story 13's carrying of trigger cases.
- **Coverage is vacuous for a skill that no gated scenario installs.** The trigger gate's expected case list still checks that skill.
- **Record row shape** (schema 2):

  ```json
  {"name": "rpcn-test__lint_broken", "result": "PASS", "runs": 2, "passed": 2,
   "install": ["rpcn-test"], "skill_hashes": {"rpcn-test": "…"}, "folder_hash": "…",
   "carried_from": "evals/results/2026-12-24-abc123def456-full.json"}
  ```

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.123.0> uv run python -m unittest discover -s tools/tests` -- expected: OK
- `uv run python -m unittest discover -s tools/shared/rpcn_check/tests` (both pins) -- expected: OK
- `(cd ../rpcn-test-skills && uv run python -m unittest discover -s tests)` -- expected: OK, with no diff there
- `uv run tools/run_evals.py --test-project ../rpcn-test-skills --plan` -- expected: the full list, no session started

## Review Triage Log

| # | Lens | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|---|
| 1 | quick | `--resume` does not match the pins hash (`MATCH_FIELDS`, `tools/run_evals.py:657`), so a pin change between an interrupted run and its resume stamps carried rows with the new `pins_hash` | medium | patch | `now` holds `rpcn_versions_sha256` but `MATCH_FIELDS` omits it; `record["pins_hash"]` is the current one and `why_invalid` trusts it, so later runs carry those rows. Fixed: the field is matched, with a test. |
| 2 | quick | an interrupted pre-story-14 `--retry` state no longer resumes as a retry (fallback to `retry.resume_from` removed) | low | reject | Every `--retry` state under `evals/results/.resume/` (25f8a75d4779, 52de359762ac, 98bb0091aed5) already wrote its record; no interrupted one exists, and the agent reported it. Restoring the fallback adds a branch for a state no one has. |
| 3 | quick | `carry_sources` orders by file name, so among same-day records "newest first" is by hash/mode, not time; `carried_from` or a printed reason may name an older record | low | reject | Validity is unaffected (any record with the whole key matching carries a valid pass); only the named source can differ on a same-day tie. A fix needs a new ordering key (record time) for a cosmetic difference. |
