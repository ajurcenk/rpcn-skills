# Story 20: batch-level processors and `fan_out` backpressure

Each file shows one behaviour and runs with no broker. Results on 4.100.0 and 4.123.0
(2026-12-23), the same on both:

| File | Run | Result |
|---|---|---|
| `while-checks-first-message.yaml` | `run` | 3 lines, all `loops=0`: the check read message 0 (`stop=yes`) for the whole batch |
| `sleep-per-message.yaml` | `run`, `GUARD=true run` | about 1,180 ms against 375 ms: 5 sleeps of 200 ms against 1 |
| `explicit-partitions-with-group.yaml` | `lint` | fails: `this input does not support both a consumer group and explicit topic partitions` |
| `fan-out-blocked.yaml` | `timeout -k 1 5 run` | prints 3 messages, never ends (killed) |
| `fan-out-drop-on.yaml` | `run` | prints 3 messages, ends at once with exit 0 (the deleting output acks too) |
| `fan-out-sequential-sink-first.yaml` | `PATTERN=fan_out` and `PATTERN=fan_out_sequential`, each `timeout -k 1 4 run` | `fan_out`: `KEY` lines print although the sink (a `reject`) took nothing; `fan_out_sequential`: nothing prints |
| `mutation-reserializes-json.yaml` | `echo '{"a": 1,  "b": [1, 2]}' \| run`, then `RAW=true` | `{"a":1,"b":[1,2]}` against the input bytes unchanged |

`generate`'s `count` is the total number of messages, so the batch files set
`count` equal to `batch_size` to get one batch.

These are draft proof tests: the build turns each into a `RealBinaryCommandsTest` case.
