# Backlog fixtures

Pipelines and scripts that back backlog stories 18-21. They come from production pipelines
(2026-12), with every name, topic, group, table and credential replaced, and their tuning values (copies, batch sizes, checkpoint and fetch limits, port, channel prefix) set to round defaults; the payload split step is removed. They are
inputs for refinement, proof tests and scenarios, **not skill content**: nothing here is
copied into `skills/`, and no fact here counts as proved until its story adds a proof test
and a `SOURCES.md` row (AD-15).

| Folder | Story | Needs a broker |
|---|---|---|
| `18-redpanda-cache-lookup/` | 18, a `redpanda` cache lookup opens a new client per call | yes |
| `19-multi-instance-dedup/` | 19, the idempotency pattern covers several instances | yes |
| `20-batch-processors-and-fan-out/` | 20, batch-level processors and `fan_out` backpressure | no |
| `21-local-kafka-run/` | 21, rpcn-test runs a Kafka pipeline locally with keyed records | yes |

Every YAML file lints clean on 4.100.0 and 4.123.0 with `lint --skip-env-var-check`, with two
exceptions: `21-local-kafka-run/pipeline.yaml` and `pipeline.markers.yaml` lint with `-e pipeline.env.example`, and
`20-batch-processors-and-fan-out/explicit-partitions-with-group.yaml` must fail.
Test topics and groups carry an `fx<story>-` prefix, so cleanup touches nothing else.
