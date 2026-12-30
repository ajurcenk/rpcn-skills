---
id: 39
type: story
title: "rpcn-design batches writes to an object store or a database by default"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
---

# rpcn-design batches writes to an object store or a database by default

## Description

Pattern 4 adds batching only when the request asks for it. In the 2026-12-30 benchmarks after story 29, the judge's main remaining complaint about ours was batching:

- HTTP to S3 at 50 messages per second: "run 2 drops batching, which means about 4.3M objects a day"; the two runs also disagreed.
- Kafka to PostgreSQL: "inserts one message at a time with no batching", against "idempotent batched insert" in the arm the judge ranked first.

All three other arms batched on their own. This story makes batching a default for a sink where one write per message is the costly or slow choice (an object store such as `aws_s3`, `gcp_cloud_storage`, `azure_blob_storage`; a SQL insert such as `sql_insert`), as a pattern: pattern 4 gains a default case, written as `[non-blocking] <the question>? Picked: <size> or every <period>.` with a size and period that fit the request's latency limit, and an object store's batch is joined into one object (pattern 4's existing `archive` rule). A request that says one message per object, or no batching, keeps today's behaviour.

Verify: `fields` lists `batching.count` and `batching.period` for each sink the default names, on 4.100.0 and 4.123.0; a new headless scenario per sink kind checks the pick and the Components row; the existing `pattern_batching` and the scenarios that lack `batching.count` are checked against the new When (a sink that isn't one of these kinds keeps no batching); a smoke run, then `designer_s3_build` and `designer_dupes_build` with the judge, then an eval record.

## References

- test runs — `../rpcn-test-skills/runs/20261230-174925/` (`designer_s3_build`) and `20261230-174928/` (`designer_dupes_build`), four arms with the judge
- skill — `skills/rpcn-design/references/patterns.md`, "4. Batching"

## Notes

- Source: the judge's notes in the runs above; the plugin and bare arms batched without being asked.
- Open question: the default size and period, and how they follow the latency limit (S3 at 50 msg/s and 1 minute in `designer_s3_build`; PostgreSQL at 500 msg/s and 5 seconds in `designer_dupes_build`).
- Open question: whether a batched SQL insert changes what a failed write sends to the DLQ (a whole batch), and whether the note must say it (a behaviour fact: prove it or ask rpcn-explain).
- Several existing scenarios lack `batching.count` for an `aws_s3` or `sql_insert` sink; each needs a look before this changes their expected note.
