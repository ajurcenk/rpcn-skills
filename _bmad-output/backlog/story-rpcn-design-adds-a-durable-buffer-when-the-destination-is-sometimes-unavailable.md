---
id: 29
type: story
title: "rpcn-design adds a durable buffer when the destination is sometimes unavailable"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: high
---

# rpcn-design adds a durable buffer when the destination is sometimes unavailable

## Description

rpcn-design has six patterns: DLQ for failed writes, DLQ for processing errors, retries, batching, idempotency and ordering. None covers a destination that is sometimes down when no data may be lost. In the HTTP to S3 build scenario ("the destination is sometimes unavailable", "data loss is not acceptable"), ours used a `retry` with 3 attempts, then a local DLQ file or nothing. All three other arms, the bare model included, used a persistent `sqlite` buffer and retries with no cap. The judge called ours "the weakest", with "no durable buffer".

This story adds a seventh pattern. It applies when the request says the destination is sometimes unavailable, or that an outage must not lose data, and the input can't replay messages (for example `http_server`). The note then designs a persistent buffer and retries with no cap before any DLQ, and says what the sending client sees while the destination is down. An input that can replay (a Kafka or Redpanda topic) needs no buffer, and the note says so.

Verify: every field and behaviour the pattern uses is proved on 4.100.0 and 4.123.0, with a SOURCES.md row (AD-15). A new scenario checks the note and the pipeline for the buffer and the uncapped retry. The s3_build scenario no longer loses the judge on durability. Then a smoke run of the rpcn-design pattern and chain scenarios, then an eval record.

## References

- test plan — `../tmp/redpanda-connect-designer-tests.md` (local, outside the repo), "redpanda-connect-designer" test instructions
- test runs — `../rpcn-test-skills/runs/20261230-140556/` (triggers), `-140559` (vague), `-140602` (dupes_first), `-140605` (dupes_build), `-140608` (s3_build)
- skill — `skills/rpcn-design/references/patterns.md`, patterns 1–6
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-15

## Notes

- Source: the test plan above, run on 2026-12-30 in 4 arms (ours, bare, connect-plugin, skills-repo), 3 runs each, $44.94 in all. Ours was the only arm that never wrote YAML before asking (0 of 6 first replies; bare 5 of 6). In both build scenarios the blind judge ranked ours last, and ours cost 2–3× more. Unit tests passed on 4.100.0 and 4.123.0 in every run of every arm.
- The test scenarios are `rpcn-design__designer_*` in `../rpcn-test-skills` (uncommitted when this was written).
- The test plan says to change one rule at a time and rerun all scenarios.
- Risk high: a wrong pattern here loses data during an outage while the note says it doesn't. Check beyond the criteria: a bounded run, or a test with the destination down, shows that messages stay in the buffer and are delivered after it comes back.
- Open question: what happens when the buffer's disk is full, and whether the note must say it.
- Open question: how the buffer works with batching (pattern 4) and with a DLQ after the retries.
- Open question: the buffer's file path: settled by the request, or a `[non-blocking]` pick.
