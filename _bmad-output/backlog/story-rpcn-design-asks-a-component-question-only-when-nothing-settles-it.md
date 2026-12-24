---
id: 16
type: story
title: "rpcn-design asks a component question only when nothing settles it"
parent: none
covers: []
after: []
assignee: ""
refined: true
hitl: false
risk: medium
---

# rpcn-design asks a component question only when nothing settles it

## Description

`skills/rpcn-design/references/questions.md` ("A component question nothing settles") says a behaviour the request "states as intent" is never a component question. That sentence is read two ways (retro F8). "Each key must expire 24 hours after it is written" is intent, yet it rightly needs a `[blocking]` question on `nats_kv` (`unsettled_headless`, `check_explain_offer`). And requests whose intent a pattern already settles still get one.

In the 2026-12-24 full record, rpcn-design wrote a `[blocking] … (ask rpcn-explain)` item in one of two runs of each of two chain scenarios, so the note stayed `draft` and step 1 ended `blocked`:
- `chain_ordering`: the request asks that a customer's orders keep their order; pattern 6 settles that as intent plus a `max_in_flight: 1` recommendation. The run asked whether `max_in_flight: 1` keeps the order.
- `chain_batching`: the request asks that failed writes go to the DLQ; pattern 1 settles that through `fallback`. The run asked whether a failed batch reaches the DLQ as 100 messages or one, a form the request never states.

This story rewords the rule so that the outcome the request wants is intent, and the only question is whether the chosen component delivers it. It also adds the scenarios retro F9 found missing. It changes rpcn-design only, so its scoped record is story 14's one-skill proof.

## Requirements

1. **The wanted outcome is intent**
   **Given** a request that states an outcome ("failures are logged and dropped", "keep each customer's orders in order", "failed writes go to the DLQ")
   **When** rpcn-design writes the note
   **Then** the outcome is written as intent, in the request's words, in its section

2. **A settled outcome is no question**
   **Given** an outcome that Steps 3 and 4 (`list`, `fields`), a `caches.md` entry or a `patterns.md` entry (its Note and Basis) already settle, such as ordering by pattern 6 or a DLQ by pattern 1
   **When** rpcn-design writes Open decisions
   **Then** there is no `(ask rpcn-explain)` item about it, and the note can be `ready`
   **And** a pattern's Note is written as that pattern says, claiming nothing beyond its Basis

3. **An unsettled delivery is a blocking question**
   **Given** an outcome the request states or relies on, delivered by a chosen component, that nothing in criterion 2 settles (TTL on a `nats_kv` cache)
   **When** rpcn-design writes Open decisions
   **Then** it is `[blocking] <the exact question>? (ask rpcn-explain).` and the note is `draft`, as today

4. **A detail the request never states is at most non-blocking**
   **Given** a component behaviour the request does not state, and the design holds either way (the form a failed batch takes in the DLQ)
   **When** rpcn-design writes Open decisions
   **Then** it is either absent or `[non-blocking] <the exact question>? (ask rpcn-explain) Picked: <the pick>.`, and the note stays `ready`

5. **One example on each side**
   **Given** `questions.md`'s rule
   **When** it is read
   **Then** it names one outcome that is no question ("logged and dropped") and one that is (TTL on `nats_kv`)

6. **New scenarios** (in `../rpcn-test-skills`, retro F9)
   - a headless design whose request relies on a component behaviour without naming it, which gets a `[blocking]` question and a `draft` note;
   - a headless design that reaches the `[non-blocking] … (ask rpcn-explain) Picked:` branch, with the note `ready`;
   - `rpcn-design__ask_first` gains no `Component` ask (its expect.toml checks it).

Verify:
- A smoke run passes the new and changed scenarios, and (retro A2) the existing ones that exercise the rule: `headless_drop`, `pattern_*`, `chain_batching`, `chain_ordering`, `check_explain_*` and `unsettled_headless`.
- Before the record, `uv run tools/run_evals.py --plan` is shown to the user. It lists only scenarios that install rpcn-design (and the ungated ones) to run, and carries the rest from the 2026-12-24 full record.
- A scoped eval record then passes and covers every skill (story 14, criterion 9).

## Constraints

- Only `skills/rpcn-design/` changes. Its SKILL.md has 6 characters of room (4,797 of 4,803), so the wording lives in `references/questions.md` (and `patterns.md` only if a pattern's Note needs it).
- Agent sessions run on the newest pin; checks run on both pins.

## Boundaries

- Must not change: the four asks (failure target, delivery, ordering, duplicates) and their rounds.
- Must not change: a `[blocking]` component question in interactive mode is still round 1's `Component` ask, with the same options.
- Must not change: rpcn-design never calls rpcn-explain itself, and never states a behaviour from memory.
- Must not change: rpcn-author's and rpcn-explain's references.

## References

- retrospective — `_bmad-output/initiative-rpcn-skills/tickets/epic-component-questions/epic-component-questions-retrospective.md`, findings F8, F9 and action A5
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-16, AD-8 and AD-13
- evidence — `evals/results/2026-12-24-25f8a75d4779-full.failed-105051.json` (gitignored) and `../rpcn-test-skills/runs/20261224-102749/`, `rpcn-design__chain_ordering` run 2 and `rpcn-design__chain_batching` run 1
- story — `_bmad-output/backlog/story-an-eval-record-re-runs-only-the-scenarios-a-change-touched.md`, criterion 9

## Notes

- Decision (2026-12-23, user): opened from the epic 9 retro's A5. It changes `skills/`, so it needs an eval record.
- Decision (2026-12-24, user): story 16 is split. This story keeps id 16 and the rpcn-design rule; rpcn-explain's quoting rule for RCL components moves to story 23.
- Decision (2026-12-24, user): criteria approved.
