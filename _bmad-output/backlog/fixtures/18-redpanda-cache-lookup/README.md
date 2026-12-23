# Story 18: a `redpanda` cache lookup opens a new client per call

`lookup-loop.yaml` does one `cache get` per message on a `redpanda` cache, the way a
get-then-set dedup does. Use it for the story's optional hand check: run it against a local
broker and count the sockets in `TIME_WAIT` (command in the file's header). With enough
messages and threads the host runs out of local ports and the lookups fail with
`dial tcp ...:9092: connect: cannot assign requested address`, logged with the cache's label.

## Source reading (2026-12-23)

`internal/impl/kafka/cache_redpanda.go`: `Get` (line 129) calls `NewFranzClient` (130),
`defer client.Close()` (134) and `ListEndOffsets` (136), at v4.100.0, v4.119.0 and a
checkout 10 commits past v4.123.0 (which also calls `ListStartOffsets`, line 145). `Set`,
`Add` and `Delete` use the one producer made in the constructor (line 94). Re-read the
v4.123.0 tag itself in the build.

## Seen

- In production: a pipeline with several input copies and a lookup per message logged
  `cannot assign requested address` for the cache's broker, continuously.
- `lookup-loop.yaml` itself was not run (no broker on 2026-12-23); lint only.
