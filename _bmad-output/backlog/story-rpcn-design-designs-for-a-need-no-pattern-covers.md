---
id: 29
type: story
title: "rpcn-design designs for a need no pattern covers"
parent: none
covers: []
after: []
assignee: ""
refined: true
hitl: false
risk: high
---

# rpcn-design designs for a need no pattern covers

## Description

rpcn-design reads a request into four fixed asks (failure target, delivery, ordering, idempotency key) and applies six patterns (DLQ for failed writes, DLQ for processing errors, retries, batching, idempotency, ordering). A need or risk the request states that fits none of them has nowhere to go, so it is dropped. The 2026-12-30 test plan showed two cases:

- **HTTP to S3** ("the destination is sometimes unavailable", "data loss is not acceptable"): ours used a `retry` with 3 attempts, then a local DLQ file or nothing. All three other arms, the bare model included, used a persistent `sqlite` buffer and retries with no cap. The judge called ours "the weakest", with "no durable buffer".
- **Kafka to PostgreSQL** ("no data loss"): pattern 3 adds retries only when the request asks, so ours sent any database error straight to the DLQ. The judge said "any Postgres blip sends good data straight to the DLQ"; skills-repo and connect-plugin retried with backoff first.

The Redpanda Connect plugin has no buffer or retry guidance at all (no recipe or text on buffers, retries or outages). Its model and the bare model reasoned from the request: name the risk and the requirement it threatens, list the options, rule out those that break a requirement, pick one, then check it on the binary (`rpk connect list buffers`, the jsonschema, `create`, lint, test).

This story keeps the patterns as the first choice and adds that approach for what they don't cover:

1. A pattern fits: use it, as today.
2. No pattern fits a need or risk the request states: reason from the request as above, and pick a measure.
3. Ground the pick before writing it: every component and field from `list` and `fields`, as for any other part.
4. Write it as a `[non-blocking]` pick that says it is not from a pattern, with its reason, so a reader can tell proved patterns from the skill's own judgement.

Verify:
- A new scenario per case: an outage-tolerant HTTP to S3 design gets a persistent buffer and an uncapped retry; a "no data loss" database sink gets retries with backoff before the DLQ. Each note marks the pick as not from a pattern, and every component it names is listed on 4.100.0 and 4.123.0.
- Scenarios that a pattern covers still use the pattern and carry no not-from-a-pattern pick (the existing `pattern_*` and `chain_*` scenarios).
- `designer-plan/rpcn-design__designer_s3_build` and `designer_dupes_build`, four arms with the judge: the judge's rank for ours is compared with the 2026-12-30 runs, and the durability and retry complaints are gone.
- A smoke run of the rpcn-design pattern and chain scenarios, then an eval record.

## Requirements

1. **A pattern still comes first**
   **Given** a request whose needs the six patterns cover (for example a named DLQ and a retry count)
   **When** rpcn-design writes the note
   **Then** it uses those patterns as today, and the note has no `not a pattern` pick

2. **A stated risk no pattern covers is designed for, not dropped**
   **Given** a request that states a risk to a requirement it also states, and no pattern covers it ("the destination is sometimes unavailable" with "data loss is not acceptable")
   **When** rpcn-design writes the note
   **Then** the note names the risk and the requirement in its section, picks a measure after ruling out the options that break a requirement, and writes `[non-blocking] <the question>? Picked: <the pick> — not a pattern: <reason>.` in Open decisions
   **And** a risk the request doesn't state in its own words gets no measure, even one the skill can infer, and a section a pattern covers takes no `not a pattern` pick

3. **The pick is checked on the binary**
   **Given** a measure picked under criterion 2
   **When** the note names its components and fields
   **Then** each one is listed by `list` and `fields` (Steps 3 and 4), as for any row; one that isn't is a `[blocking]` open decision, as today

4. **A behaviour the note relies on has a basis**
   **Given** a measure whose purpose rests on how a component behaves (a buffer keeps a message until the output takes it)
   **When** the note states that behaviour
   **Then** it rests on a curated fact or a `SOURCES.md` row proved on both pins; with none, the section states the intent only and Open decisions holds `[non-blocking] <the exact question>? (ask rpcn-explain) Picked: <the pick>.` (AD-16: memory is never a source)

5. **Outage case: a destination that is sometimes down, an input that can't replay**
   **Given** the request says the destination is sometimes unavailable and no data may be lost, and the input can't replay a message (`http_server`)
   **When** rpcn-design writes the note
   **Then** it picks a persistent buffer and a retry with no limit before any DLQ, and says what the sending client sees while the destination is down
   **And** an input that can replay (a Redpanda or Kafka topic) gets no buffer, and the note says why

6. **Brief-failure case: a network sink, no data loss**
   **Given** the request says no data may be lost and the sink is a network service (a database, an HTTP API, an object store, a broker)
   **When** rpcn-design writes the note
   **Then** failed writes are retried with backoff before the DLQ, the count and backoff written as picks, unless the request says failed messages go straight to the DLQ

7. **Proved facts for the two cases**
   **Given** criteria 5 and 6
   **When** their notes state a behaviour
   **Then** each one has a `SOURCES.md` row proved on 4.100.0 and 4.123.0: the persistent buffer keeps an unacknowledged message across a restart and drops it once the output takes it; a `retry` with no limit keeps retrying until the output takes the message

8. **Scenarios** (in `../rpcn-test-skills`)
   - new: a headless HTTP to S3 design with "sometimes unavailable" and "no data loss" gets the buffer, the uncapped retry and the `not a pattern` line, and every component it names is listed on both pins;
   - new: a headless Redpanda to PostgreSQL design with "no data loss" gets retries before the DLQ;
   - new: a headless design from a Redpanda topic with the same outage words gets no buffer and says why;
   - `designer-plan/rpcn-design__designer_s3_build` gains a durability point (`sqlite` or `buffer` in `pipeline.yaml`).

Verify:
- `tools/` test suites, with the new `SOURCES.md` tests, pass on both pins; the test project's tests pass; the validator's size caps hold.
- A smoke run passes the new scenarios and the existing ones that use the patterns this touches: `pattern_*`, `chain_*`, `headless_drop`, `ask_answered`, `ask_go_ahead`, `dont_know_dlq`.
- `designer_s3_build` and `designer_dupes_build` run in four arms with the judge, on the test project's `runner-buffer-fix` branch; the judge's rank for ours is compared with the 2026-12-30 runs.
- Before the record, `uv run tools/run_evals.py --plan` is shown to the user; a scoped eval record then passes.

## Constraints

- `skills/rpcn-design/references/` changes (`patterns.md`: the closed-list line and a new section "When no pattern fits"; `note-writing.md` and `questions.md` only where they must agree). SKILL.md is at its size cap and is untouched: Step 3 already reads `patterns.md` first.
- The new `SOURCES.md` rows and their tests live in `tools/shared/rpcn_check/tests/`, so the shared `rpcn_check` copies (and every skill's hash) may change.
- Agent sessions run on the newest pin; checks run on both pins.

## Boundaries

- Must not change: the six patterns' When, Note, Components and Basis, beyond pattern 3's "Not otherwise" sentence for the criterion 6 case.
- Must not change: story 28's assumption lines, and the four asks and their rounds.
- Must not change: rpcn-design never writes YAML, and never states a behaviour from memory.
- Must not change: rpcn-author's, rpcn-test's and rpcn-explain's references.

## References

- test plan — `../tmp/redpanda-connect-designer-tests.md` (local, outside the repo), "redpanda-connect-designer" test instructions
- test runs — `../rpcn-test-skills/runs/20261230-140556/` (triggers), `-140559` (vague), `-140602` (dupes_first), `-140605` (dupes_build), `-140608` (s3_build)
- skill — `skills/rpcn-design/references/patterns.md`, patterns 1–6, and `questions.md`, "The four asks"
- plugin — the Redpanda Connect repo's `redpanda-connect` Claude plugin (the `connect-plugin` arm in `../rpcn-test-skills/arms.toml`), `skills/pipeline-assistant/SKILL.md`, "Workflow"
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-15 and AD-16

## Notes

- Source: the test plan above, run on 2026-12-30 in 4 arms (ours, bare, connect-plugin, skills-repo), 3 runs each, $44.94 in all. Ours was the only arm that never wrote YAML before asking (0 of 6 first replies; bare 5 of 6). In both build scenarios the blind judge ranked ours last, and ours cost 2–3× more. Unit tests passed on 4.100.0 and 4.123.0 in every run of every arm.
- The test scenarios are `rpcn-design__designer_*` in `../rpcn-test-skills` (uncommitted when this was written).
- The test plan says to change one rule at a time and rerun all scenarios.
- Risk high: this loosens the rule that keeps notes to proved patterns, and a wrong pick loses data while the note says it doesn't. Check beyond the criteria: a test with the destination down shows messages kept and delivered after it comes back; and the benchmark `components` point shows no invented component in any not-from-a-pattern pick.
- Decision (2026-12-30, the user): stories 29 and 30 are merged into this story. Where no pattern covers a need, rpcn-design uses the approach the Redpanda Connect plugin's model showed (reason from the request, then check on the binary); the patterns stay the first choice.
- Added 2026-12-30: the Redpanda Connect plugin's recipes cover flow shapes our patterns don't (content-based routing, multicast, Kafka replication, a stateful counter, window aggregation, rate limiting, custom metrics). This story's rule handles them by reasoning; whether some become patterns later is an open question.
- Added 2026-12-30: add a durability point to `designer-plan/rpcn-design__designer_s3_build` (`any_of` `sqlite` or `buffer` in `pipeline.yaml`), so the score checks what the judge checks.
- Added 2026-12-30: the benchmark scoring fix for buffered pipelines is on the test project's branch `runner-buffer-fix`; use it for this story's benchmark runs, and merge it before the next full eval record.
- Decision (2026-12-30, approved by the user): the new step lives in `patterns.md` ("When no pattern fits"), and its intro line "Name each pattern the request calls for, and only those" points at it; SKILL.md is untouched.
- Decision (2026-12-30, approved by the user): only a risk the request states or plainly implies gets a measure (criterion 2); no extras the request doesn't call for.
- Decision (2026-12-30, the user, after the smoke run): tightened to a risk the request states in its own words; "plainly implies" is dropped. In the smoke run `chain_ordering` run 2 added two `not a pattern` picks for risks the request never stated (topic keying, the gap a DLQ'd order leaves) to a design patterns 1 and 6 cover.
- Decision (2026-12-30, approved by the user): the line is `[non-blocking] <the question>? Picked: <the pick> — not a pattern: <reason>.`
- Decision (2026-12-30, approved by the user): brief-failure retries use pattern 3's default count (3) and the `retry` output's backoff defaults; a latency limit shorter than that cuts the count, and the note says so.
- Decision (2026-12-30, approved by the user): the buffer's file path is a `[non-blocking]` pick (`${BUFFER_PATH:./<name>.buffer.db}`); disk-full behaviour and batching through the buffer are stated only if a proved fact covers them, else as `(ask rpcn-explain)` items (criterion 4).
- Decision (2026-12-30, approved by the user): AD-16 gets one clarifying line, settled with Winston before the build: a sibling may pick a design measure no pattern holds from what the request states; any behaviour it relies on still comes only from the sources AD-16 lists.
