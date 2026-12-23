---
id: 18
type: story
title: "caches.md says a redpanda cache lookup opens a new client per call"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
---

# caches.md says a redpanda cache lookup opens a new client per call

## Description

`caches.md` says a `redpanda` cache read scans the key's partition from the start (`redpanda-cache-reads-the-whole-partition`), but not what each read costs in connections. In `internal/impl/kafka/cache_redpanda.go`, `Get` calls `NewFranzClient`, lists the end offsets, reads the partition and closes the client, on every call; only `set`, `add` and `delete` share one long-lived producer. A pipeline that looks up every message (get-then-set dedup, several input copies) opens and closes a broker connection per message, and the host runs out of local ports: `dial tcp ...:9092: connect: cannot assign requested address`, logged with the cache's label. Seen in a production pipeline (2026-12) and reproduced locally.

This story adds one fact to `tools/shared/facts/caches.md` (synced to rpcn-design, rpcn-author and rpcn-explain), a `SOURCES.md` row, and uses it in rpcn-design `patterns.md` pattern 5 and rpcn-explain: a `redpanda` cache is fit for writes, and for lookups only at a low rate. It is a skill change, so it needs a passing eval record (AD-14).

## Use cases

### Writing keys through a `redpanda` cache

- **When:** a pipeline must record keys in a Redpanda topic at a low rate, such as publishing new dedup keys per message (story 19, P1).
- **Why:** one long-lived producer is shared by every `set`, `add` and `delete`, so writes cost a produce round trip and no new connection.
- **How it works:** each write produces one keyed record and waits for every in-sync replica to acknowledge it (`redpanda-cache-writes-wait-for-the-produce`).
- **Side effects:** one round trip per write in the caller's path; the cache never deduplicates on its own (`dedupe-redpanda-lets-repeats-through`).

### Looking keys up in a `redpanda` cache

- **When:** only occasional lookups: at start-up, on a timer, or a few per second. Never once per message.
- **Why:** the cache keeps its state in a topic the user already runs, with no extra store.
- **How it works:** each `get` creates a client, lists the end offsets, reads the key's whole partition from the start and closes the client (the fact this story adds).
- **Side effects:** a new set of broker connections per call, so per-message lookups leave thousands of sockets in `TIME_WAIT` and end in `cannot assign requested address`. Each read gets slower as the partition grows. For per-message lookups use a local cache fed from the topic (story 19, D) or a store with an atomic add (story 19, B).

## Requirements

- New fact, for example `redpanda-cache-lookup-opens-a-client-per-call`: each `get` creates a client, lists end offsets, reads the key's partition and closes the client; `set`, `add` and `delete` share one producer. Proof: source reading at both pins (4.100.0 and the newest).
- rpcn-explain answers "can I look every message up in a `redpanda` cache?" with that fact, labelled as read from the source.
- rpcn-design, when a request looks up a `redpanda` cache per message, writes a `[non-blocking]` open decision naming the cost.
- Optional, `hitl`: a hand check against a local broker that counts sockets in `TIME_WAIT` during a lookup loop (no CI test: it needs a broker, as the `lint-errors.md` row).

Verify: the fact is proved at both pins; an rpcn-explain scenario on per-message lookups cites it; the eval record passes.

## References

- fixtures — `_bmad-output/backlog/fixtures/18-redpanda-cache-lookup/` (README says what each file shows and where it ran)
- source — redpanda-data/connect `internal/impl/kafka/cache_redpanda.go`, `Get` (lines 129-166 at v4.119.0); `NewFranzClient` in `franz_client.go`
- related — `tools/shared/facts/caches.md`, `redpanda-cache-reads-the-whole-partition`, `redpanda-cache-writes-wait-for-the-produce`

## Notes

- Source read on 2026-12-23 at v4.100.0, v4.119.0 and a checkout 10 commits past v4.123.0: the same `Get` (new client, `ListEndOffsets`, `Close`) at all three. Still to read: the v4.123.0 tag itself.
- No GitHub issue known, so it is a fact, not a failure mode (failure modes cite an issue).
