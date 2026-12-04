---
title: 'Curated failure-mode entries ship in every skill'
type: 'feature'
ticket: '8'
created: '2026-12-04'
status: 'built'
baseline_revision: '037e953af7dd37e44ccdfca555ba3838d6d51f63'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync.md'
  - '{project-root}/SOURCES.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** No skill has `references/failure-modes.md`, and the validator doesn't check one (R7, AD-11). Story 4.7's miner gave candidates. On 4.100.0 and 4.120.0, #3015 uses a deprecated component, and #2857, #2272, #2563, #1860, #1791, #2016 and #1356 don't reproduce, so they can't ship (AD-15: the binary decides).

**Approach:** Two entries that hold on the pins (decision, user, 2026-12-04):
- **rpcn-design**, [#4663](https://github.com/redpanda-data/connect/issues/4663), `Fixed in: 4.104.0`: with `unordered_processing.enabled: true`, the `redpanda` input reports consumer lag as `kafka_lag`, not `redpanda_lag`, so lag dashboards and alerts go quiet. Proved by hand with a local Redpanda (user's choice): on 4.100.0, `true` gives `kafka_lag` and `false` gives `redpanda_lag`; 4.115.0 and 4.120.0 give `redpanda_lag` both ways.
- **rpcn-author and rpcn-test, shared**, [#2293](https://github.com/redpanda-data/connect/issues/2293), `Fixed in: open` (intended behaviour, a maintainer says): in a `branch`'s `result_map`, `@<key>` reads the message as it was *before* the branch, so a key the branch set comes back `null`, while `metadata("<key>")` reads the branch's result. Proved by a real-binary CI test.

Each skill points to its file from the reference where the failure shows up. The validator checks the entry shape and that every skill has an entry. Each fact has a `SOURCES.md` row. The eval record is shared with story 4.9 and is not run here.

## Boundaries & Constraints

**Always:**
- **Entry shape (AD-11):** each entry is a `## <short title>` section followed by exactly these five bullets, in order:
  - `- **Symptom:**`
  - `- **Cause:**`
  - `- **Fix:**`
  - `- **Source:**` followed by `https://github.com/redpanda-data/connect/issues/<n>`
  - `- **Fixed in:**` followed by `X.Y.Z` or `open`
  
  Text is in our own words. A file starts with a `# Failure modes` heading and one sentence saying what it holds.
- **#2293 lives once** (AD-15, a fact two skills use): `tools/shared/failure-modes/author-test.md` is copied by `sync_shared` to `references/failure-modes.md` in rpcn-author and rpcn-test, through each one's `shared.txt`. rpcn-design's file is its own.
- **The #4663 entry** says which versions have it (4.100.0 up to the fix), what to watch for (a lag alert on `redpanda_lag` that stops reporting), and the Fix: alert on both names, or run 4.104.0 or later. It restates no field or default.
- **Pointers**, one line each, naming `failure-modes.md`:
  - `skills/rpcn-design/references/patterns.md` pattern 6 (Ordering), where unordered processing is weighed;
  - `skills/rpcn-author/references/pipeline-files.md`, where it writes a `branch`;
  - `skills/rpcn-test/references/dry-run.md`, where a value that comes out `null` after a `branch` is diagnosed.
  
  No SKILL.md changes: rpcn-design has 10 characters of room and rpcn-test 8. The validator's "never named in SKILL.md" warning is accepted.
- **Validator rule `failure-modes`:** every skill has `references/failure-modes.md` with at least one entry, and every entry has the shape above. A failure names the skill, the entry title and the missing or bad bullet.
- **SOURCES.md:**
  - The #2293 row's Proof names the new real-binary test, run on both pins.
  - The #4663 row's Proof is by hand: a Redpanda container (`mirror.gcr.io/redpandadata/redpanda`, v26.3.1, 2026-12-04), 5 messages, and `/metrics` read with `unordered_processing` on and off on 4.100.0, 4.115.0 and 4.120.0, with the results. No CI test, the same as the `lint-errors.md` row.
  - Pin and Licence as for the other rows. The `redpanda` input is in `redpanda-data/connect`, under the Redpanda Community License, so it informs the fact and no text is copied.

**Never:**
- Ship an entry whose claim wasn't reproduced on 4.100.0 and 4.120.0. Name a deprecated component in a code span or YAML key. Change any SKILL.md over its cap.
- The implementation agent never commits or pushes, and never runs `tools/run_evals.py`, the trigger suite or any paid session. It doesn't start containers. The #4663 proof above is the record.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Shape ok | The three skills as shipped | Validator passes (warnings allowed) | Exit 0 |
| No file / no entry | A skill without `failure-modes.md`, or with only the heading | `failure-modes` error naming the skill | Exit 1 |
| Bad entry | A bullet missing or out of order, a Source that isn't a connect issue URL, `Fixed in: soon` | Error naming the skill, the entry and the bullet | Exit 1 |
| Shared copy | `author-test.md` edited without a sync | `sync_shared --check` reports `differs` | Exit 1 |
| #2293 fact | A real-binary run of a `branch` whose processors set `meta status`, and whose `result_map` copies `@status` and `metadata("status")` | `@` gives `null`, `metadata()` gives the value, on every `RPCN_TEST_BINARIES` pin | Test fails otherwise |

</frozen-after-approval>

## Code Map

- `tools/validate_skills.py`: a `check_failure_modes(r, skill_dir)` next to `check_file_refs` (541), called where the other per-skill checks run. Add the rule to the docstring's rule list (7–55). Reuse `headings` (415).
- `tools/tests/test_validate_skills.py`: one test per matrix row 1–3, in its existing temp-skill style.
- `tools/shared/rpcn_check/tests/test_rpcn_check.py`, `RealBinaryCommandsTest`: add `test_failure_mode_result_map_at_reads_the_message_before_the_branch`, in the style of `test_pattern_*`. The checked config is a `generate` input (count 1), then a `branch` with `mutation: 'meta status = "404"'` and `result_map` lines `meta via_at = @status` and `meta via_fn = metadata("status")`, then a mapping that copies both into the payload. On both pins this prints `{"via_at":null,"via_fn":"404"}`.
- `tools/shared/failure-modes/author-test.md` (new), and the two `shared.txt` manifests (one line each).
- `skills/rpcn-design/references/failure-modes.md` (new). The pointer anchors are `patterns.md` "## 6. Ordering" (140), `pipeline-files.md` (53), and `dry-run.md` (31).
- `SOURCES.md`: two rows, in the shape of the `patterns.md` rows.
- Sizes today: rpcn-author 4,760, rpcn-design 4,793, rpcn-test 4,795.
- CI's "Eval record matches the skills" step fails until the shared 4.8 and 4.9 record exists, so this commit stays local until then (as 4.4 did).

## Tasks & Acceptance

**Execution:**
- [x] `tools/shared/failure-modes/author-test.md`, the manifests, and `skills/rpcn-design/references/failure-modes.md`: the entries. Then run `uv run tools/sync_shared.py`.
- [x] The three references: the pointers.
- [x] `tools/validate_skills.py` and its tests: the `failure-modes` rule.
- [x] `tools/shared/rpcn_check/tests/test_rpcn_check.py`: the #2293 test.
- [x] `SOURCES.md`: the two rows.

**Acceptance Criteria:**
- Given the repo, when the validator runs, then it exits 0 and each skill has an entry naming its issue.
- Given all `tools/` suites, when they run on both pins, then they pass, the #2293 test included.

## Implementation Notes

- The rpcn-test pointer sits in `dry-run.md` section 5 (Propose the fix), where a wrong value's cause is diagnosed, not at line 31 (section 1, which lists what stops a dry run). The frozen Boundaries name the place by purpose, and line 31 doesn't fit it.
- The rpcn-author pointer is a bullet after the `branch` bullet (line 53) in `pipeline-files.md`. The rpcn-design pointer is a bullet at the end of pattern 6 in `patterns.md`.
- `check_failure_modes` has its own fence-aware section scan, `failure_mode_entries`. `headings` gives titles only, and the rule also needs each section's bullets. It runs after `check_deprecated` in `check_skill`.
- Test fixture: `make_skill` now writes a valid `references/failure-modes.md` and `BODY` names it, so the existing clean-tree tests stay warning-free. `RealRepo`'s two "no warnings" tests now allow only the accepted `failure-modes.md is never named in SKILL.md` warning.

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-12-04: 10 findings, 0 high, 1 medium, 8 low, 1 false, 0 maybe-false

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | The rpcn-test pointer sits in `dry-run.md` §5, which only handles Errors rows; #2293's `null` is silent | medium | patch | Confirmed: §5 opens "For each processor with an Errors row", and §4 never checks values against intent. Fix: a pointer in `unit-tests.md` §6, where a failed case shows the wrong value. The frozen dry-run line stays. |
| 2 | The `patterns.md` bullet is a fifth field between Note and Components | low | patch | Confirmed against the entry shape (When, Note, Components, Basis). Fix: fold it into Note. |
| 3 | The validator doesn't check the file header | low | patch | Confirmed: the shape includes `# Failure modes` and a sentence. Fix: check both, with tests. |
| 4 | Empty Symptom, Cause and Fix bullets pass | low | patch | Confirmed: only Source and Fixed in values are checked. Fix: require text. |
| 5 | A repeated label gets an "out of order" message, not "extra" | low | reject | Real but rare, and the entry still fails. |
| 6 | "Maintainers call this intended" overstates one maintainer's comment | low | patch | Confirmed against the issue (one MEMBER comment). |
| 7 | The #4663 Cause claims 4.100.0 as the start | low | patch | Confirmed: only 4.100.0 was run. Fix: "before 4.104.0 (seen on 4.100.0)", and Proof says the bound is from the fixing PR. |
| 8 | The #4663 row's Pin doesn't follow the header | low | patch | Confirmed: no benthos versions, and a container tag in Pin. |
| 9 | The `pipeline-files.md` pointer doesn't say what to do and isn't wrapped | low | patch | Confirmed. |
| 10 | AC 2 isn't shown in the diff | false | reject | Not a diff defect: the implementer's run (548 passed on both pins, the #2293 test included) and my re-run after the patches settle it. |

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.120.0/redpanda-connect uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q`: all pass.
- `uv run tools/validate_skills.py`, `uv run tools/gen_refs.py --check`, `uv run tools/sync_shared.py --check`: exit 0.
- `wc -c skills/*/SKILL.md`: unchanged.
