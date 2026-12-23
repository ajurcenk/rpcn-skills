---
id: 21
type: story
title: "rpcn-test runs a Kafka pipeline locally with keyed records"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: true
risk: medium
---

# rpcn-test runs a Kafka pipeline locally with keyed records

## Description

`rpcn_check run --bounded` swaps a config's input and output for stdin and stdout. That doesn't fit a pipeline whose logic depends on the Kafka record key (`@kafka_key`), on two inputs (a source plus a reader of another topic), or on what it writes to a second topic. In practice, testing such a pipeline meant the same manual steps ten times over: make a local copy (localhost, no SASL or TLS, the sink replaced by `stdout`, every env var given a default), create the topics, produce keyed records with `rpk topic produce -f '%k %v\n'`, run, read stdout and the topics, restart to test recovery, and clean up. The manual steps went wrong several times (PIDs lost behind `setsid`, `pgrep -f` matching itself, a leftover process holding the HTTP port).

This story weighs two ways to cover it, and builds the one picked:

1. `--bounded` takes keyed records: a samples line sets `kafka_key` (and other metadata) before the pipeline's processors, so key-based logic runs with no broker.
2. A `run --local-broker` mode that writes the local copy, creates prefixed topics on a broker the user names, produces keyed records, runs with a timeout, collects stdout and topic contents, stops only the processes it started, and deletes only the topics it created.

It is a skill change, so it needs a passing eval record (AD-14).

## Use cases

### Mode 1: keyed records in a bounded run

- **When:** the pipeline's logic depends on the record key or other Kafka metadata, but not on a second input or on what it writes to another topic.
- **Why:** no broker: fast, repeatable, and runs in CI on both pins.
- **How it works:** a samples line carries the record's key (and other metadata); `run --bounded` sets them as `kafka_key` and so on before the pipeline's processors, then swaps the input and output for stdin and stdout as today.
- **Side effects:** the input's own behaviour (consumer groups, offsets, rebalances, start offsets) and a second input are not tested; topic writes are not seen.

### Mode 2: a run against a local broker

- **When:** the pipeline has two inputs, writes to a second topic, or its behaviour on restart matters (a KTable dedup, story 19 D).
- **Why:** it is the only way to see restarts, the replay of a topic and what lands in each topic.
- **How it works:** rpcn-test writes a local copy (no SASL or TLS, localhost, the sink replaced by `stdout`, prefixed test topics), creates the topics, produces keyed records, runs with a timeout, collects stdout and topic contents, optionally restarts, then stops its own processes and deletes its own topics (`fixtures/21-local-kafka-run/`).
- **Side effects:** needs a running broker the user names; slower; creates topics and a group on that broker (prefixed, and removed afterwards); results depend on timing (start delays, flush periods), so cases need generous timeouts; a crash case (`kill -9`) waits for the group's session timeout, about 45–50 s, before the restarted pipeline consumes (`fixtures/19-multi-instance-dedup/crash-test.sh` is such a case).

## Requirements

- The local copy never edits the pipeline file (AD-6) and names every change it made.
- Mode 2 needs a broker: it runs only when the user names one, and never deletes a topic or group it did not create.

Verify: a scenario with a key-based dedup pipeline drops a repeat key under the picked mode; the eval record passes.

## References

- fixtures — `_bmad-output/backlog/fixtures/21-local-kafka-run/` (README says what each file shows and where it ran)
- related — `skills/rpcn-test/references/dry-run.md`, `tools/shared/rpcn_check/SCHEMA.md` (`run --bounded`)

## Notes

- `hitl: true`: picking mode 1, mode 2 or both is the user's call. Mode 1 is cheaper and stays broker-free; mode 2 also covers restarts and two-input designs.
