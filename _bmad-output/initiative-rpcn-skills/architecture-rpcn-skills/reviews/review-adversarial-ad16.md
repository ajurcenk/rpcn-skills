---
review: adversarial
target: architecture-rpcn-skills.md (AD-16, and the AD-2, AD-4, AD-10, AD-11, AD-15 amendments)
date: 2026-12-05
method: pairs of units one level down that each obey every AD to the letter, yet build incompatibly or give the user contradictory answers
---

# Adversarial review: AD-16 (component questions)

## Verdict

AD-16 has the right order of sources. Several of its terms are still loose, though: the version a fact holds for, what "source" may fetch, the shape of a facts file, which components count as an "outside service", and what explain reports headless. Two stories could each follow every rule exactly and still ship a design skill and an explain skill that give the user opposite answers. One of these holes is already open in the working tree.

Severity: **H**: users get contradictory or wrong answers, or two stories build incompatible files. **M**: implementations diverge, or an eval can't catch the gap. **L**: wording or drift.

---

## H1. A curated fact has no version range, so the precedence rule picks the stale answer

**Pair.**
- Unit A: `tools/shared/facts/caches.md`, proved by source reading at connect 4.100.0 and 4.120.0 (the current `SOURCES.md` row): "`ristretto` lets every repeat through."
- Unit B: `rpcn-explain` on a user's 4.126.0 binary. `rpcn_check source caches ristretto` returns a file at `v4.126.0` where add now refuses an existing key.

AD-16 says "the higher source wins (binary, then curated fact, then source …)". So explain must answer with the curated fact, which was proved on versions the user doesn't run, over source at the user's own tag. It has to label the claim `curated fact` and then add a note that its own evidence disagrees. The same gap opens below the floor of the proof: a user on 4.105.0 gets a fact "the same at both pins", but nothing proves the versions in between. AD-12's `newer_than_refs` warning is the only signal, and AD-16 does not connect the warning to precedence.

**Rule (amend AD-16 Sources):** *A curated fact applies only within the version range its `SOURCES.md` Pin column states (from the floor pin to the newest pin it was proved on). Outside that range it drops below source at the user's tag, and the answer labels it `curated fact <low>–<high>`. Inside the range the order stands.* The `SOURCES.md` Pin column already holds the range. AD-16 only has to say that precedence reads it.

## H2. The "source reading" tier has no enforcement point and is already used to skip practical binary tests

**Pair.**
- Unit A: the caches story. Its `SOURCES.md` row proves `lru`, `ttlru`, `file`, `noop`, `ristretto` and `multilevel` (over in-memory levels) by "Source reading only … (user decision, 2026-12-05)". None of these needs a broker, database or cloud store. A `generate` → `dedupe` → `stdout` run shows each one on both pins. So the row breaks AD-15's own condition ("only for a behaviour fact that no binary test can show without an outside service").
- Unit B: `rpcn-explain`, following AD-16 source 1. It is allowed to run that exact bounded config (generate input, in-memory cache, no outside service) on the user's binary. Its answer then carries `binary <version>`, which outranks the curated fact.

Design can only read `caches.md`. Explain can run the test design never had. Whenever the run and the source reading disagree, on any version, design says "lets every repeat through" and explain says "drops repeats", and each follows its rules exactly. Nothing in AD-14 or the epic 4 validator checks the tier's condition, so "user decision" is enough to override it.

**Rule (one list closes this hole and M3):** add `tools/shared/facts/outside-services.md`, a fixed list of the component names that need an outside service. Generate it from `list` plus a hand-kept allow-list, or keep it by hand with a `SOURCES.md` row.
- AD-15: *a Proof of kind "source reading" may name only components on that list. The validator fails a source-reading row that names any other component.*
- AD-16: *explain's bounded run may use only components that are not on that list.*

This also means the current caches row has to be split. The in-memory caches need binary tests in `test_rpcn_check.py`, and only `redis`, `memcached`, `couchbase`, `nats_kv`, `aws_dynamodb`, `mongodb`, sql, `aws_s3`, `gcp_cloud_storage` and `redpanda` stay source-read.

## H3. The source index is built at the newest pin only, so a user on an older binary gets a missing file or the wrong one

**Pair.**
- Unit A: `gen_refs.py` writes `generated/source-index.json` at the newest pin, as AD-11 says (`aws_s3` → `internal/impl/aws/s3/cache.go`).
- Unit B: `rpcn_check source caches aws_s3` on a user's 4.100.0 binary. The fetch goes to `connect@v4.100.0/<newest-pin path>`.

If the file sat elsewhere at 4.100.0, the fetch gets a 404. AD-4 defines exit 2 only for "no network" or "a component the index doesn't map". A 404 on a mapped component is undefined, so one implementation returns exit 1, another returns exit 2, and a third returns an empty `text`. If the path still exists at the older tag but holds different code (a moved file, or a reused path), the fetch silently returns the wrong file, and the answer is labelled `source connect v4.100.0`. The same failure runs the other way: a component in the user's binary that was removed by the newest pin has no index entry, and a component newer than the newest pin is never in the index.

**Rule (amend AD-11 and AD-4 `source`):**
- *`gen_refs` writes the index at every AD-5 pin (`{component: {pin: {repo, path}}}`).*
- *`source` uses the path from the highest pin at or below the user's version.*
- *It accepts the file only if the file registers the component's name (the name appears as a string literal in it). Otherwise it exits 2 with `source path not found at <tag>`.*
- *A component the binary lists but the index lacks is exit 2 `not indexed`, and the answer labels the claim `not known`.*

## H4. No fixed shape or location for `tools/shared/facts/`, and the first instance already differs from AD-2

**Pair.**
- Unit A: the working tree. The caches fact lives at `tools/shared/caches/caches.md` (see `skills/rpcn-design/shared.txt` and `skills/rpcn-author/shared.txt`: `caches/caches.md references/caches.md`). AD-2 as amended says `tools/shared/facts/<topic>.md`.
- Unit B: the next story, which follows AD-2 and writes `tools/shared/facts/delivery.md` with a different internal layout.

AD-11 fixes the failure-mode entry shape (Symptom, Cause, Fix, Source, Fixed in), but no AD fixes the shape of a facts file. `caches.md` also mixes behaviour facts with skill-specific recommendations. Its "What to write" section says "rpcn-design writes it as an open decision; rpcn-author says it in the reply". Under AD-15, a recommendation needs its own source and an eval. When explain loads the file, it reads directions written for other skills, and it may answer "use `memory` instead" as if that were a fact. Two facts stories can also pick different headings. Then explain's `curated fact` label can't point to the claim it rests on, and the epic 4 validator can't check that each claim has a `SOURCES.md` row.

**Rule (add to AD-11, next to Failure modes):**
- *`tools/shared/facts/<topic>.md` holds behaviour facts only. Each fact sits under an `### <id>` heading with the fields Claim, Applies to (versions), Proof kind (binary test or source reading) and Source files.*
- *Recommendations and per-skill directions ("what to write") live in each skill's own `references/`, and they cite the fact's id.*
- *The validator fails a facts file outside `tools/shared/facts/`, a fact with no matching `SOURCES.md` row, or a facts file that names a sibling skill.*

Move `tools/shared/caches/caches.md` to `tools/shared/facts/caches.md` before merge.

## H5. Siblings may still answer component questions from memory or from hand-written references that explain can't see

**Pair.**
- Unit A: `rpcn-design`, asked "can `redis` back a `dedupe` in cluster mode?". No AD forbids design from answering out of model memory. AD-16's "the model's own memory is never a source" binds only explain. Design's own `references/failure-modes.md` (the `kafka_lag` entry, connect#4663) is hand-written in the skill and is not under `tools/shared/`.
- Unit B: `rpcn-explain`, with the same question on the same binary. It gets `not known` or a `source` answer. AD-2 can copy only from `tools/shared/`, so explain can't carry design's failure-mode entries at all. On the `kafka_lag` question, design answers from a curated entry and explain answers from source, or says `not known`.

AD-15 says a behaviour fact used by more than one skill lives in `tools/shared/`. Once explain exists, every behaviour fact is potentially used by two skills, but nothing makes that true.

**Rule (amend AD-15 and AD-16):**
- *`rpcn-explain` counts as a user of every behaviour fact. Every behaviour fact and failure-mode entry lives under `tools/shared/` (`facts/` or `failure-modes/`), and explain's `shared.txt` lists all of them. The validator checks that list against the folder.*
- *No skill states a component behaviour from model memory. A sibling that meets an unsettled component question writes it as an open question that names rpcn-explain.*

---

## Medium

### M1. `source` is "one file", but AD-16 tells explain to follow the code path

AD-15 says the exception is "one source file at the user's tag". AD-16 says "followed along the code path that settles the question (as `dedupe` → the cache's `add`)". That takes at least two component files. Benthos components add a third fetch, connect's `go.mod`. A path into a non-component helper, such as a shared Kafka writer, can't be fetched through `source` at all.
- One implementation stops after one file and labels the claim `not known`.
- Another fetches a helper through WebFetch, which breaks AD-15.

**Rule:** *`source` fetches only files the index maps, up to N files (for example 5) for one answer. A step on the code path that leaves the index ends the reading, and the claim becomes `not known` with the file named. Explain fetches no other URL.* Change AD-15's wording to "files the index maps".

### M2. The benthos tag and label are under-specified

- connect's `go.mod` may pin benthos with a pseudo-version (`v4.x.y-0.<date>-<sha>`) or a `replace`. No tag exists for those, so the fetch can't name one.
- The label `source benthos v4.76.0` doesn't tell the user which connect version that is.
- `<category>` doesn't match `fields <kind>`: is it `cache` or `caches`?

**Rule (AD-4):**
- *`<category>` uses the same plural kinds as `fields`.*
- *A pseudo-version resolves to its commit sha. A `replace` directive is exit 2.*
- *`data` adds `connect_tag`, and the label is `source <repo>@<ref> (connect <tag>)`.*
- *A user version that is not a plain release (rc, dev, cloud or fips) is exit 2 `no matching tag`.*

### M3. "Components that need no outside service" is a judgement call, made differently in each answer

Take a bounded `run` whose input is `generate` but which holds an `aws_s3` or `redpanda` cache resource. With ambient credentials or a localhost broker, it reaches the user's systems. AD-16 forbids that but gives no test for it. **Rule:** use the H2 list. *Explain's own config may include no component on `outside-services.md`, and `rpcn_check run` refuses (exit 2) a config whose components appear on it when it is called with `--isolated`, which explain always passes.* The check then sits in the script, not in the model.

### M4. Binary-reported prose outranks source

Field and component descriptions come from `fields`/`list`, so they carry the `binary <version>` label, the highest rank. But they are doc prose compiled into the binary. One example: the `redpanda` cache description's advice to compact the topic. If a description contradicts the code, the description wins. **Rule:** *`binary` rank covers what the binary does or reports structurally: a component exists, a field, its type, a default, deprecation, lint output and run output. Description text ranks with docs and is labelled `binary description <version>`.*

### M5. Explain "writes no file", yet `run` needs a config file

AD-4 says `run` takes "a file as input". AD-16 says explain writes no file. One implementation writes into the user's project, another into `/tmp`, and a third skips source 1. **Rule:** *explain writes its run config only under a temp directory it creates and removes, never in the user's project. `run` accepts the config on stdin (`--config -` is still banned, so use `--config-stdin` in `rpcn_check` with its own temp file).* Pick one of these and state it.

### M6. Headless status block for a skill with no artifact and no required input

Under AD-8, `blocked` happens "iff a required check fails or a required input is missing". Explain has neither, so it is always `complete`, even with no binary, or when every claim is `not known`. `checks.lint` and `checks.tests` say nothing about the answer. The labels, which are what AD-16 guarantees, aren't in the block, so a scenario can't grade them mechanically. AD-13 scenarios are graded on "produced files" and `expect.toml`. With no files, the gate has nothing to check. **Rule (AD-8 and AD-13):**
- *Explain's block has `artifacts: []`, and the checks are `{"lint": "skipped", "tests": "skipped"}` unless it ran one.*
- *It is `blocked` iff `binary` fails.*
- *It adds `"claims": [{"text": str, "label": str}]`.*
- *An explain scenario's `expect.toml` lists required and forbidden labels and phrases, and these are graded from the block.*

### M7. No path from a contradiction back into the repo

Promotion covers "an answer that rests on source or docs alone". Nothing covers a binary run that contradicts a curated fact, which is the strongest signal there is that a fact is wrong. This joins the existing deferred item ("How `rpcn-explain` gaps reach maintainers"). **Rule:** *an answer where a higher source overrode a curated fact says so in a fixed line (`overrides curated fact <id>`), and that line is the hook the deferred item picks up.*

---

## Low

- **L1. Licence detection.** The connect repo mixes Apache-2.0 and RCL files, and explain can't tell which one a fetched file is under. Simplest rule: *explain quotes no source beyond identifiers, whatever the licence.*
- **L2. Where the index lives in a skill.** AD-9 flattens generated files to `references/generated-<kind>.json`, but `rpcn_check source` needs to know that path. State that the index is `references/generated-source-index.json` and that `source` resolves it relative to the script. Also state that only explain's `shared.txt` carries it, so `source` in any other skill exits 2 `no index`. This also backs up AD-15's ban by mechanism.
- **L3. Label strings.** `docs <URL> <date>`: the Docs MCP doesn't always return a URL. Fix the fallback (`docs mcp:<tool> <date>`). Fix the exact separators too, so evals can match the labels.
- **L4. Pin drift in existing text.** `skills/rpcn-design/references/patterns.md` line 16 says "4.100.0 and 4.117.0", while `SOURCES.md` and `caches.md` say 4.120.0. AD-16 makes pin ranges count for precedence (H1), so this drift is no longer cosmetic.
- **L5. AD-4's subcommand list is incomplete.** `links` exists in `rpcn_check.py` and `SCHEMA.md` but not in AD-4's list. The AD-16 amendment edits that line without adding it.
- **L6. Proof wording.** AD-15's "the same at both pins" is satisfied by two endpoints. Either say the tier asserts only the two pins, or require the code path to be unchanged across every tag in the range (`git log -- <path>` between the tags). H1 makes this matter.
