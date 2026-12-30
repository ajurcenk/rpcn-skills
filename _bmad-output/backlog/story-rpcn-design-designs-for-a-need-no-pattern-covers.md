---
id: 29
type: story
title: "rpcn-design designs for a need no pattern covers"
parent: none
covers: []
after: []
assignee: ""
refined: false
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
- Open question: what happens when the buffer's disk is full, and whether the note must say it.
- Open question: how the buffer works with batching (pattern 4) and with a DLQ after the retries.
- Open question: the buffer's file path: settled by the request, or a `[non-blocking]` pick.
- Decision (2026-12-30, the user): stories 29 and 30 are merged into this story. Where no pattern covers a need, rpcn-design uses the approach the Redpanda Connect plugin's model showed (reason from the request, then check on the binary); the patterns stay the first choice.
- Open question: where the new step lives. SKILL.md is at its size cap, so a reference file (`questions.md` before "The four asks", or `patterns.md` as "When no pattern fits"); settle in planning.
- Open question: how far the skill may go outside the patterns: only measures for a risk the request states, or also ones it infers. Recommended: only what the request states or plainly implies ("no data loss" with a sink that can fail).
- Open question: the exact line for a pick that is not from a pattern, e.g. `[non-blocking] <the question>? Picked: <the pick> — not a pattern: <reason>.`
- Open question: retries before the DLQ (from story 30): which sinks count as able to fail briefly, the default count and backoff, and whether they follow the request's latency limit.
- The spine (AD-16, how rpcn-design settles a question) needs a line, settled with Winston before the build.
- Added 2026-12-30: the Redpanda Connect plugin's recipes cover flow shapes our patterns don't (content-based routing, multicast, Kafka replication, a stateful counter, window aggregation, rate limiting, custom metrics). This story's rule handles them by reasoning; whether some become patterns later is an open question.
- Added 2026-12-30: add a durability point to `designer-plan/rpcn-design__designer_s3_build` (`any_of` `sqlite` or `buffer` in `pipeline.yaml`), so the score checks what the judge checks.
- Added 2026-12-30: the benchmark scoring fix for buffered pipelines is on the test project's branch `runner-buffer-fix`; use it for this story's benchmark runs, and merge it before the next full eval record.
