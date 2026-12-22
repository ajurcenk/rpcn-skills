---
title: "The redpanda cache's produce timing is a curated fact"
type: 'feature'
ticket: '6'
created: '2026-12-22'
status: 'built'
baseline_revision: '87b6faad0dcf3471619729160f043baddf03ccb0'
route: 'oneshot'
route_source: 'auto'
risk: 'low'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** When the `redpanda` cache's `set`, `add` and `delete` write to the topic is not a curated fact, so rpcn-explain must read the source or answer `not known` (epic 9 R8).

**Approach:** Read `internal/impl/kafka/cache_redpanda.go` at connect v4.100.0 and v4.123.0. Add one facts entry to `tools/shared/facts/caches.md`, extend the `caches.md` row in `SOURCES.md`, and sync the copies. No skill wording changes.

</frozen-after-approval>

## Implementation Notes

- Oneshot route: one facts entry, one `SOURCES.md` row extended, and the synced copies.
- **Source reading at both tags:** fetched with `rpcn_check source caches redpanda`; Apache-2.0 at both.
  - `Set`, `Add` and `Delete` are the same at v4.100.0 and v4.123.0. Each returns `r.producer.ProduceSync(ctx, kgo.KeySliceRecord(key, value)).FirstErr()`, and `Delete`'s value is `nil`.
  - The constructor sets `kgo.DefaultProduceTopic(topic)` and `kgo.RecordPartitioner(kgo.StickyKeyPartitioner(nil))`.
  - Between the tags, only the description text and `Get`'s offset logic changed.
- The claim says nothing about the acks level. That comes from the franz-go client's defaults, not from connect's source.
- **After review (user choice a, 2026-12-22): R8's "acknowledged before return" is proved, not dropped.**
  - connect `franz_client.go` at both tags sets no acks, linger or other producer option, and the cache builds its client from it.
  - franz-go at the versions connect's `go.mod` pins (v1.20.7 at v4.100.0, v1.22.2 at v4.123.0):
    - `ProduceSync` "waits for them all to be produced before returning";
    - the default acks are `AllISRAcks()` (`acks=-1`);
    - `StickyKeyPartitioner` hashes the key.
  - franz-go is BSD-3-Clause. Its files inform the fact only, and none is quoted.
  - The validator allows only connect and benthos paths in a Proof, so the Proof names connect's `cache_redpanda.go`, `franz_client.go` and `go.mod`, and the franz-go files are in Sources and in the `SOURCES.md` row.

## Review Triage Log

**Pass 1 (quick lens), 2026-12-22:** 8 findings. 7 are patched, and 1 is an intent question the user settled with (a).

- intent, resolved (a): the claim didn't settle R8's "acknowledged before return". Proved from connect `franz_client.go` and franz-go (acks=-1), as noted above.
- medium, patched: "nothing left buffered" rested on franz-go. It's now covered by "return only once that produce has finished", with `ProduceSync` cited in Sources.
- medium, patched: "always the same partition" was too strong. It now says the key keeps its partition while the partition count is unchanged.
- medium, patched: "wait for that produce to finish" rested on franz-go. The franz-go files are now in Sources and the row.
- low, patched: the `SOURCES.md` Proof column now records that `set`, `delete`, the constructor and `franz_client.go` match at both pins.
- low, patched: the Proof column's false "`get` same at both pins" is corrected, and the spliced `outside-services.md` path is repaired.
- low, patched: the facts file's intro sentence and the section heading now cover writes.
- low, patched: the restated "`add` is the same plain write as `set`" is dropped, since `dedupe-redpanda-lets-repeats-through` already says it.
