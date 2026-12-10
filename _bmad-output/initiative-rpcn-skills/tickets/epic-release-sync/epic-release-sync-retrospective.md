---
epic: epic-release-sync
date: 2026-12-10
verdict: accepted-with-open-items
criteria: declared
headless: false
---

# Epic 4, Release sync: retrospective

State: final. Phases 1, 2, 4 and 5 are done. Phase 3 (team discussion) was not asked for. The user confirmed the verdict and decided the action items on 2026-12-10.

## Epic summary

Epic `epic-release-sync` (id 4), "Release sync, versioning and failure modes", covers initiative R10, R11 and R18. All 10 tickets are finished, so `pending_tickets` is empty.

| Ref | Ticket | Status | State | Route | Baseline | Range |
|---|---|---|---|---|---|---|
| 4.1 | Tracer: gen_refs writes the component index | done | done | full | `cafde62` | `cafde62..3f591c4` |
| 4.2 | Weekly pin-roll job | done | done | full | `3f591c4` | `3f591c4..633d94a` |
| 4.3 | Validator blocks deprecated and removed components | done | done | full | `633d94a` | `633d94a..061b740` |
| 4.4 | SKILL.md stamps carry the refs version | done | done | full | `061b740` | `061b740..3921ff6` |
| 4.5 | Skills warn when the binary is newer | done | done | full | `3921ff6` | `3921ff6..055213b` |
| 4.6 | Release tool stamps and tags | done | done | full | `055213b` | `055213b..9df7418` |
| 4.7 | Failure-mode mining tool | done | done | full | `9df7418` | `9df7418..037e953` |
| 4.8 | Curated failure-mode entries ship | **built** | review | full | `037e953` | `037e953..0793cc7` |
| 4.10 | Shared facts follow the AD-11 shape | **built** | review | full | `0793cc7` | `0793cc7..d46812c` |
| 4.9 | Refactor sweep | **built** | review | oneshot | `d46812c` | `d46812c..6dc3316` (inferred, to HEAD) |

Tickets 4.8, 4.10 and 4.9 are still at `built`: the build finished them, but they are not marked done yet.

The ranges run from each plan's `baseline_revision` to the next baseline in history order. The whole epic is `cafde62..6dc3316`: 31 commits, one merge (`db2b28f`, measured), 89 files changed, +13,018/−122. `git_evidence.py` output for each range is in the session scratchpad (`retro4/ev-*.json`).

Commits inside the ranges that belong to no epic 4 ticket:
- In 4.2's range: the 4.120.0 pin roll from the job's first run (`cc9c7df`, `c292121`, `467b114`, `56b0c49`, merged as `db2b28f`, PR #2), `rpcn_check links` (`6ac5f91`, `19221df`, `3b66fdb`, plan `plan-pipeline-links.md`), and the VS Code design-link docs (`633d94a`).
- In 4.8's range: the planning commit for AD-16, R23, story 4.10 and epic 9 (`0793cc7`).
- In 4.9's range: the host temp folder (`520e76b`, plan `plan-host-temp-folder.md`), the rpcn-test design-check fix (`f957fb5`) and the shared eval record (`6dc3316`).

### Evidence inventory

| Evidence | Available | Notes |
|---|---|---|
| Epic file | yes | Requirements R1–R8, Constraints, Done when, Notes with the user's decisions of 2026-11-28 and 2026-12-05 |
| Entries and story files | entries only | `file` is null for every ticket: no story file was pulled, so each plan's frozen block is the ticket |
| Plans | 10 of 10 | Each has a baseline, a triage log and a Verification section. Every review ran the quick lens only: 59 findings in total, none high (4.10's log has 6 rows and no summary line) |
| Eval records | 5 passing | `2026-11-30-04ac9200bc1f` (4.1), `2026-12-01-412ef7dc932a` (pin roll), `2026-12-01-40f415d03e76` (links), `2026-12-02-04434bf82f00` (4.3–4.5), `2026-12-10-225780bfae69` (4.8, 4.10, 4.9, temp folder) |
| Failed eval records | 2, untracked | `2026-12-08-cd12999e0b13.failed-150215.json` (`rpcn-test__unit_bug`), `2026-12-08-225780bfae69.failed-155048.json` (`rpcn-design__describe_unlisted`) |
| CI runs | yes | `ci.yml` green on `6dc3316`. `pin-roll.yml` has two runs: `workflow_dispatch` on 2026-12-01 (PR #2, merged) and `schedule` on 2026-12-07 (PR #3, 4.121.0, still open) |
| Run folders | none | The epic folder has no `<type>-*/` folders |
| Companions | the architecture spine | Opened only for AD-6 (follow-through) |
| Previous retro | yes | `epic-existing-pipelines/epic-existing-pipelines-retrospective.md` (epic 8, 2026-11-28) |
| Session logs | partial | This session's log covers 4.8 (late), 4.10, 4.9 and the record. Logs for 4.1–4.7 were not found in the project's session folder, so process lessons for those tickets come from the plans and commits only |
| Release tags | none | `release.py` (4.6) was proved on a test checkout, as R6 asks. No real release has been tagged |

## Findings

Sources:
- The diff review ran `bmad-review`'s adversarial, edge-case and verification-gap lenses over `cafde62..6dc3316`, looking hardest at the boundaries between tickets. Narrowing: one agent ran the three lenses one after another, not one subagent per lens, and it did not read `mine_failure_modes.py` line by line, `test_release.py`, or the `rpcn_check links` parser.
- The aggregate views were worked out by a second agent from the code and from `git_evidence.py`.
- I re-checked F1, F2, F3, F6, F11 and the pin-roll lifecycle in F8 against the source myself.
- Test suites: 581 passed and 196 subtests passed, with nothing skipped, on both real pins.

### Boundaries between tickets (diff review)

| # | Sev. | Finding | Source | Disposition | Prevent the next one |
|---|---|---|---|---|---|
| F1 | medium | **A pin roll leaves the facts' "Applies to" ranges stale, and nothing notices.** 4.2 was built before 4.10 added "Applies to". On a roll, gen_refs moves `REFS_VERSION` and the stamps. All 17 `caches.md` entries still say `4.100.0–4.120.0`. The roll's checklist and its "lines naming 4.120.0" list leave out `tools/shared/facts/`. The validator checks only each range's form, never that its upper end reaches the index pin. So the 4.5 warning goes quiet on a binary whose facts were never re-proved. | `tools/pin_roll.py` `PIN_WORDING_FILES` and `pr_body`; `tools/validate_skills.py:762` `FACT_RANGE_RE`; `tools/shared/facts/caches.md` | **fix now, before the next pin roll** | A story that adds a new pinned field checks the pin-roll job's checklist |
| F2 | medium | **The deprecated scan ignores category.** `load_deprecated` maps bare names, so a component that is stable in one category is blocked in all of them. In today's index `sql` is a stable cache but deprecated as an output and a processor, and `jira` and `parquet` are stable inputs but deprecated processors. A reference that writes `` `sql` `` for the cache fails the scan. 4.10's workarounds were the Proof-line skip and the prose "a sql cache". No plan records this as a decision. | `tools/validate_skills.py:231–273`; `tools/shared/generated/components.json` | defer (story) | A gate's matching rule names its unit: name, or category and name |
| F3 | medium | **4.5 removed a behaviour condition to fit the size cap, and it was fixed only outside any ticket.** `a4efa8f` changed rpcn-test's "Then, only with a design note, `references/design-check.md`" to "Then `references/design-check.md`" to make room for the warning. 4.5's record passed. The regression showed only in the 2026-12-08 failed record, and `f957fb5` fixed it with no ticket. rpcn-test now has 4,797 characters (4,803 bytes), so the next addition must cut something again. The validator's size rule counts tokens and only warns (`validate_skills.py:584`). | `a4efa8f`; `f957fb5`; `evals/results/2026-12-08-cd12999e0b13.failed-150215.json` | accept (fixed); lesson below | A cut made to fit the cap names the condition it removes, and a scenario covers that condition |
| F4 | low | A `binary test: <name>` Proof is checked only for its form, not that the test exists. All 9 cited names exist today. | `tools/validate_skills.py:763` | fix now, with F1 | — |
| F5 | low | The facts and failure-modes parsers find fences with `^\s*(```\|~~~)`, but the deprecated scan uses CommonMark fences. A four-backtick fence can make the two read the same file differently. Confidence medium. | `tools/validate_skills.py:154` | defer | — |
| F6 | low | **`release.py tag` refuses while `*.failed-*.json` records are untracked.** `tag` allows only the stamps and one record, and two failed records sit untracked now. | `release.py` `tag` (`changed - expected - {record}`); `evals/results/*.failed-*.json` | fix now (decide the failed records) | `run_evals.py` and `release.py` agree on what a failed record is |
| F7 | low | The pin-roll job doesn't run the validator, and its pull request gets no CI run, since it's opened with `GITHUB_TOKEN`. A newly deprecated component shows up only after the maintainer pays for the eval record and pushes it. "Blocked in CI" also relies on branch protection, which the repository doesn't show. | `tools/pin_roll.py` `run`; `.github/workflows/pin-roll.yml:10–11` | defer | — |
| F8 | low | **The pin-roll lifecycle stops at "propose".** `already_proposed` checks only the new version's branch. A closed but unmerged `pin-roll/vX` branch silences the job until the next release. A newer release opens a second pull request beside the old one. Right now PR #3 (4.121.0, 2026-12-07) is open on a `main` from before 4.10, and `pin_roll.py --dry-run` already finds **v4.122.0**, so Monday's run would open a second roll. | `tools/pin_roll.py:256–271`; PR #3; dry run of 2026-12-10 | fix now (operational: roll 4.122.0, close PR #3); code change deferred | — |
| F9 | low | If gen_refs fails during a roll, files it newly created stay untracked, though the message says "The tree was restored." Confidence medium. | `tools/pin_roll.py` `except Exception` path | defer | — |
| F10 | low | A `tools/shared/failure-modes/*.md` source that no `shared.txt` maps is never checked for shape. The miner counts as curated only the URLs already synced into skills. | `check_failure_modes`; `mine_failure_modes.py:392` | defer | — |

### Spec against the as-built

| # | Finding | Source | Disposition |
|---|---|---|---|
| F11 | **R6 was reinterpreted.** R6 and AD-12 say the release commit stamps both `plugin-version` and `rpcn-refs-version`. As built, `release.py` stamps only `plugin-version`; gen_refs owns `rpcn-refs-version` and `REFS_VERSION`. The 4.4 plan recorded "the architect reconciles that wording later", and AD-12 still has the old wording. | `tools/release.py:34–38`; architecture spine AD-12 (Stamp); 4.4 plan l.25 | fix now: spec reconciliation (proposed) |
| F12 | R8's "every `SOURCES.md` row passes" has no automated check, since the validator never scans `SOURCES.md`. The #4663 row (the `redpanda` input's lag metric) was proved by hand. It is neither of the two forms R8 allows. | `validate_skills.py:132` `NOT_SCANNED`; `SOURCES.md:37` | defer |
| F13 | R7 is met with 2 distinct entries for 3 skills: rpcn-author and rpcn-test share `tools/shared/failure-modes/author-test.md`. | `shared.txt`; `RealRepo.test_every_skill_has_a_failure_mode_naming_its_issue` | accept |
| F14 | Added behaviour: the miner also proposes *open* bug issues (`037e953`), and R7 names closed ones. It had its own plan. | `037e953`; `plan-4-7-mine-open-bug-issues.md` | accept; note on the epic |
| F15 | The weekly job is shown working for real: the scheduled run of 2026-12-07 opened PR #3, and the dispatch of 2026-12-01 opened PR #2, which was merged. R5's acceptance dry run hit the real v4.120.0, not a faked release. The fakes are in `test_pin_roll.py`. | `gh run 47903723802`; 4.2 plan l.125 | accept |

### Aggregate views

| # | View | Finding | Source | Disposition |
|---|---|---|---|---|
| F16 | Duplication | The same problem is solved more than once across 4.1, 4.2, 4.6 and 4.7. | <ul><li>X.Y.Z parsing: `vkey` ×3 (`pin_roll.py:140`, `release.py:101`, `mine_failure_modes.py:154`) plus `rpcn_check._version_key`</li><li>The runner seam ×2 (`pin_roll.py:90`, `mine_failure_modes.py:135`)</li><li>The SKILL.md metadata rewrite ×2 (`gen_refs.py:164`, `release.py:128`, "copied from gen_refs")</li><li>Three regexes over rpcn_check's constant lines</li><li>`plugin.json` read 3 ways</li><li>The pins file re-read in `mine_failure_modes.read_floor`</li><li>The argument-parser helper copied (`release.py:514`, `mine_failure_modes.py:566`)</li><li>Three GitHub-access styles, with the release list fetched twice</li></ul>4.9 touched no `tools/*.py`. | defer (story: a shared tools helper module) |
| F17 | Size growth | `validate_skills.py` grew from 400 to 1,063 lines and from 7 to 12 rules. By story: 4.3 +187, 4.4 +130, 4.8 +91, 4.10 +288. No function dominates; the largest is 64 lines. It now mixes skill-folder checks with repo-wide checks. `pin_roll.run` is 149 lines. Test files are flat: 123 tests, one class per rule. | ev-all.json; agent read | accept; watch. Splitting out the repo-wide rules is a candidate in F16's story |
| F18 | Pattern divergence | `pin_roll.py` has no `--root` and no exit 2, unlike `sync_shared`, `gen_refs` and the validator. The new tool tests import the module and inject seams, while the older suites call the tools as subprocesses. | `pin_roll.py:425–434`; `test_pin_roll.py` | defer, with F16 |
| F19 | Architecture delta | New imports: gen_refs → fetch_rpcn, sync_shared; pin_roll → fetch_rpcn, gen_refs; release → eval_record, sync_shared, validate_skills, pin_roll. release imports pin_roll only for the runner. No cycles, and no tool imports skill code. The coupling is textual instead: three tools rewrite or read SKILL.md and rpcn_check.py with their own regexes. | agent read | defer, with F16 |

### Process

| # | Finding | Source | Disposition | Prevent the next one |
|---|---|---|---|---|
| F20 | **Every review in the epic was quick-lens only**, the closing story included: 59 findings, none high. F1 and F2 sit on boundaries between tickets, and only this retro found them. This repeats epic 8's F10, whose lesson the user did not adopt. | each plan's `lenses_ran`; epic 8 retro, F10 | lesson proposed again | A thorough review of the whole epic diff before the closing story's record |
| F21 | **The shared record took three attempts** (about $259). Attempt 1 failed on F3's regression. Attempt 2 failed on a brittle substring check in the test project (run 2 put `acme_queue` in backticks). Before attempt 3, a check change in the test project was committed without running that project's own tests. It stopped at the free runner-test step, so nothing was spent. | the two `.failed-*` records; test-project commits `0527177`, `829d25c` | accept, noted | Run the test project's tests before a record. A new `reply_contains` uses words that survive formatting, not exact phrases |
| F22 | Work with no ticket landed inside the ranges: `rpcn_check links` (with its own plan), the host temp folder (with its own plan), the `f957fb5` fix (no plan) and the AD-16/epic 9 planning. Each passed through a record, so it's traceable. | commits listed in Epic summary | accept | — |

## Behavior verification

Run on 2026-12-10 against `6dc3316`, with no paid session:

- `tools/gen_refs.py --check`, `tools/sync_shared.py --check` and `tools/validate_skills.py` all exit 0 with no errors.
- `tools/pin_roll.py --dry-run` found **v4.122.0**, newer than the newest pin 4.120.0, and printed the plan: the files it would change and the maintainer's checklist (the eval record, the `SOURCES.md` re-proof and the tested-pin wording). Nothing was fetched or written.
- The scheduled run on 2026-12-07 (`gh run 47903723802`) proposed 4.120.0 → 4.121.0 as PR #3 on `pin-roll/v4.121.0`. That shows R5 and the first Done-when line working for real, without a hand trigger.
- `rpcn_check binary` on 4.120.0 reports `refs_version` 4.120.0, so the R4 warning does not fire there. The warning scenarios are in the passing records.
- SKILL.md sizes: rpcn-author 4,781, rpcn-design 4,785, rpcn-test 4,797. All are within the 4,803 cap, and rpcn-test has 6 characters of room.
- Not exercised: `release.py tag` on this repository, since no release is due, and a live `mine_failure_modes.py` run against GitHub.

## Previous-retro follow-through

The previous retro is epic 8's, `epic-existing-pipelines-retrospective.md` (2026-11-28, accepted-with-open-items). Its opening "State:" line still says Phases 4 and 5 did not run, though its frontmatter, Action items and verdict are filled in.

| Item (owner) | Landed? | Evidence |
|---|---|---|
| 1. Add `change@1` and rpcn-author's change proposals to AD-6 (Architect, with the user) | **Not landed** | AD-6's table (architecture spine, "Files and writers") has no `change@1` row and no change-proposal file, and `change@1` appears nowhere in the spine |
| F1/F4: the "files a pipeline loads" rule names the extension | Partly | `describe.md:4,27` and `change.md:34–35` now name `.yml` and `.resources.yml`. No shared definition exists, and the commit wasn't traced |
| F10 lesson: a thorough review on an epic's closing story (not adopted) | Not adopted again | 4.9 ran `quick` (its plan's `lenses_ran`); see F20 |
| F12 lesson: the test project's HEAD in each eval record (not adopted) | Not landed | `2026-12-10-225780bfae69.json` keys: `git_head` (this repo) only |
| F8: watch `change.md`'s growth | Watched: stable | 200 → 202 lines over the epic |
| F2, F3, F5, F6, F9, F11, F13 (deferred untracked or accepted) | Nothing to land | They had no ticket and no owner |

## Action items

Each item was re-checked against its source before routing. None was applied here.

The user's decisions (2026-12-10):
- **A1** is the next story, before the roll.
- **A2:** close PR #3 and roll **4.122.0** from the current `main`, after A1.
- **A3:** gitignore `*.failed-*.json`, and keep the two files locally.
- **A6 and A7** are adopted for the next epic: a thorough review of the whole epic diff, a scenario for every condition a size cut removes, and the test project's tests before any record.
- **A4 and A5** stay proposed: A4 goes to the architect with the user, and A5 to the PO.

| # | Action | Owner | Kind | Source |
|---|---|---|---|---|
| A1 | **Before the next pin roll:** add `tools/shared/facts/` to the pin-roll job's checklist and its "lines naming" list. Add a validator check that each fact's "Applies to" upper end equals the index pin, so a roll that hasn't re-proved the facts fails CI. Also check that a `binary test:` Proof names a test that exists. | Dev (`bmad-build`), one story | remediation | F1, F4 |
| A2 | Make the pin roll target **4.122.0**, not 4.121.0: close PR #3 (4.121.0) and its branch, then let the job (or a dispatch) propose 4.122.0 from the current `main`. Do A1 first, or in the same roll. | Maintainer (user) | operational | F8 |
| A3 | Decide the two untracked failed records: commit them as evidence, delete them, or gitignore `*.failed-*.json`. As things stand, they block `release.py tag`. | User | decision | F6, F21 |
| A4 | Reconcile AD-12's Stamp rule with the as-built: the release commit stamps `plugin-version`, and gen_refs owns `rpcn-refs-version` and `REFS_VERSION`. Add epic 8's carried-over item (AD-6 and `change@1`) at the same time. | Architect (`bmad-agent-architect`), with the user | spec reconciliation (proposed) | F11; previous retro item 1 |
| A5 | Backlog story: the deprecated scan matches category and name together (F2), with the pin-roll lifecycle fixes (F7, F8, F9) and a shared tools helper for the duplicated parsing and runner code (F16, F18, F19). | PO (`bmad-agent-po`) | remediation, deferred | F2, F7–F9, F16–F19 |
| A6 | Process lesson: run a thorough review over the whole epic diff before the closing story's record (proposed again). | User | process lesson | F20 |
| A7 | Process lesson: a SKILL.md cut made to fit the cap names the condition it removes, and the plan adds or names a scenario that covers it. Run the test project's tests before any record. | User | process lesson | F3, F21 |

The rest are deferred untracked or accepted: F5, F9 and F10 are deferred with A5. F12 is deferred (the #4663 proof form and a `SOURCES.md` check). F13–F15, F17 and F22 are accepted.

## Decision records

The test was applied to the decisions in the ten plans' frozen blocks and notes. **No decision passes on its own:**
- The scan matching only code spans, fenced code and YAML keys is the epic's Notes, 2026-11-28.
- Records from the maintainer for the pin-roll pull request: epic Notes, 2026-11-28.
- Source reading only for outside services: AD-15 and R8.
- The index only for checks: epic Notes and AD-11.
- gen_refs owning `rpcn-refs-version` (4.4's plan) is hard to reverse and surprising, but it belongs in AD-12 (A4), not in a separate record.

No ADR file was written.

## Acceptance verdict

**Machine verdict: accepted-with-open-items. Criteria: declared** (the epic's Requirements R1–R8 and Done when). All 10 tickets are finished, so `pending_tickets` is empty. 4.8, 4.10 and 4.9 are at `built`.

| Criterion | Met? | Evidence |
|---|---|---|
| R1 index, byte-identical, drift check | yes | `test_gen_refs.py:183,192,244`; `ci.yml:48–49`; `gen_refs --check` exit 0 |
| R2 deprecated scan | yes, with F2 open | `validate_skills.py:361`; `test_validate_skills.py:576–581, 1131` |
| R3 stamps | yes | `check_stamps`, `check_rpcn_check`; CI green |
| R4 newer-binary warning | yes | SKILL.md lines; `*__newer_binary` scenarios in two passing records |
| R5 weekly job, never merges | yes | `pin-roll.yml:15`; scheduled run and PR #3; no merge call in `pin_roll.py` |
| R6 release stamp and tag | yes, reinterpreted (F11) | `test_release.py:277`; only `plugin-version` stamped |
| R7 failure modes, shape and SOURCES rows | yes | `check_failure_modes`; `SOURCES.md:36–37` |
| R8 facts shape, location, source-reading proofs | yes, with "every SOURCES row passes" unchecked (F12) | `check_facts`, `check_facts_files`, `check_fact_proof` |
| Done when: regenerated within a week; removed component blocked | yes; blocking relies on the maintainer's push (F7) | PR #2 and PR #3 |
| Done when: warning, validator gate, failure modes per skill | yes | as for R4, R3 and R7 |

The open items are F1 and F4 (A1), F8 (A2), F6 (A3), F11 (A4) and the deferred A5. None is a blocking defect in what the epic shipped. F1 becomes one at the next pin roll, which is why A1 comes before A2.

**Human decision (user, 2026-12-10): accepted-with-open-items.** Epic 4 closes through Sofia (`bmad-agent-po`), and A1 is tracked as the next story, before the pin roll.

## Open questions

- Answered: the verdict does not wait on A1, and epic 4 closes.
- Where A1 lives: a standalone fix, or a story in epic 9, which extends the pin-roll job for the source index. Sofia's call, with the user.
- Is the #4663 hand proof (F12) acceptable as a third proof form for failure modes, or should R8 and AD-15 say how a broker-only failure mode is proved?
