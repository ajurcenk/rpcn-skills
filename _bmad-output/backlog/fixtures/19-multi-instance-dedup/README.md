# Story 19: dedup across several pipeline instances ("KTable" design)

Each instance keeps its own `memory` cache for `dedupe`, publishes every new key to a
compacted topic (`dedup-keys`), and reads that topic (all partitions, no consumer group, from
earliest) into its cache. The source must wait until the reader has replayed the topic,
otherwise repeats of keys not yet loaded pass. Exact within one instance, best effort across
instances.

| File | Start-up gate | Key publishing |
|---|---|---|
| `ktable-markers.yaml` | markers: one record per partition, ready when all are read back (exact) | `cache set` on a `redpanda` cache, per key |
| `ktable-idle.yaml` | idle timeout: ready when the reader read nothing for `DEDUP_IDLE` (heuristic, fails open) | per key |
| `ktable-delay.yaml` | fixed delay: a `sequence` whose first input sleeps `DEDUP_START_DELAY` (heuristic) | per key |
| `ktable-markers-batched.yaml` | markers | batched `redpanda` output after the main output (`fan_out_sequential`), wrapped in `drop_on` |
| `ktable-delay-batched.yaml` | fixed delay | batched, as above |
| `ktable-markers-batched.main-down.yaml` | markers | as `ktable-markers-batched.yaml`, but the main output rejects every write; `PATTERN` picks `fan_out_sequential` (default) or `fan_out` |

`crash-test.sh fan_out_sequential|fan_out` runs the delivery-guarantee test: the main-down copy, one new
record, a `kill -9` while its write is retried, then the normal file. It creates and deletes only
`fx19-` topics and the `fx19-group` group; `RPCN` sets the Connect command.

Setup and test records are in each file's header (topics `events` and `dedup-keys`).

## Which file to start from

These files are design D of story 19. Use it only when no shared store with an atomic add may be
used, and every instance can hold the window's keys in memory. Story 19's "Use cases" section gives
each design, gate (D1 markers, D2 idle, D3 delay) and publishing option (P1 per key, P2 batched)
with its When, Why, How it works and Side effects.

| Situation | File |
|---|---|
| Default (D1 + P2) | `ktable-markers-batched.yaml`: exact start-up, fast publishing |
| D3 + P2: replay time measured and stable, simplest gate | `ktable-delay-batched.yaml`, with the delay set 2–3 times the measured replay time |
| D2 + P1: markers can't be used (partition count not fixed, or no extra records allowed) | `ktable-idle.yaml`, with `DEDUP_IDLE` well above normal fetch pauses |
| D1 + P1: low rate of new keys | `ktable-markers.yaml` (`cache set` per key) |
| D3 + P1: demo of the start-up race (with a short delay) | `ktable-delay.yaml` |

## Results (4.119.0, one local broker, by hand, 2026-12)

- Without a gate and 1M keys in `dedup-keys`: 2 of 3 repeats passed. With markers: the gate
  opened after about 10 s and every repeat was dropped. A restart with old markers in the topic
  and an empty topic both worked.
- Idle gate: opened after about 17 s with 1M keys; every repeat dropped.
- Fixed delay: 30 s dropped every repeat; 2 s let 2 of 3 through.
- Key publish rate: about 8,700 keys/s with a `cache set` per key (whole pipeline), about
  53,000 keys/s batched with markers and 74,000 keys/s batched with the delay
  (batches of 1000 or 50 ms, 4 in flight).
- Keyless records are passed on, acked, and never published.
- These runs used a parallel `fan_out` for the batched files. The files now use `fan_out_sequential`
  (main output first), so a failed main write ends in a duplicate, never a loss (story 19,
  "Delivery guarantee").

## Results with `fan_out_sequential` (local broker, 2026-12-23)

- `crash-test.sh`, on 4.100.0, 4.123.0 and the local 4.119 build: with `fan_out_sequential` the key was not
  published (4-5 failed main writes) and the record was written after the restart; with `fan_out` the
  key was published (4 failed main writes) and after the restart the record was dropped as a repeat
  and committed: lost. Same result on all three.
- The production-style local copies of story 21 (markers and fixed delay, both batched after the
  sink) passed the duplicate, keyless and restart test; with 1,000,000 keys the marker gate held
  the source about 10 s and dropped duplicates from early, mid-way and late in the replay.
- After a `kill -9`, the restarted source consumed only after the group's session timeout:
  about 45-50 s. A clean stop has no such pause.

These are hand runs on one version, kept here as measured data: no rate goes into the skills (story 19, decision of 2026-12-23). Lint is checked on 4.100.0 and 4.123.0; the runs are not.
