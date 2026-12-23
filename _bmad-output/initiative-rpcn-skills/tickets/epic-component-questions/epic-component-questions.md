---
tracker_id: ""
type: epic
title: "Component questions"
parent: initiative-rpcn-skills
covers: [R23]
sources: []
companions: [_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md]
after: []
refined: true
risk: medium
status: done
---

# Component questions

## Description

A developer can ask about Redpanda Connect components ("can the `redpanda` cache back a `dedupe`?", "which cache survives a restart?", "what does `drop_on_err` do?") and get an answer from a new skill, `rpcn-explain`. The answer is checked against their installed binary, the curated shared facts and the RPCN source at their binary's version, and never comes from model memory (initiative R23, architecture AD-16).

## Outcome

Developers get component answers they can trust, each claim labelled by how it is known; the signal is R23's eval check.

## Requirements

- R1 (parent R23; AD-16): `rpcn-explain` answers a component question from the user's binary and the curated facts. It labels every claim (`binary <version>`, `curated fact <low>–<high>`, `not known`), writes nothing in the project, and installs through `npx skills`. A `not known` claim names what would settle it and offers a ready-to-paste GitHub issue text, which the user may file. It is met by a headless scenario on "can the `redpanda` cache back a `dedupe`?": the answer says `redpanda` lets every repeat through, recommends no `ristretto`, carries both labels, and `artifacts` is empty.
- R2 (parent R23; AD-4, AD-11): `rpcn_check source <category> <name>` and `source --path <repo> <path>` return the file at the user's tag, from a per-pin generated `source-index.json`, with AD-4's tag and fetch rules. It is met by offline CI tests on both pins and the gen_refs drift check.
- R3 (parent R23; AD-11, AD-14): the pin-roll job fails when a listed component has no index entry, or an entry's path is missing at the new tag. It is met by pin_roll tests.
- R4 (parent R23; AD-16): when the binary and the facts don't settle a question, `rpcn-explain` reads the component's source at the user's tag, plus at most 5 more files by `--path`.
  - Those claims are labelled `source <repo> <tag>`.
  - A fact outside its range ranks below source, and the answer says which source won a conflict.
  - A Redpanda Community License file is never quoted beyond identifiers.

  It is met by a scenario on a question only source settles.
- R5 (parent R23; AD-16): a check that would touch the user's brokers, databases or cloud stores is offered with its exact config and never run unasked. With no network, the answer comes from the binary and the facts, and names what it could not check. It is met by a scenario for each.
- R6 (parent R23; AD-9, AD-16): every sibling's "Not for" and "Next" name `rpcn-explain`, and a sibling that can't settle a component's behaviour records an open question naming it. It is met by the validator (descriptions at or under 1,024 characters, SKILL.md at or under 4,803) and by trigger-gate misses: design, author and test requests stay with their skills.
- R7 (parent R23; AD-13): the evals hold trigger cases for component questions, misses, and answer cases graded by an `[answer]` table (`must_match`, `must_not_match`, `labels_required`). They include "Does the Redpanda cache support TTL?", "When does the Redpanda cache send data to the topic?" and a reworded question that names no component (Notes). It is met by a passing eval record.
- R8 (parent R23; AD-15): when the `redpanda` cache's `set`, `add` and `delete` produce to the topic (sent at once or buffered, acknowledged before the call returns, a tombstone on delete) is a curated fact, proved on 4.100.0 and the newest pin, with a `SOURCES.md` row. It is met by the validator's facts rules.

## Constraints

- AD-9 caps hold: every description at or under 1,024 characters, every SKILL.md at or under 4,803. rpcn-test has 7 characters of description room and 6 of SKILL.md room; rpcn-design 63 and 18; rpcn-author 102 and 22.
- Agent sessions run on the newest pin, and checks run on both pins. Eval records run 2 times per case, and CI has no Claude credentials.
- Source is fetched only through `rpcn_check source`. `rpcn-explain` never writes to the user's project or the repo.
- The Redpanda Docs MCP is not called in v1.

## Done when

- `rpcn-explain` installs through `npx skills` and answers component questions from the binary, the curated facts and `rpcn_check source` at the user's tag, labelling every claim.
- `rpcn_check source` and the per-pin source index ship, with offline CI tests and a pin-roll coverage check.
- The siblings' "Not for" and "Next" lines name `rpcn-explain` (AD-9), every description stays at or under 1,024 characters, and every SKILL.md at or under 4,803.
- The `redpanda` cache's produce timing is a curated fact proved on both pins.
- Trigger, miss and answer evals pass in the eval record, including the `redpanda` cache and `dedupe` question, and CI is green.

## Boundaries

- In: `rpcn-explain`, `rpcn_check source`, `generated/source-index.json`, sibling description edits, evals.
- Out: designing, writing, testing or changing pipelines (rpcn-design, rpcn-author, rpcn-test); Bloblang functions and methods in the source index (Deferred in the spine); runs against the user's brokers or services without asking; the Redpanda Docs MCP source tier (a later story); a code-search aid (deferred, Notes).
- Touch point: `raw.githubusercontent.com` for `redpanda-data/connect` and `redpanda-data/benthos` at the user's tag; owner: epic-component-questions.

## References

- parent — `_bmad-output/initiative-rpcn-skills/initiative-rpcn-skills.md`, section Requirements (R23)
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`: AD-2, AD-4, AD-5, AD-8, AD-9, AD-10, AD-11, AD-12, AD-13, AD-14, AD-15, AD-16

## Notes

- Waits on epic-release-sync because: it needs the facts-only shape and outside-services list (story 4.10), and the gen_refs and pin-roll job that the source index extends.
- Decision (2026-12-17, user): gaps reach maintainers through the reply: a `not known` claim names what would settle it and offers a ready-to-paste GitHub issue text. No local log, never filed automatically. Maintainers turn reported gaps into eval cases and fact stories.
- Decision (2026-12-05, user): written thin; refined and sliced when epic 4 closes.
- Refinement input (2026-12-17, user): answer evals to add with the `[answer]` table:
  - "Does the Redpanda cache support TTL?": `must_match` no per-key TTL, and that the topic's retention (or compaction) decides how long a key stays; `labels_required` `binary` (no TTL field in `fields caches redpanda`) and `curated fact` (`redpanda-cache-reads-the-whole-partition`, `redpanda-cache-sets-no-topic-config`).
  - "When does the Redpanda cache send data to the topic?": the `add` writing a record is a `curated fact` (`dedupe-redpanda-lets-repeats-through`); the timing (sent at once on each `set`/`add` or buffered, acknowledged before the call returns, whether `delete` writes a tombstone) must be labelled `source connect <tag>` or `not known`, never guessed.
  - A reworded miss case that names no component ("which cache writes to Kafka, and when?"), to measure whether a code-search aid is needed.
- Refinement input (2026-12-17, user): candidate fact for a maintainer story (AD-15, source reading allowed: `redpanda` is on the outside-services list): when the `redpanda` cache's `set`, `add` and `delete` produce to the topic (synchronous or buffered, acked before return, tombstone on delete), from connect `internal/impl/kafka/cache_redpanda.go` at the newest pin, proved on 4.100.0 and the newest pin with a `SOURCES.md` row.
- Decision (2026-12-17, user): no code-search aid story now. Deferred until the no-component miss case in the evals has a measured result. The option is whether a later story adds an optional code-search aid for `rpcn-explain` (a per-pin SQLite FTS5 index beside `source-index.json`, `sqlite-vec` embeddings only if needed, served through an optional MCP tool that returns paths and identifiers, never code text). Decide from the miss rate the evals above measure; hosting it in the VS Code extension is that project's call.
- Decision (2026-12-17, user): the tracer answers from the binary and the curated facts only, with no source reading.
- Decision (2026-12-17, user): the sibling "Not for"/"Next" edits keep the AD-9 caps. rpcn-test's description is trimmed, and SKILL.md "Next" detail moves to references where room is short. The exact wording is left to that story.
- Decision (2026-12-17, user): the Redpanda Docs MCP tier is out of v1, because evals can't rely on it. It is a later story, after the evals.
- Decision (2026-12-17, user): the `redpanda` cache produce-timing fact is a story in this epic, before the evals. It is placed after story 4 in build order, but needs only 4.10, because the maintainer does the source reading themselves.
- Decision (2026-12-17, user): the tracer is story 1 (the riskiest path: a new skill, its labels and installing it). There are two lanes: the skill (1, 4, 5, 7, 8) and the tooling (2, 3); story 4 joins them, and story 6 changes facts only.
- Decision (2026-12-17, user): one eval record per push batch. Batch A is 1; B is 2 and 3; C is 4, 5 and 6; D is 7 and 8. Stories in a batch are built back to back and pushed together.
- Decision (2026-12-17, user): story 5 owns the no-network simulation, an `EVAL_`-prefixed override that points `rpcn_check source` at an unreachable address, with a one-line spine note.
- Decision (2026-12-17, user): "What is Bloblang?" stays a miss for every `rpcn-*` skill. It is a language question, not a component question.
- Decision (2026-12-17, user): the architecture spine is updated before story 1 starts: R23 in the capability map, the gap decision, and the Docs MCP out of v1.
- Decision (2026-12-18, user): story 7 adds the design-time check, version A. When rpcn-design's interactive question round meets a component question that no fact or binary call settles, it offers "Check with rpcn-explain first". On that pick it writes a draft note with a `[blocking]` open decision holding the exact question, and a Next naming rpcn-explain. A re-run settles the decision from rpcn-explain's labelled answer, and a `not known` answer stays blocking. Headless, it makes no offer, and the `[blocking]` decision names rpcn-explain. Design never calls rpcn-explain itself: version B (design invoking it) is declined for now.
- Decision (2026-12-21, user): story 5 keeps rpcn-explain read-only. AD-16's bounded `run` on a temporary config is not added, and the skill has no Write tool. A behaviour only a run would settle is `not known`, with the run offered as config for the user. A bounded run can be its own later story if the evals show a need.
- Result (2026-12-22, batch D record `evals/results/2026-12-22-25f8a75d4779.json`): the ungated reworded case `rpcn-explain__reworded_kafka_cache` ("Which Redpanda Connect cache writes to Kafka, and when do its writes reach the topic?", no component named) passed 2/2. It passed 2/2 in the earlier batch D run and 2/2 in the smoke run too, so 6 of 6 across today. rpcn-explain found the `redpanda` cache from `rpcn_check list caches`, judging from the component names (it said so), then answered the timing from the curated fact `redpanda-cache-writes-wait-for-the-produce`. The binary's component list was enough, so no code-search aid is needed for this kind of question yet. The deferred code-search decision stays deferred.
- Decision (2026-12-23, user): epic 9 is done. All 9 stories are done. The retrospective (`epic-component-questions-retrospective.md`, verdict accepted-with-open-items) checked R1–R8 and Done when against the evidence. Its open items are tracked outside this epic:
  - A1 and A3 are built: test project commit `4ed7a18`, local.
  - A2 and A7 are adopted as process rules. A plan that edits a skill's references smoke-runs that skill's existing scenarios exercising the edited rule. A thorough review of the whole epic diff runs before the closing story's record.
  - A4: backlog story 14 (an eval record per skill) waits on an AD-13 / AD-14 decision with the architect.
  - A5: backlog story 16.
  - A6: backlog story 17.
