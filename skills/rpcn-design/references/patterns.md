# Patterns

Read this file before picking components (SKILL.md Steps 3 and 4), and use
it again when writing Error handling, Delivery and ordering, Idempotency and
Batching (`note-writing.md`). Name each pattern the request calls for, and
only those; a need or risk the request states that no pattern covers goes
to "When no pattern fits" (the end of this file). A section no pattern or
measure applies to holds what the request says about it, else `None.`

Each entry gives:

- **When:** what in the request calls for it.
- **Note:** what its section says.
- **Components:** the rows it adds to Components. Pick and check each one
  with `list` and `fields` (Steps 3 and 4), as for any row.
- **Basis:** the behaviour fact it rests on. "SOURCES: …" is a
  `SOURCES.md` row proved by a test on both pins (the floor and the
  newest);
  "fields: …" is what the binary reports at run time.

Name a field (such as `max_retries`, `batching.count`, `max_in_flight`)
only when Step 4's `fields` output for that component lists it; otherwise
state the value as intent ("retried 3 times", "in batches of 100").
Describe each failure target as intent: where the message goes. State no
behaviour beyond an entry's Basis (for a measure, as "When no pattern fits"
says). An outcome an entry's Note and Basis
settle is no question. One the request states or relies on that no `list`
or `fields` output, `caches.md` entry or `patterns.md` entry's Note and
Basis settles is an open decision naming rpcn-explain (`questions.md`, "A component question nothing settles").
Building the chain is rpcn-author's job.

## 1. DLQ for failed writes

- **When:** the sink can fail to take a message (always, unless the
  request says failures are dropped or only logged: then no `fallback` at
  all, not even to a `drop`, as `note-writing.md` says). Use the destination
  the request names (a DLQ, a dead-letter topic, a file). The default DLQ
  is a topic on the input's system when it has topics (`<input
  topic>.dlq`), else a file `<name>.dlq.jsonl`. When nothing settles the
  failure target (`questions.md`, "A choice left open"), in either mode,
  write it as `[blocking]` in Open decisions, add no `fallback` or DLQ
  row, and the note is `draft` (A failure target or delivery guarantee that a "When no pattern fits" measure settles is not open: the
  outage case settles failed writes). Interactive, name no destination:
  `[blocking] Where do failed messages go?` Headless, the question may
  suggest the default: `[blocking] Where do failed messages go?
  (Suggested: <the DLQ>.)`
  The default DLQ is a `[non-blocking]` pick, written as if named, and
  the note stays ready, in three cases:
  - a DLQ asked for without a name ("failed messages go to a dead-letter
    topic"): its line is exactly `[non-blocking] Where do failed messages
    go? Picked: <the DLQ> — the request named none.`
  - an interactive pick the user accepted: the same line;
  - a failure target left to the skill ("I don't know", "up to you":
    `questions.md`, "A choice left to you"): its line is exactly
    `[non-blocking] Where do failed messages go? Picked: <the DLQ> — an
    assumption: it was left to me.`
- **Note (Error handling):** the DLQ destination by name, and that a
  message the sink fails to take goes there. Say nothing about what the
  DLQ copy carries (no `fallback_error`, no metadata) unless the request
  asks to keep the error or the reason. Only then, say the DLQ copy
  carries it as `fallback_error` metadata. With a `retry` around the sink
  (pattern 3), the kept error is the `retry`'s own error, not the sink's.
- **Components:** `output | fallback | Try <sink>, then the DLQ`, then a
  row for the sink and one for the DLQ output.
- **Basis:** SOURCES: `fallback` output. When an earlier output fails, the
  message goes to the next one, with `fallback_error` set to the failure's
  error. After a `retry`, `fallback_error` is set to the `retry`'s error.

## 2. DLQ for processing errors

- **When:** the request says messages that fail processing (a mapping, a
  parse, an enrichment) go to a DLQ or somewhere other than the sink. Not
  otherwise.
- **Note (Error handling):** that a message a processor fails on goes to
  the DLQ, with its error, and every other message goes on to the sink.
- **Components:** `output | switch | Send messages that failed processing
  to the DLQ, the rest to <sink>`, plus the DLQ output's row. When pattern 1
  also applies, the switch's other case is the `fallback` chain.
- **Basis:** SOURCES: `switch` on `errored()`. A case whose `check` is
  `errored()` takes a message a processor failed on, and `error()` still
  holds its error.

## 3. Retries

- **When:** the request asks for failed writes to be retried (with a count
  or without: then pick 3 and write the pick as a `[non-blocking]` open
  decision). A request that asks for none but states that no data may be
  lost gets its retries from "When no pattern fits" (brief failure). Not
  otherwise: then say only that none were asked for, never that a write is
  not retried (a sink's own retry field keeps its default).
- **Note (Error handling):** how many times the sink is retried before the
  message goes on to the DLQ (pattern 1). Name `max_retries: <N>` when
  `fields outputs retry` lists it; otherwise write "retried <N> times". When
  `fields outputs <sink>` lists a retry field of the sink's own with a
  default above 0 (`http_client`'s `retries`), also say that field is `0`,
  so `max_retries` is the only count.
- **Components:** `output | retry | Retry <sink> up to <N> times`, wrapping
  the sink, inside the `fallback` when pattern 1 applies; the sink's row
  names its own retry field as `0` in the same case (such as
  `output | http_client | Post each order, retries: 0`).
- **Basis:** SOURCES: `retry` then `fallback`. A `retry` output tries its
  output again up to `max_retries` times (1 + `max_retries` attempts), then
  fails, so a surrounding `fallback` takes the message. SOURCES: a sink's own
  retries inside `retry`. A sink that retries on its own retries again on
  each of the `retry`'s attempts.

## 4. Batching

- **When:** the request asks for batches: a batch size, "in groups of",
  "flush every N messages", or only a period ("flush every 60 s").
- **Note (Batching):** the batch size on the output that batches. When
  `fields` lists `batching.count` for that output, write it as
  `batching.count: <N>`; otherwise write "in batches of <N>" as intent. A
  period, with a size ("or every 60 s") or alone ("flush every 60 s"), is
  written as the request's intent, naming no field for it. When the
  request wants each batch written as one payload (one file or one object
  per batch) and `fields` lists `batching.processors` for that output, say
  an `archive` processor (when `list processors` lists it) with `format:
  lines` (one message per line) or `format: json_array` joins the batch
  into one payload, and give it a Components row. Name no other batch
  processor or `archive` format.
- **Components:** no new row for the batching itself: the batching
  output's role says "in batches of <N>", the same way the Note does.
  `processor | archive | Join each batch into one payload` only when the
  Note names it.
- **Basis:** SOURCES: `batching.count`. A `broker` output's
  `batching.count` delivers messages in groups of that size, and an
  `archive` processor (`format: lines` or `json_array`) in its
  `batching.processors` joins each group into one payload. That another
  output has the same `batching` block is read from its `fields` at run
  time.

## 5. Idempotency

- **When:** the request says messages may repeat and asks for repeats to
  be dropped, by a key.
- **Note (Idempotency):** the key (such as `event_id`), that the first
  message with a key goes on and a later one with the same key is dropped,
  and the cache that holds the keys seen. For a `memory` cache, say how
  long it keeps a key: the request's window, else a `[non-blocking]` pick
  of the `default_ttl` default that `fields caches memory` reports. Say,
  as intent, that a message missing the key goes to the failure target.
  Add no component for it: pattern 2 applies only by its own When.
- **Note (Delivery and ordering):** a message every output fails after
  `dedupe` recorded its key is dropped as a repeat when it is replayed.
- **Components:** `processor | dedupe | Drop repeats of <key>`, and
  `cache | memory | Keys dedupe has seen, kept <window>`. When the
  request names another cache that `list caches` lists, its entry in
  `caches.md` decides (with no entry, use it, writing the request's wish
  as intent only, with no claim about how it behaves, and write
  `[blocking] Does <the cache> let dedupe drop a repeat? (ask
  rpcn-explain).`, so the note is `draft`; for any cache
  but `memory`, the request's window is intent only):
  - Under "Drops repeats", such as `redis` (`caches.md`,
    `dedupe-redis-drops-repeats`): it replaces `memory`.
  - Under "Drops repeats only with a caveat", such as `mongodb`
    (`caches.md`, `dedupe-mongodb-needs-a-unique-key-field`): it replaces
    `memory`, and Idempotency says its caveat.
  - Under "Lets every repeat through", such as `redpanda` (`caches.md`,
    `dedupe-redpanda-lets-repeats-through`): keep `memory` and write
    `[non-blocking] Which cache holds the keys dedupe has seen? Picked:
    memory — <the named cache> lets every repeat through.`
  - When the entry's Proof is a source reading, Idempotency says the
    fact is read from the source, not run, and claims no more than the
    entry's Claim.
- **Basis:** SOURCES: `dedupe`. A `dedupe` processor with a `memory` cache
  drops a message whose key it has already seen (`caches.md`,
  `dedupe-memory-drops-repeats`). Every other cache's behaviour is its
  `caches.md` entry.
  The window's basis is fields: `default_ttl`, the default and description
  `fields caches memory` reports.
  SOURCES: `dedupe` before a failed write: a replayed nacked message is
  dropped as a repeat.

When the request says the sink already handles repeats (such as an API that
deduplicates on `id`), say that, and add no `dedupe`.

## 6. Ordering

- **When:** the request asks for order to hold (per key, per customer, per
  partition, overall).
- **Note (Delivery and ordering):** the order that must hold, as the
  request's intent, in its words ("each customer's orders reach the API in
  the order they were produced"). Then, when `fields` lists `max_in_flight`
  for the output on that path, recommend `max_in_flight: 1`, giving the
  description Step 4 printed for that field as the reason. Say no more
  about order than that description: don't claim the field guarantees
  it. When `fields` lists no `max_in_flight`, write the order as intent
  only. When unordered processing on a `redpanda` input is weighed, see
  `failure-modes.md` for its lag metric.
- **Components:** no new row. The output's role may say "one at a time".
- **Basis:** fields: `max_in_flight`. The recommendation's basis is the
  description Step 4 printed for that field on that output.

## When no pattern fits

The patterns come first. A risk the request states in its own words
("the destination is sometimes unavailable", "data loss is not
acceptable") that no pattern covers gets a measure. A risk it doesn't
state gets none, even one you can infer (how a topic is keyed, the gap a
DLQ'd message leaves): leave it out. A section a pattern covers takes no
`not a pattern` pick. For each stated risk:

1. Name the risk and the requirement it threatens, in the request's words
   ("the destination is sometimes unavailable", "data loss is not
   acceptable"), in the section the measure belongs to.
2. Weigh the options, and rule out each one that breaks a requirement the
   request states (a capped retry, then a DLQ, sends good data to the DLQ
   during an outage), and weigh each one's cost (a retry with no limit
   retries a write the sink refuses for good without end, holding the
   pipeline up).
3. Pick one. Pick and check each component and field with `list` and
   `fields` (Steps 3 and 4), as for any row; one that isn't listed is a
   `[blocking]` open decision, as for any part of the flow.
4. Write the pick in Open decisions as exactly `[non-blocking] <the
   question>? Picked: <the pick> — not a pattern: <reason>.`, the reason
   naming the risk and the requirement.

A behaviour a measure relies on (a buffer keeps a message until the output
takes it) is stated only from a `caches.md` entry, a `SOURCES.md` row
proved on both pins, or what `fields` reports. With none, its section
states the intent only, and Open decisions holds `[non-blocking] <the exact
question>? (ask rpcn-explain) Picked: <the pick>.` Memory is never a source.

### Brief failure: no data may be lost, a network sink

- **When:** the request states that no data may be lost ("data loss is not
  acceptable", "must not lose") and the sink is a network service (a
  database, an HTTP API, an object store, a broker), with no retries asked
  for (else pattern 3). A named DLQ, "failed writes go to …" or
  "at-least-once" alone is not this case, nor a request that says failed
  messages go straight to the DLQ. The outage case below, when it applies,
  replaces this one. When the request has the outage case's words but its
  input can replay, Error handling also says why there is no buffer, as
  that case's When says.
- **Note (Error handling):** the risk (a brief failure of the sink) and the
  requirement, then pattern 3's Note with 3 retries and the `retry`
  output's backoff: name `backoff.initial_interval` and
  `backoff.max_interval` with the defaults `fields outputs retry` reports,
  as pattern 3 names `max_retries`. A latency limit in the request shorter
  than those retries' waits cuts the count; say so. Pattern 1 is unchanged.
- **Components:** pattern 3's rows.
- **Open decisions:** `[non-blocking] How many times is a failed write
  retried before the DLQ? Picked: 3, with the retry output's default
  backoff — not a pattern: no data may be lost, and <sink> can fail
  briefly.`
- **Basis:** pattern 3's. fields: `backoff.initial_interval`,
  `backoff.max_interval`.

### Outage: the destination is sometimes down, the input can't replay

- **When:** the request says the destination is sometimes unavailable and
  that no data may be lost (or that an outage must not lose data), and the
  input can't replay a message: it takes what is pushed to it (such as
  `http_server`). An input that reads a Redpanda or Kafka topic can
  replay: it gets no buffer and no case of its own (the brief-failure case
  still applies), and Error handling says why there is no buffer: the
  topic keeps its messages, so the input can read them again.
- **Note (Error handling):** the risk and the requirement, then:
  - A `sqlite` buffer keeps each message on disk until the sink takes it,
    so a restart during an outage loses none. Its file is a pick:
    `${BUFFER_PATH:./<name>.buffer.db}`.
  - A `retry` with no limit around the sink: `max_retries: 0`, which
    `fields outputs retry` reports as its default and describes as no
    limit, with its default backoff and no `backoff.max_elapsed_time`
    limit. A failed write is retried until the sink takes it, so none goes
    to a DLQ: add no `fallback` or DLQ for failed writes, and their failure
    target needs no question; delivery is at-least-once. The sink's own
    retry field is `0`, as pattern 3 says. A DLQ the request names for
    failed writes wins: patterns 1 and 3 as usual (the retry capped), the
    buffer kept, and the note says the request chose a DLQ over waiting.
  - As intent, that a write the sink always refuses (bad credentials, a
    rejected object) is retried without end, with `[non-blocking] What
    should happen to a write <sink> refuses for good? (ask rpcn-explain)
    Picked: it is retried until fixed; a DLQ needs the request to name
    one.`
  - What the sending client sees while the sink is down, as intent (its
    request is answered once the buffer holds the message), with
    `[non-blocking] Does <input> answer the client once the buffer holds
    the message, while <sink> is down? (ask rpcn-explain) Picked: <that
    intent>.` A full disk, or batching through the buffer, is stated only
    as such an item, and only when the request relies on it.
- **Components:** `buffer | sqlite | Keep each message on disk until <sink>
  takes it`, and `output | retry | Retry <sink> with no limit`, wrapping
  the sink.
- **Open decisions:** `[non-blocking] How does the pipeline keep messages
  while <sink> is down? Picked: a sqlite buffer at <its file> and a retry
  with no limit — not a pattern: <sink> is sometimes unavailable, no data
  may be lost, and <input> can't replay a message.`
- **Basis:** SOURCES: `sqlite` buffer across a restart. A message the
  output never took stays in the buffer's file across a killed process,
  and the next run delivers it once. SOURCES: `retry` with no limit. With
  `max_retries: 0`, a `retry` sends a message to a failing output again
  until it takes it. fields: `max_retries`, `backoff`,
  `backoff.max_elapsed_time` (default `0s`, no limit), `path`.

---

Patterns 1 to 5 are adapted, in our own words, from patterns 6, 2, 4, 5
and 9 (in that order) of `redpanda-data/skills`
`skills/connect/references/patterns.md`, at commit `a4562333`, Apache-2.0
(`SOURCES.md`).
