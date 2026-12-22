---
title: 'Component-question evals grade answers and their labels'
type: 'feature'
ticket: '8'
created: '2026-12-22'
status: 'built'
baseline_revision: 'ddfaf0750c8db850cfefcb92b476027037720450'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/initiative-rpcn-skills/tickets/epic-component-questions/epic-component-questions.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** rpcn-explain's scenarios check its answers only with plain substrings, so they can't say "this must not be recommended" or "every required label is there". The epic's answer cases (R7) aren't written yet, and the reworded question that names no component has no way to be measured without failing the record.

**Approach:**
- The test project's runner gains an `[answer]` table (`must_match`, `must_not_match`, `labels_required`) and a `gate = false` key. An ungated scenario runs and is recorded, but never decides a record's `passed`.
- `tools/run_evals.py` honours `gate`.
- Write four answer cases: dedupe on redpanda, TTL, send timing, and the reworded question (ungated).
- Then the batch D record. The reworded case's result goes into the epic's Notes.

## Boundaries & Constraints

**Always:**
- **The `[answer]` table** is graded on the session's final reply:
  - `must_match`: a list of Python regexes, matched case-insensitively. Every one must match.
  - `must_not_match`: none may match.
  - `labels_required`: a list of literal label prefixes, such as `[binary 4.` or `[curated fact redpanda-cache-sets-no-topic-config`. Each must appear.
  - The table yields one check, `answer`, whose reason names the first pattern that failed.
  - Bad regexes or empty lists are a setup error, raised when the scenario loads.
- **`gate`:** the default is `true`. With `gate = false`:
  - the runner still runs, checks and records the scenario, writing `"gate": false` on its results entry;
  - the runner's overall `passed` ignores it, and its summary line says `(not gated)`;
  - `run_evals.py` copies `gate` into the record's row, and the record's `passed` ignores rows where `gate` is false;
  - in a retry, an ungated scenario re-runs only when it is changed or new, never just because it failed.
- **Answer cases** (headless, `install = ["rpcn-explain"]`, newest pin, no Write or Edit, `no_cd`):
  1. **The `rpcn-explain__dedupe_redpanda` case** (existing) gains an `[answer]`:
     - must match "lets every repeat through" or an equivalent;
     - must not match a recommendation of `ristretto`;
     - labels `[binary 4.` and `[curated fact dedupe-redpanda-lets-repeats-through`.
  2. **`rpcn-explain__ttl_redpanda`:** "Does the Redpanda cache support TTL?"
     - must match no per-key TTL, and that the topic's retention or compaction decides how long a key stays;
     - labels `[binary 4.` plus `[curated fact redpanda-cache-reads-the-whole-partition` or `redpanda-cache-sets-no-topic-config`, at least one.
  3. **`rpcn-explain__send_timing_redpanda`:** "When does the Redpanda cache send data to the topic?"
     - must match that each write waits for the produce or acknowledgement, `acks=-1` or all in-sync replicas, and a tombstone on delete;
     - label `[curated fact redpanda-cache-writes-wait-for-the-produce`;
     - must not match "buffer" claims such as "sent later" or "batched in the background".
  4. **`rpcn-explain__reworded_kafka_cache`:** "Which Redpanda Connect cache writes to Kafka, and when do its writes reach the topic?"
     - `gate = false`;
     - must match `redpanda` and the wait-for-produce claim;
     - its result is recorded, not gated.
- **Labels in a list:** a label that may come in two forms is listed once, with a regex alternation in `must_match`, because `labels_required` is literal. Use `must_match` for "one of".
- **Offline:** the runner's unit tests and every `tools/` test stay offline.

**Never:**
- No change to `skills/` unless an answer case shows a real gap, and then only after asking the user.
- No change to how existing gated scenarios pass.
- An ungated scenario never makes a record fail, and never makes one pass that would otherwise fail.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Answer passes | all `must_match` match, no `must_not_match`, all labels present | `answer` check passes | — |
| Forbidden text | a `must_not_match` pattern matches | `answer` fails, naming the pattern | — |
| Missing label | a required label is absent | `answer` fails, naming the label | — |
| Bad regex | `must_match = ["("]` | setup error at load | — |
| Ungated fails | `gate = false` scenario fails 0/2 | runner `passed` unaffected; record row `gate: false`; record `passed` unaffected | — |
| Ungated in a retry | an ungated scenario failed before | not re-run unless changed or new | — |
| Gated still gates | a gated scenario fails | the record fails, as today | — |

</frozen-after-approval>

## Code Map

- **The runner** (`../rpcn-test-skills/run_scenarios.py`):
  - the expect keys are at about l.189-193, so add `answer` and `gate` there;
  - the per-key validation is near the `bash_lacks` validation (about l.236);
  - checks run in `run_checks` (about l.3395-3420), so add `check_answer(answer, reply)` there;
  - the run's `passed` is set at about l.1675 and l.3446, and the overall result and summary at about l.3575. That's where `gate` is honoured.
- **The runner's README:** document `[answer]` and `gate`.
- **The runner's tests:** `../rpcn-test-skills/tests/test_run_scenarios.py`. Add `AnswerTests` and `GateTests`, plus load tests for the new scenarios.
- **`tools/run_evals.py`:**
  - `summarize` (about l.536-558) builds the rows; copy `gate` from the runner's results;
  - the record's `passed` is computed at about l.1073-1074; exclude rows where `gate` is false;
  - `plan_retry` (the retry from story 13) marks scenarios as `failed`; skip ungated ones there;
  - tests go in `tools/tests/test_eval_record.py` (`FAKE_RUNNER`, `RunEvalsHarness`, `RetryTests`).
- **Facts the cases rest on:** `tools/shared/facts/caches.md`, with ids `dedupe-redpanda-lets-repeats-through`, `redpanda-cache-reads-the-whole-partition`, `redpanda-cache-sets-no-topic-config` and `redpanda-cache-writes-wait-for-the-produce`.
- **The existing scenario to model:** `../rpcn-test-skills/scenarios/rpcn-explain__dedupe_redpanda`.
- **`evals/README.md`:** a line saying a record ignores ungated rows.

## Tasks & Acceptance

**Execution:**
- [x] Runner: `[answer]` and `gate`, with the README and unit tests.
- [x] `tools/run_evals.py`: honour `gate` in `summarize`, the record's `passed`, and `plan_retry`. Add tests and the README line.
- [x] Scenarios: the `[answer]` on `dedupe_redpanda`, plus `ttl_redpanda`, `send_timing_redpanda` and `reworded_kafka_cache` (ungated), with load tests.
- [ ] After the batch D record (paid, with the user's go-ahead): write the reworded case's result (its runs passed, and what the answers said) into the epic's Notes as a dated line.

**Acceptance Criteria:**
- Given every `tools/` suite on both pins and the test project's tests, when they run, then all pass (`eval_record_check` excepted until the batch D record).
- Given `validate_skills`, `sync_shared --check` and `gen_refs --check`, when they run, then each exits 0.

## Implementation Notes

- `labels_required` is matched literally and with case; `must_match` and `must_not_match` with `re.IGNORECASE`. `[answer]` keys are each optional, but the table and every list given must be non-empty (the reworded case has only `must_match`).
- The wait-for-produce regex requires whitespace after `wait`/`block` and no `-` before it, because the fact id `redpanda-cache-writes-wait-for-the-produce` in a label would otherwise satisfy it on its own.
- The `ristretto` must_not_match patterns exclude negated forms ("Don't use `ristretto`", "Avoid `ristretto`"): real tracer replies name ristretto as a cache to avoid. All 13 recorded `dedupe_redpanda` replies in the test project's runs/ pass the new `[answer]`.
- The send-timing must_not_match is sentence-scoped: a sentence with a buffer claim and no negation word (not, no, nothing, never, n't, whether, ...) fails, so "Nothing is buffered or sent later." passes.
- The runner writes `"gate": false` only on ungated entries, and run_evals copies it only then: gated rows are unchanged.

## Plan Change Log

## Review Triage Log

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.123.0>`: run each `tools/` suite, as `.github/workflows/ci.yml` does. Expected: all pass.
- In the test project: `uv run python -m unittest discover tests`. Expected: OK.

**Manual checks:**
- With the user's go-ahead (paid): a smoke run of the 4 answer cases, then the batch D record.

## Review Triage Log

**Pass 1 (quick lens), 2026-12-22:** 9 findings: high 1, medium 2, low 5, false 1. 8 are patched and 1 rejected.

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | Grouped labels (`[curated facts a, b …]`) fail literal labels and the TTL label regex | high | patch | 30 recorded rpcn-explain stream files use the grouped form. `[curated fact <id>` now also matches it, with tests for all 4 cases. |
| 2 | The TTL "retention decides" span stops at the dot in `retention.ms` | medium | patch | A dot inside an identifier no longer ends the span. Tests cover `retention.ms` and `cleanup.policy=compact`. |
| 3 | The reworded case counts the `redpanda` output as naming the cache | medium | patch | It now requires the cache, so the code-search measurement stays honest. |
| 4 | Send timing: "writes no tombstone" passes | low | patch | Add a `must_not_match` for a negated tombstone. |
| 5 | Dedupe: negated advice with markdown or "no reason to" fails | low | patch | Use a sentence-scoped negation, as send timing does. The 13 recorded replies still pass. |
| 6 | An ungated comparison's crashed arms still fail a run or record | low | patch | Excluded on both sides. No ungated comparison exists today. |
| 7 | The `run_evals.py` docstring's row shape lacks `gate` | low | patch | Add it. |
| 8 | The README names only `*_redpanda` | low | patch | Fix the wording. |
| 9 | The reworded-result Notes line isn't written | false | reject | It's planned after the paid batch D record (the plan's last task). |
