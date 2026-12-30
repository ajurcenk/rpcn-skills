---
id: 30
type: story
title: "rpcn-design adds retries before the DLQ for a destination that can fail briefly"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
---

# rpcn-design adds retries before the DLQ for a destination that can fail briefly

## Description

rpcn-design adds retries only when the request asks for them (pattern 3). In the Kafka to PostgreSQL build scenario ("no data loss"), the judge said ours built "minimal pipelines with no retries, so any Postgres blip sends good data straight to the DLQ". skills-repo and connect-plugin retried with backoff, then sent to the DLQ.

This story makes retries with backoff before the DLQ a default `[non-blocking]` pick when the request says no data may be lost and the destination is a network service (a database, an HTTP API, an object store). The count and the backoff are picked and written down. A request that says failed messages go straight to the DLQ keeps today's behaviour.

Verify: the dupes_build scenario's ours runs retry before the DLQ in 3 of 3 runs. Then a smoke run passes `rpcn-design__pattern_dlq_retry`, `chain_dlq_retry` and `compare_design`, then an eval record.

## References

- test plan — `../tmp/redpanda-connect-designer-tests.md` (local, outside the repo), "redpanda-connect-designer" test instructions
- test runs — `../rpcn-test-skills/runs/20261230-140556/` (triggers), `-140559` (vague), `-140602` (dupes_first), `-140605` (dupes_build), `-140608` (s3_build)
- skill — `skills/rpcn-design/references/patterns.md`, "3. Retries"

## Notes

- Source: the test plan above, run on 2026-12-30 in 4 arms (ours, bare, connect-plugin, skills-repo), 3 runs each, $44.94 in all. Ours was the only arm that never wrote YAML before asking (0 of 6 first replies; bare 5 of 6). In both build scenarios the blind judge ranked ours last, and ours cost 2–3× more. Unit tests passed on 4.100.0 and 4.123.0 in every run of every arm.
- The test scenarios are `rpcn-design__designer_*` in `../rpcn-test-skills` (uncommitted when this was written).
- The test plan says to change one rule at a time and rerun all scenarios.
- Open question: which destinations count as able to fail briefly; a local file or stdout does not.
- Open question: the default count and backoff, and whether they follow the request's latency limit (5 seconds in dupes_build).
- Related: story 29 covers a destination that is down for longer, with no cap on retries.
- Dropped (2026-12-30, the user): merged into story 29, "rpcn-design designs for a need no pattern covers" (`story-rpcn-design-designs-for-a-need-no-pattern-covers.md`), which covers retries before the DLQ as one of its two cases.
