# Story 21: run a Kafka pipeline locally with keyed records

- `pipeline.yaml`: a production-style pipeline. A `kafka_franz` source (4 copies, SASL,
  consumer group), a `fallback` to `snowflake_streaming`, and the KTable dedup
  from story 19 (fixed delay, batched key publishing). It lints with
  `lint -e pipeline.env.example pipeline.yaml`; without env vars it fails, because
  `parallelism` and `chunk_size` read as 0.
- `pipeline.markers.yaml`: the same pipeline with the marker start-up gate instead of the fixed
  delay (story 19, D1 + P2). It lints the same way.
- `pipeline.local.yaml`: the local copy of `pipeline.yaml`, the changes story 21 would make itself (listed in its
  header): no SASL, localhost, the sink replaced by `stdout`, test topics prefixed `fx21-`, a 3 s
  delay. The dedup logic is unchanged.
- `produce.sh`: `setup`, `run1`, `run2`, `check` and `cleanup` steps; it creates and
  deletes only `fx21-` topics and the `fx21-group` group.

## Expected (seen on 4.119.0 with a local broker, 2026-12, by hand; both versions again on 2026-12-23 with `fan_out_sequential`)

1. `./produce.sh setup`, then `rpk connect run pipeline.local.yaml`, then `./produce.sh run1`.
   The log shows the source start about 3 s after the reader, and stdout prints
   `a`, `c` and `x`, with a `NO KEY` warning; the `K-1` duplicate
   is dropped.
2. Stop it, start it again, then `./produce.sh run2`: only `e` prints, because `K-2` was
   reloaded from `fx21-dedup-keys` during the delay.
3. `./produce.sh check`: the dedup topic holds `K-1`, `K-2`, `K-3` (no empty key) and the group's
   lag is 0.
4. `./produce.sh cleanup`.

The manual steps that went wrong in practice, and that the story's mode should handle: PIDs
lost behind `setsid`, `pgrep -f` matching its own command line, and a leftover process holding
the HTTP port.
