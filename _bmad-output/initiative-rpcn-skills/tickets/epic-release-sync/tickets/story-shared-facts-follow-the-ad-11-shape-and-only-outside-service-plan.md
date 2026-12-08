---
title: 'Shared facts follow the AD-11 shape, and only outside-service facts are read from source'
type: 'refactor'
ticket: '10'
created: '2026-12-05'
status: 'built'
baseline_revision: '0793cc7565a2f71091c42605bfca6ed20dc698c6'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync.md'
  - '{project-root}/_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The 2026-12-05 cache work is uncommitted on top of the baseline. `tools/shared/caches/caches.md` mixes facts with per-skill directions, sits outside `tools/shared/facts/`, and proves in-memory caches by source reading. rpcn-design keeps a hand-written `failure-modes.md`. All of these break the amended AD-2, AD-11 and AD-15 (epic R7, R8).

**Approach:** Move the facts to `tools/shared/facts/caches.md` in the facts-only shape. Put the directions back in the skills' own references, citing fact ids. List the outside-service components. Prove the in-memory caches with real-binary tests on both pins. Move #4663 to `tools/shared/failure-modes/`. Add validator rules that keep it so.

## Boundaries & Constraints

**Always:**
- **Facts file shape (AD-11):** `# <Title>` and one sentence, then entries, each a `### <id>` (kebab-case, unique in the repo) with exactly these bullets in order:
  - `- **Claim:**`
  - `- **Applies to:**` `X.Y.Z–X.Y.Z`
  - `- **Proof:**` either `binary test: <test name>`, or `source reading of` `` `<component>` ``[, …]`: `<repo> <path>`[, …]
  - `- **Sources:**`
  
  `##` headings may group entries. A facts file names no `rpcn-` skill and restates no field default (AD-15).
- **Outside services:** `tools/shared/facts/outside-services.md` lists components that need a broker, database or cloud store, one `` - `<component>` (<category>) `` line each. The validator treats it as a list, not a facts file. It covers the caches: `redpanda`, `redis`, `memcached`, `couchbase`, `nats_kv`, `aws_dynamodb`, `mongodb`, `sql`, `aws_s3`, `gcp_cloud_storage`.
- **Claims keep today's meaning:** `dedupe` drops a message only when the cache's add reports the key exists. The cache groups are: drops repeats, drops only with a caveat, and lets every repeat through. Also: the docs' at-least-once warning, and the `redpanda` cache's compacted-topic rule. In-memory claims are proved by binary tests; the rest by source reading of components on the list.
- **Directions live in the skills:**
  - rpcn-design: `patterns.md` pattern 5, `describe.md` item 4, `note-writing.md` Components.
  - rpcn-author: `pipeline-files.md`.
  
  Each cites a fact id, as in `` (`caches.md`, `dedupe-redpanda-lets-repeats-through`) ``.
- **Failure modes (AD-11):** every skill's `references/failure-modes.md` comes from `tools/shared/failure-modes/` through its `shared.txt`.
- **`SOURCES.md`:** one row per facts file and its sources, with Proof naming the binary tests and the source-reading files. The #4663 row points at its new path.

**Never:**
- Change any SKILL.md over 4,803 characters, or any description.
- Change a claim's meaning without a test or a source line behind it.
- Commit, push, run `tools/run_evals.py`, the trigger suite, a paid session, or a container.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Repo as shipped | All files after this story | Validator exits 0. Only the accepted "never named in SKILL.md" warnings remain. | — |
| Bad facts entry | A missing, extra or reordered bullet, an `Applies to` that isn't a range, a duplicate id | A `facts` error naming the file, the id and the bullet | Exit 1 |
| Skill named | A facts file mentions `rpcn-design` | A `facts` error naming the file | Exit 1 |
| Source reading off the list | Proof `source reading of `lru`: …` | A `facts` error naming the id and `lru` | Exit 1 |
| Stray shared folder | `tools/shared/caches/` exists | A `repo` error: the folder is not one of `rpcn_check`, `formats`, `generated`, `failure-modes`, `facts` | Exit 1 |
| Hand-written failure modes | A skill's `failure-modes.md` not listed in its `shared.txt` | A `failure-modes` error naming the skill | Exit 1 |
| In-memory caches | `stdin` keys e1, e2, e1 through `dedupe` on `lru`, `ttlru`, `file` (temp dir), `multilevel` (two `memory`), `noop`, `ristretto` | The first four print 2 messages. `noop` and `ristretto` print 3 (`drop_on_err: false`, so a dropped set isn't read as a repeat), on both pins. | The test fails otherwise |

</frozen-after-approval>

## Code Map

- `tools/shared/caches/caches.md` (uncommitted): today's content. Split it into `tools/shared/facts/caches.md` (facts) and the skill directions, then delete the folder.
- `skills/rpcn-{design,author}/shared.txt` (uncommitted): `caches/caches.md references/caches.md` becomes `facts/caches.md references/caches.md`. Design adds `failure-modes/design.md references/failure-modes.md`.
- `skills/rpcn-design/references/{patterns.md (pattern 5, ~line 125), describe.md (item 4, ~line 124), note-writing.md (Components, ~line 49)}` and `skills/rpcn-author/references/pipeline-files.md` (Resources file): today's pointers. Add fact ids, and absorb the "What to write" directions from `caches.md`.
- `skills/rpcn-design/references/failure-modes.md`: becomes `tools/shared/failure-modes/design.md` (byte-identical), copied back by `uv run tools/sync_shared.py`.
- `tools/validate_skills.py`:
  - Add a `facts` rule beside `check_failure_modes` (619; reuse `failure_mode_entries` 592's fence-aware scan).
  - Repo-level checks (the shared folder set, the facts files) go next to `check_rpcn_check` (293) in `run` (720), into `repo`.
  - Extend `check_failure_modes` with the `shared.txt` source check.
  - Update the docstring rule list (7–60).
- `tools/tests/test_validate_skills.py`: add one test per matrix row 2–6, in the temp-repo style. `RealRepo` (889) keeps passing.
- `tools/shared/rpcn_check/tests/test_rpcn_check.py`, `RealBinaryCommandsTest`: add `test_fact_dedupe_cache_<name>` tests beside `test_pattern_dedupe_drops_a_seen_key` (3261), using `_run_pattern` (3079).
- `SOURCES.md`:
  - Rows 31–32 (caches) are rewritten for `tools/shared/facts/caches.md`, splitting the Proof into binary tests and source reading.
  - Rows 29–30 (memory `dedupe`) stay.
  - Row 35 (#4663) gets its new path.
- Sizes today: rpcn-author 4,793 characters, rpcn-design 4,793, rpcn-test 4,795. No SKILL.md change is planned.

## Tasks & Acceptance

**Execution:**
- [x] `tools/shared/facts/caches.md`, `tools/shared/facts/outside-services.md`: write the facts and the list, then delete `tools/shared/caches/`.
- [x] `tools/shared/failure-modes/design.md` and both `shared.txt` files: move the #4663 entry, update the manifests, then run `uv run tools/sync_shared.py`.
- [x] The four skill references: add the directions and fact-id pointers.
- [x] `tools/shared/rpcn_check/tests/test_rpcn_check.py`: add the six cache tests.
- [x] `tools/validate_skills.py` and its tests: add the `facts` rule, the shared-folder check and the failure-modes source check.
- [x] `SOURCES.md`: update the rows.

**Acceptance Criteria:**
- Given the repo, when the validator runs, then it exits 0, and each fact id the skill references cite exists in a facts file.
- Given all `tools/` suites on both pins, when they run, then they pass, including the six cache tests.

## Implementation Notes

- `tools/shared/facts/caches.md` holds 17 entries in four `##` groups. The `dedupe` mechanism (add reports a held key) is folded into each cache's Claim, with `benthos internal/impl/pure/processor_dedupe.go` in each source-reading Proof, as in the Design Notes example. `drop_on_err` is named but its default is not restated (AD-15).
- Narrowed claims, each to what its test proves: `memory` no longer claims "keys don't outlast a restart", `file` no longer claims "one file per key", and `multilevel` claims only "over two `memory` caches" (the old "when any level holds the key, or its last level drops repeats" was read from source, and `multilevel` is not an outside service).
- The `rpk topic create` command and the "say it in the reply / write it as an open decision" directions moved into the skills (`pipeline-files.md`, `patterns.md`).
- Deviation: `sql` is a stable cache but a deprecated output and processor, so the deprecated scan flagged `` `sql` `` in the copied facts file. The scan now skips `- **Proof:**` lines (the facts rule checks the components they name), and the `sql` Claim writes the name without backticks, as the old file did. Tested by `FactsRule.test_proof_line_is_not_a_deprecated_use`.
- The `shared-folders` and `facts` failures go in the validator's `repo` list with those rule names. The `failure-modes` source check needs a `failure-modes/<file>.md references/failure-modes.md` line in the skill's `shared.txt`.
- A check that each `binary test:` name is defined in `tools/**/test_*.py` was tried and dropped: `test_release.py` validates a partial copy of the repo without the test files.
- Fact-id citations are checked by `RealRepo.test_every_cited_fact_id_exists`, not by a validator rule.

## Plan Change Log

## Review Triage Log

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | `ristretto`/`noop` Claims say "even with `drop_on_err` off" | medium | patch | Tests run only with `drop_on_err: false`; ristretto's add can fail on a dropped set, which the default turns into a drop. Narrowed to "With `drop_on_err: false`, …". |
| 2 | `dedupe-cache-error-follows-drop-on-err` and `dedupe-outlasting-cache-breaks-at-least-once` proved by source reading padded with all ten caches | medium | patch | Facts about `dedupe` itself, not an outside service (AD-15). Now proved by `test_fact_dedupe_cache_error_follows_drop_on_err` (a `file` cache on a regular file) and `test_fact_dedupe_description_warns_at_least_once`; Claims narrowed to what the tests show. |
| 3 | Deprecated scan skips every `- **Proof:**` line in every file | medium | patch | Skip now applies only to references the skill's shared.txt copies from `facts/`; test shows a hand-written reference's Proof line is flagged. |
| 4 | A facts-shaped file outside `facts/` (allowed folder, `facts/` subfolder, hand-written reference) passes | medium | patch | AD-11 requires the validator to fail it; the `facts` rule now does, one test per case. |
| 5 | Acceptance "when the validator runs … each cited fact id exists" checked only by a test | medium | patch | Citation check moved into the `facts` rule, with `FactsRule.test_broken_citation`. The part about group-heading citations ("Under \"Lets every repeat through\"") unchecked: rejected, low, fix adds complexity for an unlikely rename. |
| 6 | Pattern 5 and `pipeline-files.md` dropped the `list caches` guard, the no-entry case and window-as-intent | medium | patch | Restored in both references; no SKILL.md change. |

## Design Notes

A facts entry, for example:

```markdown
### dedupe-redpanda-lets-repeats-through
- **Claim:** A `dedupe` on a `redpanda` cache drops no repeat: the cache's add writes a record without reading the topic, so it never reports a key it holds.
- **Applies to:** 4.100.0–4.120.0
- **Proof:** source reading of `redpanda`: connect internal/impl/kafka/cache_redpanda.go, benthos internal/impl/pure/processor_dedupe.go
- **Sources:** redpanda-data/connect, redpanda-data/benthos
```

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.120.0/redpanda-connect uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q` -- expected: all pass
- `uv run tools/validate_skills.py`, `uv run tools/gen_refs.py --check`, `uv run tools/sync_shared.py --check` -- expected: exit 0
- `wc -c skills/*/SKILL.md` -- expected: unchanged
