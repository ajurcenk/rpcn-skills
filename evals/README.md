# Evals

## Trigger suites for `rpcn-test`, `rpcn-author`, `rpcn-design` and `rpcn-explain` (R12, AD-13)

These cases measure whether Claude picks the right skill from the ways
developers actually phrase requests, and whether it stays quiet on requests
that sound related but belong elsewhere. Each case only checks which skill the
Skill tool was called for. Nothing else is graded.

| Cases | Name | Grader | Passes when |
|---|---|---|---|
| 12 positives | `rpcn-test__trigger_<slug>/` | `graders/fired.md` | `Skill` is called with `rpcn-test` |
| 5 out-of-repo negatives | `rpcn-test__miss_<slug>/` | `graders/not-fired.md` (`min: 0`, `max: 0`, `arm: both`) | no `rpcn-*` skill is ever called |
| 5 sibling negatives | `rpcn-test__miss_{write_new_pipeline,apply_report,design_note,change_pipeline,component_question}/` | `graders/not-fired.md` (same bounds) | `rpcn-test` is never called |
| 11 positives | `rpcn-author__trigger_<slug>/` | `graders/fired.md` | `Skill` is called with `rpcn-author` |
| 3 out-of-repo negatives | `rpcn-author__miss_{deploy_k8s,kafka_connect,python_consumer}/` | `graders/not-fired.md` (same bounds) | no `rpcn-*` skill is ever called |
| 5 sibling negatives | `rpcn-author__miss_{lint_pipeline,design_pipeline,describe_pipeline,test_pipeline,component_question}/` | `graders/not-fired.md` (same bounds) | `rpcn-author` is never called |
| 7 positives | `rpcn-design__trigger_<slug>/` | `graders/fired.md` | `Skill` is called with `rpcn-design` |
| 1 out-of-repo negative | `rpcn-design__miss_kafka_streams/` | `graders/not-fired.md` (same bounds) | no `rpcn-*` skill is ever called |
| 6 sibling negatives | `rpcn-design__miss_{write_yaml,lint_pipeline,change_pipeline,apply_design_change,test_pipeline,component_question}/` | `graders/not-fired.md` (same bounds) | `rpcn-design` is never called |
| 3 positives | `rpcn-explain__trigger_{dedupe_cache,field_default,cache_restart}/` | `graders/fired.md` | `Skill` is called with `rpcn-explain` |
| 4 sibling negatives | `rpcn-explain__miss_{design_pipeline,write_pipeline,lint_pipeline,binary_version}/` | `graders/not-fired.md` (same bounds) | `rpcn-explain` is never called |

There are two kinds of near-miss negative (decision 2026-11-06):

- **Out-of-repo** near-misses (deploying, Kafka Connect, a Python consumer,
  broker health, ...) belong outside this repo, so a negative fails when
  **any** `rpcn-` skill fires
  (`input_match: '"skill"\s*:\s*"(?:[\w-]+:)?rpcn-[\w-]+"'`): a sibling
  skill picking one up is as wrong as the case's own skill doing so.
- **Sibling** near-misses are a request that belongs to the sibling: a write
  request, a request to apply a test report's proposed changes, a design
  note request (`rpcn-design`'s) or a request to change an existing pipeline
  (`rpcn-author`'s) for `rpcn-test`; a lint request, a request to test a
  pipeline against its design note (`rpcn-test`'s), or a request to design a
  pipeline before it is written or to describe an existing one as a design
  note (`rpcn-design`'s) for `rpcn-author`; and a request for the pipeline
  YAML, to change an existing pipeline or to apply a design change to it
  (`rpcn-author`'s), or a lint or a test against the design note
  (`rpcn-test`'s) for `rpcn-design`; and a design request
  (`rpcn-design`'s), a request for the pipeline YAML (`rpcn-author`'s),
  and a lint request or a question about the binary's version
  (`rpcn-test`'s) for `rpcn-explain`; and, for each of `rpcn-design`,
  `rpcn-author` and `rpcn-test`, a component question (`rpcn-explain`'s,
  epic 9 story 7: `component_question`, worded differently per skill). They assert only
  that their own skill stayed silent (`input_match` on that skill's name). The
  sibling firing is the right answer, and the sibling's own positives cover it.

Every case sets `max_turns: 2` and `allowed_tools: [Skill]`, plus
`tags: [trigger, positive]` or `tags: [trigger, negative]`. A run that stops
with "Reached maximum number of turns (2)" is normal: the Skill call (or its
absence) is already in the transcript.

Some `rpcn-test` positives echo the description's quoted phrases and some
are new phrasings, so read the results with that in mind:

| Case | Relation to the description |
|---|---|
| `trigger_test_pipeline` | contains "test my pipeline" verbatim |
| `trigger_check_yaml_errors` | close paraphrase of "check this Redpanda Connect config" |
| `trigger_rpk_version` | close paraphrase of "which rpk connect version do I have" |
| `trigger_installed` | close paraphrase of "is Redpanda Connect installed" |
| `trigger_lint_fails` | close paraphrase of "why does my pipeline fail lint" |
| `trigger_lint_pipeline` | new phrasing ("run a lint over …") |
| `trigger_config_valid` | new phrasing ("is this config valid") |
| `trigger_inline_broken` | new phrasing: a broken config pasted inline, with no trigger phrase |
| `trigger_bloblang_samples` | contains "check my Bloblang mapping against its samples" verbatim |
| `trigger_dry_run` | contains "dry-run my pipeline" verbatim |
| `trigger_unit_tests` | contains "write rpk connect unit tests" verbatim |
| `trigger_design_check` | contains "check my pipeline against its design note" verbatim |

The change and describe positives (stories 8.1 and 8.5) are listed the same way:

| Case | Relation to the description |
|---|---|
| `rpcn-author__trigger_change_pipeline` | close paraphrase of "change my pipeline to …" (the file named after "my pipeline") |
| `rpcn-author__trigger_apply_design_change` | contains "apply the design change …" verbatim |
| `rpcn-design__trigger_describe_pipeline` | close paraphrase of "describe my pipeline orders.yaml" ("describe my Redpanda Connect pipeline `pipes/orders.yaml`") |
| `rpcn-design__trigger_describe_existing` | new phrasing ("what does my pipeline `pipes/orders.yaml` do? Write it up as a design note") |

The `rpcn-explain` positives (epic 9 story 1) echo its description's phrases:

| Case | Relation to the description |
|---|---|
| `rpcn-explain__trigger_dedupe_cache` | close paraphrase of "can the redpanda cache back a dedupe" |
| `rpcn-explain__trigger_cache_restart` | close paraphrase of "which cache survives a restart" |
| `rpcn-explain__trigger_field_default` | close paraphrase of "what is the default of this field" and "what does drop_on_err do" |

## Run it

From the repo root (the plugin root), with a logged-in Claude Code >= 2.1.269:

```
claude plugin eval . --ablation none --runs 2 --tag trigger --no-publish --trust-plugin --json <out>.json
uv run tools/eval_gate.py <out>.json
```

- `--ablation none` runs only the with-plugin arm, so the `tool_used: Skill`
  graders count toward the score instead of being a with-only indicator.
- `--no-publish` keeps the HTML report local; nothing goes to claude.ai.
- `--runs 2` is the AD-13 minimum (decision 2026-11-21; it was 3).
- `claude plugin eval` also writes `evals/results/<timestamp>/`. Those
  timestamped folders are gitignored (`evals/results/*/`); the eval-record
  files `evals/results/<date>-<skills-hash12>-<mode>.json` (AD-13, AD-14;
  `<date>-<skills-hash12>.json` on older records) are not, because they are
  committed with the change.

To try a single case, add `--case 'rpcn-test__trigger_lint_pipeline' --runs 1`.
The gate rejects such a file (exit 2), because it needs the full suite.

## Recording a run

Every change that affects a skill (anything under `skills/`) carries an eval
record (R12, AD-14). CI does not run evals; it only checks that one passing
record covers every skill at its current content.

```
uv run tools/run_evals.py [--test-project ../rpcn-test-skills] [--runs 2] [--with-compare]
                          [--concurrency 4] [--jobs 4] [--resume | --full | --retry] [--plan]
```

Before any paid step it refuses (exit 2, naming the problem) when a file
sits directly under `skills/` (in no skill folder), when `sync_shared
--check` reports drift (run `uv run tools/sync_shared.py`), or when a
scenario's `expect.toml` has no `install` list.

It runs, in order: the `rpcn-test-skills` runner's own unit tests
(`uv run tests/test_run_scenarios.py` in the test project, free; a failure is
exit 2 before any paid step, naming the failed tests), the skills hash, the
trigger suite above, the gate (with `--cases-dir` set to this `evals/`), and
the `rpcn-test-skills` pass scenarios (`run_scenarios.py --source local:<this
repo>`). `--with-compare` adds the comparison scenarios (`[compare] enabled =
true`, four of them: `rpcn-test__compare_lint`, `rpcn-test__compare_diagnose`,
`rpcn-author__compare_write` and, from story 3.9, the Design comparison
`rpcn-design__compare_design`, about $4.70 for a 1-run smoke across its four
arms and the judge (story 3.9: $0.46, $1.05, $1.09, $0.57 and $1.51 the judge,
about 12 minutes); the four are about +$20 at 2 runs, so about $79 in all).
Each is scored the same way in every arm: its `score` is the known causes the
reply names (`[[compare.errors]]`) plus points on the file the arm writes
(`[[compare.files]]`: lints clean, a bounded run gives the expected outputs,
contains a string, holds one of several phrasings in any case (`any_of`), or
names components that `rpcn_check list` reports and claims none it doesn't), with
this repo's `rpcn_check.py` on both pinned binaries. The Design comparison
scores the design note each arm writes, not its format: one `any_of` point per
pattern the request calls for (the DLQ topic, retries with a count, per-key
ordering, dedupe), and one `components` point when the expected components are
named and listed on both pins and no component it claims in a component
position (next to a kind word, or beside a kind cell in a table) is invented; no pattern counts twice;
ties go to the blind judge's rank, then cost (the test project's README has the
details). The record's `compare` maps each comparison scenario to its winner.
A passing run writes
`evals/results/<YYYY-MM-DD>-<skills-hash12>-<mode>.json` (`mode` is `full`
or `scoped`, below), so a scoped and a full record of the same day and hash
never overwrite each other; records from before story 14 keep their
`<YYYY-MM-DD>-<skills-hash12>.json` name and are still read. A failing run
still writes its record, as `<YYYY-MM-DD>-<skills-hash12>-<mode>.failed-<HHMMSS>.json`:
the check ignores that name, so a failed re-run never replaces a passing
record. `passed` is true only when the gate is ok, the record covers every
skill (below), every gated scenario row passed and `run_scenarios.py` (when
anything ran) exited 0 with no crashed comparison arm. A record ignores ungated rows: a
scenario with `gate = false` (such as `rpcn-explain__reworded_kafka_cache`, a
measured case) is run and recorded with `"gate": false` on its row, but it
never fails a record and never passes one that would fail. Exit 0 passed, 1 not passed, 2 setup
error (no record), which includes a gate exit 2 (an incomplete suite): then no
scenario runs.

A record can pass only with `--runs` 2 or more, because the gate requires 2
runs per trigger case. `--runs 1` is a smoke run that never passes.

**What a record runs (scoped by default).** A full run costs about $76 to
$100, and a fix to one or two skills used to re-run every scenario (epic 9:
$197.21 for two such fixes). So by default a run (AD-13 Valid pass, What a
record runs):

- runs **the whole trigger suite, every time**, because routing depends on
  every description;
- runs **every gated scenario with no valid pass**. A scenario's pass is
  valid while all of these are unchanged: the hash of each skill in its
  `expect.toml` `install` list, the hash of its folder in the test project
  (its git-trackable files, as the skills hash, with untracked ones counted),
  the runner hash (`run_scenarios.py` and `arms.toml`), the pins hash
  (`tools/rpcn_versions.txt`) and `--runs`. So a new or changed scenario
  runs, and so does every scenario that installs a changed skill: a chain or
  an `npx_*` scenario runs when any skill it installs changed. A failed
  scenario has no valid pass, so it re-runs. A change to the runner, the pins
  or `--runs` makes no pass valid. A Claude Code version change does not
  invalidate a pass (the full records at an epic's close and a release
  refresh them);
- runs every ungated scenario (`gate = false`) and, with `--with-compare`,
  every comparison scenario, every time;
- **carries** every other scenario's valid pass from any record in
  `evals/results/` (the local, gitignored `*.failed-*.json` ones included;
  schema-1 records hold no per-scenario hashes, so they carry nothing). A
  carried row has `carried_from`, the record it first ran in.

A shared file (AD-2) is copied into every skill that lists it, so a change to
it changes each of those skills' hashes and their scenarios run; a stamp or a
pin roll changes every skill, so it needs a full run. The record says
`"mode": "full"` when nothing was carried, else `"scoped"`, so the first run
after story 14 is full with no flag.

- `--full` runs every scenario and carries nothing (`mode: full`). It does
  not imply `--with-compare`. Use it for a release and an epic's close.
- `--plan` prints the trigger suite, the scenarios a run would run (each with
  its reason), the passes it would carry (each with its source record) and
  the estimated scenario runs. It refuses as a run would, starts no session
  and writes no state. Run it before a paid record to see what it will cost.
- `--retry` is an alias of the default run, kept for habit.

**Coverage.** A record covers a skill when every gated, non-comparison
scenario that installs it has a valid pass in the record, run now or
carried. Ungated and comparison scenarios never count. A skill no gated
scenario installs is covered vacuously (the trigger gate's expected case list
still checks it). A record passes only when it covers every skill.

**Record shape (schema 2).** Besides `date`, `git_head`, `dirty`,
`plugin_version`, `claude_version`, `trigger`, `compare`, `passed` and
`cost_usd` (what this run cost; carried rows add nothing), a record holds
`mode`; the whole `skills_hash`, `skill_hashes` (one per skill: the same
formula and exclusions, limited to `skills/<skill>/`, with repo-relative
paths) and `descriptions_hash` (every skill's frontmatter `name` and
`description`, parsed as `validate_skills.py` does, in name order); the test
project's HEAD and `test_project_dirty`; `runner_hash`, `runner_files` and
`pins_hash`; `runs`; `ran` (each scenario run, with its reason); `covers`
(each covered skill at its hash) and `uncovered`. Each `scenarios` row holds
`name`, `result`, `runs`, `passed` (and `"gate": false` when ungated),
`install`, `skill_hashes` (of the skills it installs), `folder_hash` and,
when carried, `carried_from`:

```json
{"name": "rpcn-test__lint_broken", "result": "PASS", "runs": 2, "passed": 2,
 "install": ["rpcn-test"], "skill_hashes": {"rpcn-test": "…"}, "folder_hash": "…",
 "carried_from": "evals/results/2026-12-24-abc123def456-full.json"}
```

**Resume.** A record takes 45 to 100 minutes and about $76, so an interrupted
one (Ctrl-C, a dead session) need not start again from the first case:
`uv run tools/run_evals.py --resume` (with the same flags) continues the last
run for the current skills hash. Every run keeps its state in
`evals/results/.resume/<skills-hash12>/` (gitignored, never committed):
`state.json`, written atomically, and the trigger JSON. These folders
accumulate (one per skills hash ever run, about 10 MB for 18 today) and
nothing deletes them. One is safe to delete by hand once no `--resume` will
use it. `--resume` reads only the current skills hash's folder (the first 12
characters of the `skills_hash` that `uv run tools/eval_record_check.py`
prints), so any other folder may go (the `retry-<stamp>/` copies that the
old `--retry` left are no longer read). Keep the current one while its record
is unfinished or failed. A hash comes back when `skills/` is reverted to
earlier content, so an old folder you delete can't be retried again. A resume reuses only
work that is provably the same, and keeps it whether it passed or failed, so it
never retries a failure away. It keeps the plan the run saved in its state
(the scenarios to run and the carried rows), and plans nothing anew:

- each trigger case with `--runs` complete runs (each with its grader
  results) in the saved trigger JSON. Only the other cases run, one
  `claude plugin eval --case <name>` each (still `--no-publish`), merged into
  that JSON with `costUsd` summed and `partial` false only once every case is
  complete, so the gate scores it like a single run. With no readable saved
  JSON, or no complete case in it, the whole trigger stage runs again.
- each finished scenario run: `run_scenarios.py --resume <the earlier
  runs/<timestamp>>` copies every full record in unchanged (it keeps its
  `dir`) and runs only the crashed, half-written and missing runs, in a new
  runs folder. A comparison scenario is reused only when its whole comparison
  finished. `results.json` is saved atomically.

It refuses with exit 2, naming each mismatch and before any paid step, when
the full skills hash, the `rpcn-test-skills` HEAD or its `git status
--porcelain`, `--runs`, `--with-compare`, the scenario list, the trigger case
list or a trigger case's files (`prompt.md`, `graders/*`: one hash per case
folder) differ from the saved state; when there is no state for this hash
("nothing to resume"); or when the earlier `results.json` is unreadable. It
never silently starts over: run without `--resume` for that, which overwrites
the state. A resumed record has a `resumed` object (`state_dir`, `runs_dir`
relative to the test project, `trigger_cases` and `scenario_runs` reused), and
`eval_record_check.py` takes it like any other record.

**Retry (before story 14).** `--retry` used to re-run only the failed
scenarios of a finished run for the same skills hash, and refused on any
change under `skills/`. Its records say `"mode": "retry"` (schema 1); they
still count for CI by whole-hash match, and never satisfy a release.

**Run time and parallelism.** One session at a time, a full default run
took about 58 minutes (story 2.8: 954 s for the trigger gate's 90 sessions,
2,522 s for the 69 scenario runs). Two flags run sessions in parallel at the
same cost and the same 3-run bar, aiming at about 16-18 minutes:

- `--concurrency <n>` (1-8, default 4) is passed to `claude plugin eval` as
  `--concurrency`: up to n trigger sessions at once. Results keep case order.
- `--jobs <n>` (1-8, default 4) is passed to `run_scenarios.py` as `--jobs`:
  up to n scenario runs at once. `results.json` keeps scenario and run order;
  comparison scenarios still run one at a time, after the others.

The stages stay in order: the trigger gate finishes before any scenario
starts. Every session shares one Claude account rate limit, so a higher value
can hit it; `--concurrency 1 --jobs 1` is the old sequential run.

- **Commit the record** with the change. CI's step `Eval record matches the
  skills (R12)` runs `uv run tools/eval_record_check.py` (no test project, no
  network: it trusts each record's coverage list). It passes when one
  committed record has the current whole skills hash and `passed: true`, and
  either is schema 2, lists every current skill in `covers` at its current
  hash and has the current `descriptions_hash`, or is schema 1 (which counts
  by the whole-hash match alone). Otherwise it exits 1, naming each uncovered
  skill. A file directly under `skills/` fails it too, naming the file. A
  scoped record is enough for CI.
- **The skills hash** is the sha256 over every git-trackable file under
  `skills/` (path, NUL, file sha256, newline, in path order; no
  `__pycache__/`, nothing gitignored). Edits to `evals/`, `tools/` or docs
  don't change it, so they need no new record. Any byte under `skills/` does.
- **Cost:** about $75.80 for a default run at 2 runs (trigger suite ~$7.30, the
  seventy-seven pass scenarios x 2 ~$68.48; it was about $47 at 3 runs with forty: one
  pass of thirty-eight of them at `--runs 1` cost $12.39 in story 3.1, plus about
  $0.40 for the two added after it, story 3.2's five `rpcn-design__pattern_*`
  scenarios cost about $0.42 a run each, and story 3.3's five
  `rpcn-design__ask_*` scenarios about $1.90 a run together, and story 3.4's
  two-step `rpcn-design__chain_headless_draft` about $0.70 a run and
  `rpcn-design__headless_drop` about $0.41, and story 3.5's
  `rpcn-design__rerun_deviations` about $0.50 a run,
  `rpcn-design__rerun_none` about $0.46, `rpcn-design__rerun_bad_header`
  about $0.15 and `rpcn-design__rerun_ask` about $0.13; the three-step
  `rpcn-design__chain_tracer` about $1.25 a run, and story 3.6's four
  three-step `rpcn-design__chain_<family>` chains are the largest at about
  $1.60 a run each, with story 3.8's three-step `rpcn-design__newcomer_e2e`
  about $1.25 a run, and story 8.1's `rpcn-design__describe_pipeline` about
  $0.60 a run, `rpcn-design__describe_unlisted` about $0.43,
  `rpcn-design__describe_no_target` about $0.47,
  `rpcn-design__describe_missing` about $0.37 and
  `rpcn-design__describe_existing_note` about $0.18, and story 8.2's
  `rpcn-author__change_propose` about $0.24 a run,
  `rpcn-author__change_apply` about $0.17, `rpcn-author__change_stale`
  about $0.13 and `rpcn-author__change_unlisted` about $0.20, and story
  8.3's `rpcn-author__change_edit` about $0.30, and story 8.4's
  `rpcn-author__chain_design_change` about $2.26,
  `rpcn-author__chain_change_departs` about $1.22 and
  `rpcn-author__change_departs_edit` about $0.35,
  `rpcn-author__design_change_edit` about $0.31,
  `rpcn-author__design_change_none` about $0.26 and
  `rpcn-author__design_change_no_note` about $0.19). The record's `cost_usd` holds the measured total.

## The gate

`tools/eval_gate.py <aggregate-result.json> [--min-accuracy 0.9] [--min-runs 2] [--cases-dir evals]`
counts every run of every `<skill>__trigger_*` and `<skill>__miss_*` case, for
any skill (the eval output has no tags, so the name decides). A run is correct
when its trigger grader passed and its `error` does not start with `API`.

**The case list.** The trigger case names in the result must equal the
`<skill>__trigger_*` and `<skill>__miss_*` folders in `--cases-dir` (default:
this `evals/` folder). A folder with no result (a dropped case) or a result
with no folder (an unknown case) is an incomplete suite: exit 2, with each one
named in `errors` and in `error`. So the suite can't shrink unnoticed.

| Exit | Meaning |
|---|---|
| 0 | accuracy >= 0.9 and no negative run fired the skill |
| 1 | accuracy below the minimum, or any negative run fired; see `failed_runs` |
| 2 | missing or unreadable file, `schemaVersion` not the integer 1, no trigger cases, no trigger case folders in `--cases-dir`, an incomplete suite (no positive or no negative case, a case with fewer than `--min-runs` runs, a missing or extra case), or a partial run |

When the gate fails, `failed_runs` lists the phrasings to address. Fixing them
means changing the skill's description, which is a separate decision.

## Cost

About $0.07 and 7 s per run, so roughly $7.30 for the full 52 cases x 2 runs ($10.90 at 3).
These evals run locally only, never in CI (CI holds no Claude credentials).

## The weekly pin-roll pull request

`.github/workflows/pin-roll.yml` runs `tools/pin_roll.py` every Monday and on
demand (R5, AD-14). When Redpanda Connect publishes a release newer than the
newest pin (drafts, prereleases and `-rc` tags never count), it replaces the
newest pin in `tools/rpcn_versions.txt` (the floor stays), fetches and checks
the binary, runs `tools/gen_refs.py`, pushes a `pin-roll/v<version>` branch
and opens a pull request. It never merges. It skips a version whose open pull
request already exists. If the version's branch is on origin with no open pull
request (closed unmerged), it fails with state `stale-branch`: delete the
branch (`git push origin --delete pin-roll/v<version>`) or reopen its pull
request, then re-run. The job never deletes a branch. After opening the new
pull request, it closes each open roll from this repository whose head is
exactly `pin-roll/v<X.Y.Z>` with X.Y.Z older than the new version, with a
comment naming the new one. Their branches are kept, and a refused close is
reported without failing the job. If gen_refs fails, the job restores the
tree and removes only the files that were not there before.
`uv run tools/pin_roll.py --dry-run` prints the plan and changes nothing.

The pull request's body is a checklist of what the job can't do:

- run `uv run tools/run_evals.py` locally on the branch and push the passing
  record, since `gen_refs` changed `skills/` (the synced copies, and each
  SKILL.md's `metadata.rpcn-refs-version` stamp, which `gen_refs` owns; the
  release tool stamps only `plugin-version`). A pull request opened with
  `GITHUB_TOKEN` starts no CI run; that push starts it;
- re-prove the `SOURCES.md` rows that cite the old pin on the new one;
- re-prove each fact in `tools/shared/facts/` and move its "Applies to"
  upper end to the new pin;
- update the tested-pin wording in `tools/shared/rpcn_check/SCHEMA.md` and
  `skills/rpcn-author/references/questions.md` (then `tools/sync_shared.py`);
- update the checks in the local test project (`../rpcn-test-skills`) that
  name the old pin, then run its tests before the eval record.

Below the checklist, a "Validator on the rolled tree" section shows
`tools/validate_skills.py`'s errors on the rolled tree, says it passed, or says
why it could not run. It is information only and never changes the job's exit
code: a fresh roll fails the facts' ranges until they are re-proved. A dry run
has no rolled tree, so its body has no such section.

Before the first run, turn on "Allow GitHub Actions to create and approve pull
requests" (Settings -> Actions -> General -> Workflow permissions). With it
off, the job pushes the branch and fails naming the setting; open the pull
request by hand (`gh pr create --head pin-roll/v<version>`) or delete the
branch and re-run.

## Releasing

`tools/release.py` cuts a plugin release in two steps, with an eval record
between them, so the released bytes are the evaluated bytes (R6, AD-12,
AD-14). Both steps run only from a green `main`: the branch is `main`, `HEAD`
equals `origin/main` after a fetch, the newest `ci.yml` run on `main` is for
`HEAD` and concluded `success`, the version is `X.Y.Z` and newer than
`plugin.json`'s, and no `v<version>` tag exists locally or on `origin`.

1. `uv run tools/release.py prepare <version>` on a clean tree (untracked
   files count) writes the version to `.claude-plugin/plugin.json`, each
   SKILL.md's `metadata.plugin-version` and `PLUGIN_VERSION` in
   `tools/shared/rpcn_check/rpcn_check.py`, syncs the skills' copies and runs
   the validator. It commits nothing, and a red validator puts every file
   back. `rpcn-refs-version` stays `gen_refs`'s.
2. `uv run tools/run_evals.py --full` records a full run for the stamped
   skills (the stamp changes `skills/`, so the previous record no longer
   matches). The tag step accepts only a passing `mode: full` record, of
   either schema, for the skills hash: a scoped (or older retry) record is
   refused, and the message names the full-record need.
3. `uv run tools/release.py tag <version>` accepts only `prepare`'s files plus
   that one passing record under `evals/results/`, and names anything else.
   It commits them as one stamp commit and tags it `v<version>`. If tagging
   fails the commit stays, and the message gives the `git tag` command.

The tool never pushes. Push `main` and the tag yourself:
`git push origin main v<version>`.

### Failure-mode candidates

`uv run tools/mine_failure_modes.py` reads `redpanda-data/connect`'s `bug`
issues, closed and open, through `gh` (signed in) and writes
`.cache/failure-mode-candidates.md` (gitignored; `--out` for another path).
Each candidate gives a Symptom, a Fix, its Source issue, Fixed in (`open`
for an open issue, or a hint of the first release after the close) and the
skill it fits, with the rule that matched. Duplicates, issues already in a `failure-modes.md` and fixes
older than the floor are left out (`--all` keeps the old ones). Tick
`- [x] pick` on the ones to keep, then write them as story 4.8's
`references/failure-modes.md` entries, confirming Fixed in and filling Cause
and Proof. The tool never writes a skill file.
