# Review: AD-13 / AD-14 per-skill eval records (backlog story 14)

- Date: 2026-12-23
- Target: the uncommitted diff to `architecture-rpcn-skills.md`, AD-13 Records and What a record runs (l.303-316), AD-14 eval-record check, Release, Epic close, mermaid (l.321-341)
- Lenses: rubric, reality check (code as of HEAD 643b532, test project HEAD 4ed7a18), adversary
- Scope: how the adopted decisions are written. The decisions themselves (per-skill hashes, trigger suite every time, `--full` for release and epic close) are not re-opened.

## Verdict

The direction is sound, but the written rules don't yet hold. Two things break them. First, a passing scenario run is keyed to one skill's hash, but a chain proves a combination of hashes. Second, the coverage definition counts scenarios that routine runs never execute: comparisons, which need `--with-compare`, and ungated scenarios. Two implementers who follow the text literally would disagree on coverage, retry carry-over and the descriptions hash. A merge of two branches could also pass CI with an untested chain.

## Findings

### F1 (critical): coverage is per skill hash, but a chain's pass proves a tuple of hashes (merge skew)

Spine l.310 and l.328. "A record covers a skill when it ran, and passed, every scenario whose install list contains that skill", and the check passes when each skill is covered, "which may be a different record for each skill".

Counterexample. Main is at design d1, author a1, test t1, all covered by full record R1.
- Branch X changes author to a2. Scoped record R2 re-runs every scenario that installs author, including the 7 three-skill chains, which run at d1. R2 covers author@a2.
- Branch Y changes design to d2. Scoped record R3 re-runs every scenario that installs design, including the same chains, which run at a1. R3 covers design@d2.
- Both branches merge. Main is now d2, a2, t1. The check finds author covered by R2, design by R3 and test by R1, so CI is green. No chain has ever run at (d2, a2).

The same hole opens on one branch whenever two skills change in separate record runs. The rule never says whether a record that covers a skill at hash h stays valid after another skill in one of its chains changes. Implementer A keeps it valid, which is the text read literally. Implementer B drops it, which is safe, but then every coupled skill re-runs together and the saving goes away.

Fix wording, Records: "A scenario's pass is valid while every skill in its `install` list still has the hash the record recorded for that run. A record holds, per scenario, its `install` list and those hashes. A skill is covered when every scenario that installs it has a valid pass in some committed passing record." AD-14 check: "...each skill is covered (AD-13 Records): every scenario the records list for it has a valid pass at the current hashes of all the skills it installs."

### F2 (high): the coverage definition counts comparison and ungated scenarios that runs skip or ignore

Spine l.310 and l.313. Reality:
- `run_evals.py` `list_scenarios(project, with_compare)` (l.182) leaves out every `[compare] enabled = true` scenario unless `--with-compare` is given. Every recent record has `"compare": null`. Four comparisons install author, design or test (`rpcn-author__compare_write`, `rpcn-design__compare_design`, `rpcn-test__compare_lint`, `rpcn-test__compare_diagnose`). Read literally, no default run, scoped or full, ever covers those three skills.
- `gate = false` scenarios (`rpcn-explain__reworded_kafka_cache`) are "run and recorded, but never decide the record" (run_evals docstring l.95-101; AD-13 Gate). "Ran, and passed, every scenario" makes a failing ungated scenario block coverage, which contradicts the Gate.
- `--full runs every scenario` (l.314) disagrees with today's "full" record, which `release.py` `find_passing_full` accepts (`mode` "full" or absent) even without `--with-compare`. Implementer A has `--full` imply `--with-compare`. Implementer B keeps them as separate flags, and its "full" records skip the benchmarks.

Fix wording: "A record covers a skill when it ran, and passed, every gated scenario that installs that skill. `gate = false` scenarios run and are recorded but decide nothing. Comparison scenarios count only when the record ran with `--with-compare`, and then only the `ours` arm's pass checks decide." Then make one choice explicit: either "comparisons are outside coverage and run only with `--full`", or "`--full` implies `--with-compare`, and a scoped run includes the comparisons of the skills it re-proves." State that the record carries `with_compare`.

### F3 (high): CI can't evaluate "covers" as defined, and test-project changes never re-run anything

Spine l.310, l.313 and l.328. The definition depends on "every scenario whose install list ... contains that skill". The scenario list lives in `../rpcn-test-skills`, which CI never has (AD-14 CI environment). So `eval_record_check.py` has to trust what the record says it covers. The rule doesn't say that, so one implementer will try to rebuild coverage and fail in CI.

Coverage is also keyed only to skill hashes. Edit a scenario's `expect.toml`, add a scenario for an unchanged skill, or change `run_scenarios.py` (RUNNER_FILES, run_evals l.727), and nothing is uncovered, so nothing runs until the next `--full`. Today, any skill change re-runs everything, which hides this. Story 9.8 changed only the test project, and under this rule it would have recorded nothing.

The spine's compare clause, "also runs when `arms.toml` changed", can't be computed either. Top-level records hold no test-project HEAD and no `arms.toml` hash; `test_project_head` exists only inside `retried_from`. Retry today also refuses when `claude --version` or `tools/rpcn_versions.txt` changed, and the per-skill rule says nothing about either.

Fix wording, Records: "...the test project's HEAD and a hash of each scenario folder it ran and of `run_scenarios.py` and `arms.toml`. `run_evals.py` treats a scenario as unproved when its folder, a runner file or `tools/rpcn_versions.txt` changed since its last valid pass, or when it is new. `eval_record_check.py` reads only the committed records: the skills each one lists as covered, with their hashes. It never reads the test project."

### F4 (high): the retry text is too vague for two implementers to agree

Spine l.316: "`--retry` carries passing runs skill by skill, instead of refusing on any change under `skills/`."
- "Skill by skill" is the wrong unit. Implementer A carries a chain's run when the folder-prefix skill (`rpcn-design__chain_*`) is unchanged. Implementer B carries it only when every skill it installs is unchanged. Only B is correct, as F1 shows.
- Trigger cases: today's retry carries passing trigger cases because the skills hash cannot change. With per-skill carry-over, a description change has to re-run every trigger case, since "routing depends on every description" (l.312). The text doesn't say so.
- Today's retry refuses when a passing record already exists for the whole hash, and its state lives under `.resume/<skills-hash12>/` (l.617). Once retry may start from a different whole hash, the spine has to say which earlier run it starts from.
- The difference between `scoped` and `retry` is undefined. Both run only what is unproved and reuse the rest. What does a retry of a scoped run cover, and what mode does it record?

Fix wording: "`--retry` starts from the newest finished run for any whole hash. It carries a scenario run when every skill in its `install` list has the hash it had then, and its folder and the runner files are unchanged. It carries trigger cases only when the descriptions hash and the case folder are unchanged. Its record says `mode: retry`, and its covered skills are computed by the Records rule over the carried and the re-run results together. `scoped` means a fresh run of only the unproved scenarios. Neither counts as `full`."

### F5 (medium): the descriptions hash is undefined, hard-codes "four", and picks "the newest" record

Spine l.306 and l.329.
- "The four descriptions": `skills/` holds four today, but the spine's own scope says seven lifecycle skills plus `rpcn-explain`. Adding a skill would leave the rule wrong.
- The rule doesn't say what is hashed. Raw `description:` bytes? The parsed YAML value? Name and description together? In what order? `run_evals.py` writes the value and `eval_record_check.py` recomputes it. If they parse differently, every record fails.
- "The newest record" is ambiguous. Records sort by `<date>-<hash12>`, which is not chronological within one day. It could also land on a scoped record whose trigger stage is what failed. Every passing record ran and passed the trigger suite, so "newest" adds nothing.

Fix wording: "a hash of every skill's frontmatter `name` and `description` values, parsed as `validate_skills.py` parses them, in skill-name order (`eval_record.descriptions_hash`)". AD-14: "some committed passing record has the current descriptions hash."

### F6 (medium): the per-skill hash and the record format leave room to diverge; no migration and no file-name rule

Spine l.303-308.
- "The same files and exclusions, limited to `skills/<skill>/`": paths could be repo-relative or relative to the skill folder. Both readings are reasonable, and they give different digests. Fix: "`eval_record.skill_hash(root, skill)`: the `skills_hash` algorithm over `skill_files()` entries under `skills/<skill>/`, with repo-relative paths." Both tools must call this one function.
- A file directly under `skills/` (none today) changes the whole hash but no skill's hash. The check would pass and nothing would re-run. Fix: "the check fails on a tracked file under `skills/` outside a skill folder."
- `load_record` requires `schema == 1`. No rule covers the new fields or the existing schema-1 records, which have no per-skill hashes, no covered skills and sometimes no `mode`. Implementer A treats a schema-1 record whose whole hash matches as covering every skill. Implementer B ignores it. Fix: "new records are schema 2. A schema-1 passing record covers every skill when its `skills_hash` equals the current whole hash, and nothing otherwise."
- File name `<date>-<hash12>.json`: a scoped record and a later `--full` on the same day at the same whole hash get the same name, and one overwrites the other. Today retry avoids this by refusing when a passing record exists. Fix: "a second passing record for the same date and hash gets `-<mode>` before `.json`". Alternatively, say that a full run replaces a scoped one.
- AD-14 l.330 still says `<date>-<skills-hash>.json`, while AD-13 says `<hash12>`. Align them.

### F7 (medium): the shared-file claim holds only after `sync_shared` runs

Spine l.316: "a change to a shared file changes the hash of every skill that carries it". That is true only once `tools/sync_shared.py` has copied the change. `run_evals.py` never checks for drift (it has no `sync_shared` reference). A developer who edits `tools/shared/` and runs evals before syncing gets a scoped run that skips every affected skill. CI catches the drift, but only after the money is spent and the record is wrong. Fix: "`run_evals.py` refuses (exit 2) when `sync_shared --check` reports drift."

### F8 (low): stamps are hashed, so every release and pin roll is a full re-run anyway

The brief assumed `eval_record.py` leaves stamp lines out of the hash. It doesn't: `_excluded` drops only `__pycache__/` and `*.pyc` (l.46-48).
- `release.py prepare` rewrites `plugin-version` in every SKILL.md and every `rpcn_check.py` copy.
- `gen_refs` rewrites `rpcn-refs-version`, `REFS_VERSION` and the generated references in every skill.

So every release and every weekly pin roll changes every per-skill hash and costs a full run. That fits AD-12, because the stamps change behaviour (`newer_than_refs`), and it fits the release rule. Two things should still be written down:
- the per-skill hash keeps the stamps on purpose, so nobody "optimises" them out;
- the pin-roll PR (AD-14 Weekly job) needs a run over every skill.

Fix wording, after l.305: "Stamp lines are hashed (AD-12): a release or pin roll uncovers every skill."

### F9 (low): `[[step]]` has no install list

Spine l.310: "(`expect.toml` `install`, plus its steps' lists)". `run_scenarios.py` `STEP_KEYS = {"prompt", "skill", "status"}` (l.146), and the validator requires "install holds every step's skill" (l.304). Steps have no list of their own. Fix: "whose top-level `expect.toml` `install` list contains that skill (it holds every step's skill)."

### F10 (low): `release.py` matches the rule but leaves `scoped` implicit

`find_passing_full` accepts `mode` "full" or absent. A new `scoped` record is correctly refused. AD-14 Release (l.333) is consistent with the code. Stating it explicitly would help: "`scoped` and `retry` records never satisfy a release." Epic close (l.334) is a process rule. Epic 9 closed on `mode: retry` records (2026-12-22), so the rule applies from epic 10 on, and the Notes should say so.

## Rubric summary

| Rule | Prevents its divergence? | Enforceable? | Story 14 Requirement covered |
|---|---|---|---|
| Records / covers | No (F1, F2) | Not in CI as written (F3) | "eval_record_check fails when any skill's hash has no passing record": yes, once F1 and F3 are fixed |
| What a record runs | Partly (F3: test-project changes) | Yes, in run_evals | one-skill change runs its scenarios and chains: yes; shared change runs every copier: yes, given F7; trigger always: yes; `--full`: needs F2 |
| `--retry` | No (F4) | Yes | not in the story; A4 motivated it |
| Descriptions check | Partly (F5) | Yes, once the hash is defined | "trigger suite's record matches all current descriptions": yes |
| Release `full` | Yes | Yes (`find_passing_full`) | yes |
| Epic close | Yes | Process only (stated) | yes |

Cross-AD checks:
- AD-2: consistent, given F7.
- AD-12: consistent (F8).
- AD-13 Repetition: unaffected.
- AD-13 Gate: contradicts the coverage definition (F2).
- AD-13 What users install (`npx_*`): consistent; each installs one skill.
