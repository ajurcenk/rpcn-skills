---
id: 20
type: story
title: "rpcn-author and rpcn-test know batch-level processors and fan_out backpressure"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
---

# rpcn-author and rpcn-test know batch-level processors and fan_out backpressure

## Description

Building gated and fanned-out production pipelines ran into behaviour the skills don't hold, each found only by a failed run or by reading the source:

- `while` checks its `check` against the first message of the batch only (`QueryPart(0)`), so a gate in an input's processors runs once per batch, not per message.
- `sleep` sleeps once per message of the batch; a batch of 5000 sleeps 5000 times unless guarded (a `switch` on `batch_index() == 0`).
- A `kafka_franz` input with explicit partitions (`topic:0-2`) must have no `consumer_group` (lint rule); with no group, the `kafka_lag` metadata is not set.
- A `broker` output with `pattern: fan_out` sends to every output and retries a failed one without end, so one blocked output stalls them all; a `drop_on` output (`error`, `back_pressure`) around it lets the others go on. Output-level processors that delete a message ack it.
- A `broker` with `pattern: fan_out` writes every output in parallel, so one output can acknowledge a record another output never took; `fan_out_sequential` writes an output only after the one before it acknowledged. When the second output records that the first succeeded (a dedup key, an audit mark), only `fan_out_sequential` keeps that record true.
- `mutation`, and a `branch` `result_map`, re-serialize a payload that is valid JSON even when only metadata is set; `mapping` with `root = content()` keeps the raw bytes.

This story adds them to `tools/shared/failure-modes/author-test.md` or a new facts file, each with a binary test on both pins (all can run on `generate`/`stdin`, no broker, except the `kafka_franz` lint rule, which `lint` alone proves). Skill change, so it needs a passing eval record (AD-14).

## Use cases

### A wait gate in a batched input

- **When:** an input must not process anything until a condition holds (a cache loaded, a flag set), and it reads in batches.
- **Why:** the gate runs inside the input's processors, so the input stops consuming while it waits, with no extra service.
- **How it works:** a `while` whose `check` reads a flag (the check sees only the batch's first message), and inside it a `sleep` behind a `switch` on `batch_index() == 0`, so the batch sleeps once per loop (`while-checks-first-message.yaml`, `sleep-per-message.yaml`).
- **Side effects:** without the guard, a batch of 5000 sleeps 5000 times per loop. While the gate is closed, the input holds its batch and the consumer makes no progress, which shows as lag.

### A side output that must not block the main one

- **When:** every message goes to a main sink and also to a second output (a keys topic, an audit copy), and a failure of the second must not stop the first.
- **Why:** a plain `fan_out` retries a failing output without end, which stalls every output (`fan-out-blocked.yaml`).
- **How it works:** wrap the second output in `drop_on` with `error: true` and a `back_pressure` timeout; its failures are dropped and the message is acked once the main output takes it (`fan-out-drop-on.yaml`). Processors on an output that delete a message ack it too.
- **Side effects:** messages the side output dropped are lost there for good, with no retry later. Size the `back_pressure` timeout: too short drops on a brief slowdown, too long holds up the main sink.

### A second output that must only follow a successful first one

- **When:** the second output records that the first one has the message, such as a dedup key published after the sink write (story 19, P2).
- **Why:** with a parallel `fan_out`, the second output can acknowledge while the first still fails, and after a restart that record says "done" for a message the sink never got (`fan-out-sequential-sink-first.yaml`).
- **How it works:** `pattern: fan_out_sequential`, the first output listed first; the next output gets the message only after the one before it acknowledged it. Wrap the second in `drop_on` so it can't hold up the first.
- **Side effects:** the second output's write starts only after the first's latency, so it lags; a failure of the first holds the second back too (its records wait, they aren't dropped).

### Reading every partition of a topic without a consumer group

- **When:** every instance must read the whole topic (a cache fed from a keys topic, story 19 D), not share its partitions.
- **Why:** a consumer group splits partitions between instances; explicit partitions give each instance all of them.
- **How it works:** `topics: [ "<topic>:0-<n-1>" ]` with no `consumer_group`, and `start_offset: earliest` (`explicit-partitions-with-group.yaml` shows the lint error when a group is set).
- **Side effects:** no offsets are committed, so every start replays from `start_offset`; the partition list must be updated by hand when the topic gains partitions; no `kafka_lag` metadata.

### Keeping a payload's bytes unchanged

- **When:** processors set only metadata and the payload must reach the sink byte for byte.
- **Why:** `mutation` and a `branch` `result_map` re-serialize a JSON payload (`mutation-reserializes-json.yaml`).
- **How it works:** use a `mapping` that sets the metadata and ends with `root = content()`.
- **Side effects:** a `mapping` replaces the whole message, so every metadata change must be written in it explicitly.

## Requirements

- One entry per item, with a proof test in `tools/shared/rpcn_check/tests/test_rpcn_check.py` and a `SOURCES.md` row.
- rpcn-author guards a `sleep` in a batched input by `batch_index() == 0`, and wraps a secondary output of a `fan_out` in `drop_on` when the request says it must not block the main one.
- rpcn-test's `lint-errors.md` explains the explicit-partitions/consumer-group lint error with its fix.

Verify: each test passes on both pins; an author scenario with a gated batched input and a `fan_out` side output lints clean and follows the rules; the eval record passes.

## References

- fixtures — `_bmad-output/backlog/fixtures/20-batch-processors-and-fan-out/` (README says what each file shows and where it ran)
- source — benthos `internal/impl/pure/processor_while.go`, `processor_sleep.go`, `output_broker.go`/`output_drop_on.go`; connect `internal/impl/kafka/franz_reader.go` (the explicit-partitions lint rule, lines 111/117 at v4.112.0)

## Notes

- Every item was run on 4.100.0 and 4.123.0 on 2026-12-23 with the fixtures (same result on both); the build turns them into proof tests.
- The `fan_out` / `fan_out_sequential` item was also checked end to end on a local broker (2026-12-23): story 19's `fixtures/19-multi-instance-dedup/crash-test.sh` shows the record lost with `fan_out` and kept with `fan_out_sequential` after a crash.
- The `mutation` item may already be covered by the facts behind `questions.md`; check first and drop it if so.
