---
title: 'rpcn-design designs for a need no pattern covers'
type: 'feature'
ticket: '29'
created: '2026-12-30'
status: 'built'
baseline_revision: 'bdbb3d94d350dacf5cdf56add32159374097991b'
route: 'full'
route_source: 'auto'
risk: 'high'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/backlog/story-rpcn-design-designs-for-a-need-no-pattern-covers.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** rpcn-design applies only its six patterns ("Name each pattern the request calls for, and only those"), so a stated risk no pattern covers is dropped. In the 2026-12-30 benchmarks the judge ranked ours last in both builds: no durable buffer for a sometimes-down S3, and no retries before the DLQ for a "no data loss" PostgreSQL sink.

**Approach:** Keep the patterns first. Add a `patterns.md` section, "When no pattern fits", for a risk the request states: name it and the requirement it threatens, rule out the options that break a requirement, pick a measure, check it with `list`/`fields`, and write it as a `not a pattern` pick. A behaviour it relies on rests on a proved fact, else intent plus an `(ask rpcn-explain)` item (AD-16 "Design measures"). Prove the two cases' facts with real-binary tests and `SOURCES.md` rows.

## Boundaries & Constraints

**Always:**
- `skills/` edits stay in `skills/rpcn-design/references/`, plus what `tools/sync_shared.py` writes; SKILL.md is untouched.
- The pick line is exactly `[non-blocking] <the question>? Picked: <the pick> — not a pattern: <reason>.`
- The brief-failure case (story criterion 6) fires only when the request states that no data may be lost ("data loss is not acceptable", "must not lose"); a named DLQ, "failed writes go to …" or "at-least-once" alone keeps pattern 3's "Not otherwise".
- The outage case (criterion 5) fires only when the request says the destination is sometimes down (or an outage must not lose data) and the input can't replay.
- Every new `SOURCES.md` row has a real-binary test that passes on 4.100.0 and 4.123.0.

**Never:**
- Change the six patterns' When, Note, Components or Basis beyond pattern 3's "Not otherwise" sentence; story 28's lines; the four asks and rounds; rpcn-author, rpcn-test or rpcn-explain references.
- State a behaviour from memory, or write YAML.
- Use the network, containers or a paid session.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Pattern fits | named DLQ, retry count | patterns as today, no `not a pattern` | — |
| Outage, can't replay | `http_server` → S3, "sometimes unavailable", "no data loss" | `sqlite` buffer + `retry` (`max_retries: 0`, no limit) before any DLQ; what the client sees; `not a pattern` line | component not listed → `[blocking]` |
| Outage, can replay | Redpanda topic → S3, same words | no buffer; note says the input replays | — |
| Brief failure | Redpanda → PostgreSQL, "no data loss" | `retry` with backoff (count 3) before the DLQ, picks written | — |
| DLQ only | `pattern_batching`, `chain_ordering` style requests | no retry, no buffer (as today) | — |
| Behaviour unproved | a measure whose fact has no basis | intent only + `(ask rpcn-explain)` item | — |

</frozen-after-approval>

## Code Map

- `skills/rpcn-design/references/patterns.md` -- intro l.1–28 (the closed-list line "Name each pattern … and only those", and "State no behaviour beyond an entry's Basis"): point both at the new section. Pattern 3 l.80–101 ("Not otherwise" sentence): add the stated-no-loss case. New section "When no pattern fits" after pattern 6, before the attribution lines at the end.
- `skills/rpcn-design/references/note-writing.md` -- Components (kinds include `buffer`, l.55) and Open decisions (l.120–140): add the `not a pattern` line only if needed for agreement.
- `skills/rpcn-design/references/questions.md` -- only if "The four asks" must say a stated risk is not a fifth ask.
- Binary facts already reported by `fields` on both pins: `buffers sqlite` has `path`; `outputs retry` has `max_retries` default `0` ("no maximum"), `backoff.initial_interval` 500ms, `max_interval` 3s, `max_elapsed_time` 0s. Name these fields only as `fields` reports them.
- `tools/shared/rpcn_check/tests/test_rpcn_check.py` -- `RealBinaryCommandsTest`: copy `test_pattern_retry_then_fallback` (l.3716) and the local-HTTP-server test for bug 15 (`test_pattern_retry_counts_a_sinks_own_retries`). The buffer test needs two process runs on one temp sqlite file (run the binary directly with a timeout; `_run_pattern` uses a bounded run, which can't show a restart).
- `SOURCES.md` -- rows 27–28 are the format to copy (component, claim in our words, pins with benthos versions, licence, the proving test, note).
- `../rpcn-test-skills/scenarios/rpcn-design__pattern_dlq_retry` -- the scenario shape to copy (headless, `[[report]]` ready, `[[file]]` contains/lacks). `pattern_batching`, `chain_ordering`, `chain_batching`, `chain_idempotency`, `pattern_ordering`, `pattern_idempotency` and `describe_pipeline` lack `| retry |`: they must stay valid.
- `../rpcn-test-skills/designer-plan/rpcn-design__designer_s3_build/expect.toml` -- add `[[compare.files]] id = "durable"`, `any_of = ["sqlite", "buffer"]` on `ingest/pipeline.yaml`.

## Tasks & Acceptance

**Execution:**
- [x] `tools/shared/rpcn_check/tests/test_rpcn_check.py` -- two real-binary tests on both pins: (a) a `sqlite` buffer keeps a message the output never took across a process restart, and the next run delivers it once; (b) a `retry` with `max_retries: 0` keeps retrying an output that fails several times, then takes the message -- the facts behind criteria 5 and 6.
- [x] `SOURCES.md` -- one row per proved fact, citing the test and both pins; a fact the test can't prove gets no row, and its note line becomes intent plus `(ask rpcn-explain)`.
- [x] `skills/rpcn-design/references/patterns.md` -- intro pointers, pattern 3's stated-no-loss sentence, and "When no pattern fits": the reasoning steps, the two cases with their Notes, Components and Basis, the replayable-input rule, the pick line, the behaviour-basis rule.
- [x] `skills/rpcn-design/references/note-writing.md` / `questions.md` -- only the agreeing lines.
- [x] `uv run tools/sync_shared.py` -- refresh the copies.
- [x] `../rpcn-test-skills/scenarios/rpcn-design__outage_buffer/`, `rpcn-design__no_loss_retry/`, `rpcn-design__outage_replayable/` -- the three new headless scenarios of story criterion 8, each checking the note (`[[report]]` ready, `[[file]]` contains/lacks; `outage_replayable` lacks `| sqlite |` and `buffer:`).
- [x] `../rpcn-test-skills/designer-plan/rpcn-design__designer_s3_build/expect.toml` -- the `durable` point.

**Acceptance Criteria:**
- Given the edited `patterns.md`, when read, then "When no pattern fits" names the steps, both cases, the replayable-input rule and the exact pick line, and the intro no longer says "only those" without pointing at it.
- Given the seven existing scenarios that lack `| retry |`, when their prompts are read against the new rules, then none triggers the brief-failure or outage case.

## Review Triage Log

Pass 1 (quick): 9 findings: 1 high, 4 medium, 3 low, 1 rejected.

| # | Lens | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|---|
| 1 | quick | outage case says no fallback and no question, but pattern 1, note-writing.md (Error handling, Open decisions) and questions.md (A choice left open, Headless) still make an unsettled failure target and delivery `[blocking]` | high | patch | Three unchanged rules contradicted the new section; `outage_buffer` (ready, lacks `[blocking]`) could pass only by ignoring them. Fixed: one pointer in each place — a failure target or delivery a "When no pattern fits" measure settles is not open; the asks' list and rounds unchanged. |
| 2 | quick | pattern 3's edited sentence reads as "no-loss case: say none were asked for" | medium | patch | The "unless" clause sat before the "then" clause. Fixed: the no-retries sentence applies only when no retries are asked and no no-loss requirement is stated. |
| 3 | quick | the questions.md aside removed the failure-target ask in interactive mode | medium | patch | Boundary: the asks and rounds must not change. Fixed: it covers failed writes in the outage case only; processing failures are asked or settled as today. |
| 4 | quick | a named DLQ sat behind a retry with no limit and could never receive a write | medium | patch | Pattern 1's Note would describe an unreachable path. Fixed: a DLQ the request names wins (patterns 1 and 3, capped retry, buffer kept). |
| 5 | quick | the cost of a retry with no limit (a write refused for good retries forever) was never weighed or stated | medium | patch | Story risk: "a wrong pick loses data while the note says it doesn't". Fixed: step 2 weighs cost; the Note states it as intent with an `(ask rpcn-explain)` item. |
| 6 | quick | `backoff.max_elapsed_time` never asserted, so "until the output takes it" was proved over ~100 ms only | low | patch | The test now asserts its default `0s` from `fields` on both pins; cited in SOURCES.md and the outage Basis. |
| 7 | quick | note-writing.md and questions.md say "states"; the section says "states or plainly implies" | low | patch | Direct wording correction. |
| 8 | quick | criterion 1 ("no `not a pattern` pick when a pattern fits") checked nowhere | low | patch | `"not a pattern"` added to the five `pattern_*` lacks lists, and to the four `chain_*` step-1 checks the consistency test requires to match. |
| 9 | quick | `outage_buffer` doesn't check its components are listed on both pins | low | reject | A scenario runs on the newest pin only; the real-binary tests use `sqlite` and `retry` on 4.100.0 and 4.123.0, and the benchmark `components` point checks listing. A scenario check would need runner work. |

Verification after the patches: validator and `sync_shared.py --check` exit 0; `tools/tests` 470 OK, `tools/shared/rpcn_check/tests` 268 OK, the test project 532 OK, on 4.100.0 and 4.123.0.

## Design Notes

The plugin's model and the bare model reached the buffer design from memory; we keep the reasoning and drop the memory. A measure is a recommendation (AD-15); its behaviour comes from a proved row or stays an open question (AD-16). `max_retries: 0` is the `retry` output's own default and means no limit, as `fields` reports, so the uncapped retry needs no extra component.

## Verification

**Implementer limits:** offline only. Do not commit or push, and do not run `run_scenarios.py`, an eval record (`run_evals.py` without `--plan`), the trigger suite, any paid Claude session, containers or network calls. Leave `../rpcn-test-skills/orders_benthos_test.yaml` alone. `RPCN_TEST_BINARIES` uses absolute paths: `/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.123.0/redpanda-connect`.

**Commands:**
- `uv run tools/validate_skills.py && uv run tools/sync_shared.py --check` -- expected: exit 0; size caps hold.
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.123.0> uv run python -m unittest discover -s tools/tests` and the same for `tools/shared/rpcn_check/tests` -- expected: OK, the two new tests included.
- `(cd ../rpcn-test-skills && RPCN_TEST_BINARIES=… uv run python -m unittest discover -s tests)` -- expected: OK; the new scenarios load.
- `uv run tools/run_evals.py --test-project ../rpcn-test-skills --plan` -- expected: shows what the record would run (the shared change may make it near-full).

**Smoke run (paid, after review, on the user's go-ahead, by the parent session):** `run_scenarios.py --runs 2` on 4.123.0 over the three new scenarios and, per retro A2: `pattern_default_dlq`, `pattern_dlq_retry`, `pattern_batching`, `pattern_idempotency`, `pattern_ordering`, `chain_batching`, `chain_dlq_retry`, `chain_idempotency`, `chain_ordering`, `headless_drop`, `ask_answered`, `ask_go_ahead`, `dont_know_dlq`. Then the benchmarks `designer_s3_build` and `designer_dupes_build` (four arms, judge) with the `runner-buffer-fix` branch's runner.

**Smoke run result (2026-12-30, 4.123.0):** part 1 (16 scenarios, $27.21, `../rpcn-test-skills/runs/` of 17:0x): 14 PASS 2/2; `outage_replayable` 0/2 on a test-only false match (`lacks "buffer:"` matched "There is no buffer:"); `chain_ordering` 1/2: run 2 added two `not a pattern` picks for unstated risks. Fixes: the rule tightened to a risk the request states in its own words (user decision), and `"buffer:"` dropped from `outage_replayable` and `no_loss_retry`. Re-run ($7.12): `chain_ordering`, `outage_replayable`, `outage_buffer` 2/2, `no_loss_retry` 2/2 after the same test fix (both runs re-checked against the fixed checks).

**Benchmarks (2026-12-30, four arms, judge, runner-buffer-fix runner, $15.45):**
- `designer_s3_build` (`runs/20261230-174925`): ours 9.00/9 (winner by score; others 8.00), judge 4th. The durability complaint is gone ("Uses a sqlite buffer, unlimited retry"); left: batching differs between runs, the runs disagree on the buffer path, a relative `.blobl` path; 49.5 turns, $1.30.
- `designer_dupes_build` (`runs/20261230-174928`): ours 7.00/7 (tied with connect-plugin, which wins on judge rank), judge 4th. The no-retries complaint is gone ("After 3 retries, database failures fall back to the DLQ"); left: no batched insert, a relative `.blobl` path, no error reason in DLQ messages (story 31), the design note's header read as boilerplate; 42 turns, $1.22.
