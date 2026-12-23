---
id: 19
type: story
title: "The idempotency pattern covers several pipeline instances"
parent: none
covers: []
after: [20]
assignee: ""
refined: false
hitl: true
risk: high
---

# The idempotency pattern covers several pipeline instances

## Description

rpcn-design `patterns.md` pattern 5 picks `memory` by default and never asks how many instances run the pipeline. A `memory`, `lru`, `ttlru`, `file` or `multilevel` cache lives in one process: with two instances in one consumer group, a repeat that lands on a partition another instance owns passes, and after a rebalance the new owner has none of the old keys. This is the first question users ask in practice ("does a memory or file cache work on several nodes?").

This story makes pattern 5 ask, or read from the request, whether the pipeline runs on more than one instance, and then offers the designs that hold. The "Use cases" section below gives each design, start-up gate and publishing option as a card: **When** to use it, **Why**, **How it works** and its **Side effects**. The designs are A (one instance, a local cache), B (a shared store with an atomic add), C (a keyed source with a local cache) and D (a KTable: a local cache fed from a keys topic, with gates D1–D3 and publishing P1–P2).

It is a skill change, so it needs a passing eval record (AD-14). Designs C and D rest on behaviour no binary test proves yet (AD-15).

## Use cases

Proposed for refinement; `hitl` settles them. Pick the design by asking in this order, then read its card:

1. One instance only → **A**.
2. Exact dedup across instances is required, and a shared store with an atomic add is available → **B**.
3. The source is keyed by the dedup key, there are few stable instances, and a few repeats around a rebalance are acceptable → **C**.
4. No shared store is allowed, and every instance can hold the window's keys in memory → **D**, with gate **D1** and publishing **P2** by default (`ktable-markers-batched.yaml`).
5. None fits (for example, exact dedup across instances with no shared store): a `[blocking]` open decision, never the closest design picked silently.

Never put a `redpanda` cache behind `dedupe` (it lets every repeat through), or do a `redpanda` cache `get` per message (a new client per call, story 18).

Every design shares one side effect (`caches.md`, `dedupe-outlasting-cache-breaks-at-least-once`): the key is recorded when the message passes `dedupe`, so a message that every output then fails is dropped as a repeat when it is redelivered.

### Delivery guarantee: where the key becomes durable

Whether a failed sink write ends in a duplicate or a loss depends on when the key reaches the store other instances and restarts read (the keys topic in D, the shared store in B):

| Where the key is written | Sink fails, then the pipeline restarts | Guarantee |
|---|---|---|
| Before the output: a `cache set` in the input's processors (P1), or the redpanda-cache get-then-set design | The key is already in the keys topic; the redelivered record is dropped as a repeat | **Loss** (at most once for that record) |
| At the output, with a parallel `fan_out` of the sink and the keys topic | The keys write can be acknowledged while the sink is still failing (`fan-out-sequential-sink-first.yaml`); then as above | **Loss** possible |
| At the output, with `fan_out_sequential`, the sink first (P2) | The key is written only after the sink acknowledged the record; a crash in between redelivers a record whose key is not yet published, so it passes again | **Duplicate** possible, never loss (at least once) |

Checked on a local broker with `fixtures/19-multi-instance-dedup/crash-test.sh` (2026-12-23): rows 2 and 3 behave as stated.

B writes the key in `dedupe` itself, before the output, so it has the first row's loss on restart: that is the general warning above. D with P2 is the only option here that stays at least once across restarts. Within one running process the local `memory` cache holds the key either way; both `fan_out` patterns retry a failed output without nacking, so no in-process replay meets `dedupe` again.

A sink wrapped in a `fallback` that ends in a DLQ or `drop` acknowledges the record when it goes there, so the key is published for it too: a later replay of that record (from the DLQ, say) is dropped as a repeat.

### A. One instance: a local cache

- **When:** the pipeline runs as one instance, with no scale-out planned.
- **Why:** the simplest design: no extra service, no network call per message, and the cache's add is atomic within the process.
- **How it works:** `dedupe` calls add on a `memory` cache; a key it holds is dropped, and `default_ttl` is the window. To keep the keys across restarts, a `multilevel` over `memory` and `file`: add checks `memory`, then adds on `file`, whose add is atomic (create-if-absent).
- **Side effects:** a `memory`-only cache loses every key on restart, so repeats pass until the window refills. Memory grows with the window. The `file` cache writes to disk for every new key, is not shared between hosts, and the docs rate it for development and self-managed use only. Adding a second instance silently breaks dedup.

### B. A shared store with an atomic add

- **When:** exact dedup across instances is required, and a store whose add is atomic may be used (`caches.md`, "Drops repeats": `redis`, `aws_dynamodb`, `memcached`, `couchbase`, `nats_kv`; with a caveat, `sql` on PostgreSQL and `mongodb` with a unique index).
- **Why:** the only design that stays exact across instances, rebalances and restarts.
- **How it works:** each instance's `dedupe` calls the store's set-if-absent or insert-if-absent. The first instance to add a key wins, and every later add reports the key as held.
- **Side effects:** one round trip to the store per message, which limits throughput and adds latency. When the store is down, `drop_on_err` decides the outcome: on (the default), every message is dropped; off, every message passes, repeats included. The store needs its own TTL or expiry for the window, and it is one more service to run and pay for.

### C. A keyed source with a local cache

- **When:** the producer keys records by the dedup key, few instances run with stable membership, and a few repeats around a rebalance or restart are acceptable.
- **Why:** no extra service and no network call per message. Every copy of a key lands on one partition, and so on one instance.
- **How it works:** the producer's key hash puts each key on one partition, and the consumer group gives each partition to one instance, whose local `memory` cache does the dedup. Static membership (`instance_id`) keeps partitions in place across short restarts.
- **Side effects:** when a partition moves (rebalance, scale-out, crash), its new owner has none of its keys, so repeats pass until the window refills. Changing the source topic's partition count remaps every key. The design depends on how the producer keys records, which the pipeline doesn't control.

### D. A KTable: a local cache fed from a keys topic

- **When:** no shared store is allowed, every instance can hold the whole window's keys in memory, and best effort across instances is acceptable.
- **Why:** it uses only Redpanda: lookups stay local and fast, a restarted instance rebuilds its cache by replaying the topic, and every instance learns the keys the others saw.
- **How it works:** a `broker` input runs the source and a reader. `dedupe` uses a local `memory` cache. Each new key is published to a keys topic (`cleanup.policy=compact,delete`, `retention.ms` = the window). The reader reads every partition of that topic, with no consumer group, from the earliest offset, and sets each key in the cache. A start-up gate (D1–D3) holds the source until the replay is done.
- **Side effects:** every instance holds every key of the window, so memory is keys × instances. A repeat that reaches two instances within the publish-to-read delay passes on both. Start-up waits for the replay, which grows with the window. `DEDUP_PARTITIONS` must list every partition of the keys topic. Publishing adds write load on the cluster. After a crash, the restarted instance consumes only after the group's session timeout (about 45–50 s on a local broker), on top of the replay.

#### D1. Gate: markers (the default)

- **When:** the pipeline can write to every partition of the keys topic, and its partition count is set in the config.
- **Why:** exact: the source starts only after every key that was in the topic at start-up has been loaded.
- **How it works:** at start, a `generate` input stores a run id in the cache and writes one marker record per partition (`partitioner: manual`). Each marker lands after every older record in its partition. The reader counts this run's markers, and once it has seen one per partition it sets `__sync_ready`. The source loops (`while` and `sleep`, guarded by `batch_index() == 0`) until that key is set.
- **Side effects:** each start adds one small record per partition to the keys topic; retention removes them. `DEDUP_PARTITION_COUNT` must match the topic. If a marker can't be written, the source never starts: it fails closed. The config is longer, and the cache holds a few internal `__sync_*` keys.

#### D2. Gate: idle timeout

- **When:** markers can't be used: the partition count isn't fixed in the config, or extra records in the keys topic aren't allowed.
- **Why:** it writes nothing and needs no partition count.
- **How it works:** the reader stores the time of its last read, and a one-off input stores the start time. The source waits until nothing has been read for `DEDUP_IDLE`.
- **Side effects:** heuristic, failing open: a fetch pause longer than `DEDUP_IDLE` (a slow broker, a long GC) opens the gate early, and repeats of keys not yet loaded pass. Every start waits at least `DEDUP_IDLE`, even with an empty topic.

#### D3. Gate: fixed delay

- **When:** the replay time has been measured and is stable, and the simplest config is wanted.
- **Why:** no internal state, and the source doesn't join its consumer group during the delay, so no rebalance happens while the cache loads.
- **How it works:** a `sequence` input runs a `generate` that sleeps `DEDUP_START_DELAY` and then ends; the source starts next. Set the delay 2–3 times the measured replay of a full window.
- **Side effects:** heuristic, failing open: if the replay outgrows the delay (a longer window, more volume, a slow broker), repeats pass at start-up. Every start waits the full delay, even with an empty topic. The delay must be measured again whenever the window or the volume changes.

#### P1. Publishing: a `cache set` per key

- **When:** low rates of new keys, or another instance must see the key before the record moves on.
- **Why:** the simplest config: the key is published before the record reaches the sink.
- **How it works:** after `dedupe`, the input's processors call `set` on a `redpanda` cache, which produces one record and waits for the broker's acknowledgement (`caches.md`, `redpanda-cache-writes-wait-for-the-produce`).
- **Side effects:** one round trip per key in the consumer's path, so it is much slower than P2, and slower still over a real network. The key is durable before the sink write, so a sink failure followed by a restart loses the record ("Delivery guarantee" above). A failed publish is only logged, so that key is known only to this instance.

#### P2. Publishing: a batched output after the sink, in a `fan_out_sequential` (the default)

- **When:** any rate above P1's, which is the usual case.
- **Why:** consumers never wait on publishing, one produce carries up to `DEDUP_PUBLISH_BATCH` keys, so it is much faster than P1, and the key is written only once the sink has the record, so a failure ends in a duplicate, never a loss.
- **How it works:** the output is a `fan_out_sequential` of the sink first, then a `drop_on` around a `redpanda` output with batching and several batches in flight. A record reaches the keys output only after the sink acknowledged it, and the source offset is committed only after both. The keys output's processors drop keyless records and set the value to the time first seen. A plain `fan_out` is wrong here: it writes both in parallel, so the key can be durable while the sink fails.
- **Side effects:** other instances learn a key only after the sink write and the batch flush (the sink's latency plus up to `DEDUP_PUBLISH_PERIOD` and a round trip), which widens D's cross-instance gap; a slow sink (a warehouse commit) widens it most. After `DEDUP_PUBLISH_BLOCK` of back pressure, or on an error, `drop_on` gives up on the key, which is then known only to this instance. A sink in a `fallback` that ends in a DLQ or `drop` acknowledges the record there, so its key is published and a later replay of it is dropped as a repeat. A crash after the sink write and before the key is published redelivers the record, and the restarted instance passes it again: a duplicate at the sink.

## Requirements

- Pattern 5 says, when the request names more than one instance or nothing settles it, that a per-process cache drops repeats only within one instance, and writes the instance count as an open decision when the request is silent.
- Each design and option above becomes a `patterns.md` entry whose When, Note, Components and Basis carry the card's When, Why, How it works and Side effects (the side effects go into the note, under Idempotency or Delivery and ordering); the order of the questions is kept, so a single instance never gets design D; Basis rows are added to `SOURCES.md` for the facts each relies on (see Notes).
- rpcn-author can build design D from a note: two inputs in a `broker`, the reader's `kafka_franz`/`redpanda` input with explicit partitions and no group, the keys written by a batched output in a `fan_out_sequential` after the sink, with `drop_on` (story 20 holds those facts).

Verify: a design scenario asking for dedup "on three nodes" names the multi-instance limit and offers the designs; one with a `redis` available picks B, one that rules out any external store picks D with D1 and P2, and a single-instance one picks A; each note carries the chosen card's side effects and its delivery guarantee; an author scenario for D puts the sink before the keys output in a `fan_out_sequential`; an author scenario builds D and it lints clean; `crash-test.sh` gives the expected result for both patterns on both pins (seen by hand on 2026-12-23); the eval record passes.

## References

- fixtures — `_bmad-output/backlog/fixtures/19-multi-instance-dedup/` (README says what each file shows and where it ran)
- related — `skills/rpcn-design/references/patterns.md` pattern 5; `tools/shared/facts/caches.md`

## Notes

- Correction (2026-12-23): the first draft of P2 and its fixtures used a parallel `fan_out`, which can lose a record after a restart (the key published while the sink failed). P2 and the batched fixtures now use `fan_out_sequential`, sink first. The measured rates below were taken with the parallel `fan_out`.
- Broker check (2026-12-23, local broker, `crash-test.sh`): on 4.100.0, 4.123.0 and a local 4.119 build, `fan_out_sequential` published no key and wrote the record after the restart; `fan_out` published the key and lost the record. Hand runs: they need a broker, so they are not CI proofs (as the `lint-errors.md` row).
- Measured locally (4.119.0, one broker, 2026-12): keys published by a `cache set` per message reached about 8,700 keys/s per pipeline; publishing them through a batched `redpanda` output (batches of 1000 or 50 ms, 4 in flight) about 53,000–74,000 keys/s. Hand measurements, not proofs; per the decision below, no number goes into the skills.
- Facts design D needs proved: `fan_out_sequential` writes an output only after the one before it acknowledged the record (`fan-out-sequential-sink-first.yaml`, run on both pins 2026-12-23; benthos `output_broker_fan_out_sequential.go`); a `kafka_franz` input with explicit partitions and no group reads from `start_offset`; a `sequence` input starts its next input after the previous ends; a `memory` cache's add is atomic (lock per shard).
- Decision (2026-12-23, user): pattern 5 offers all four designs, A–D, D with its gates D1–D3 and publishing options P1–P2.
- Decision (2026-12-23, user): no rate threshold anywhere in the skills. The note says only that batched publishing (P2) is much faster than a write per key (P1); the measured rates stay in the fixtures README as measured data.
