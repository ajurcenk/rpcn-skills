---
tracker_id: ""
type: epic
title: "Component questions"
parent: initiative-rpcn-skills
covers: [R23]
sources: []
companions: [_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md]
after: []
refined: false
risk: medium
---

# Component questions

## Description

A developer can ask about Redpanda Connect components ("can the `redpanda` cache back a `dedupe`?", "which cache survives a restart?", "what does `drop_on_err` do?") and get an answer from a new skill, `rpcn-explain`. The answer is checked against their installed binary, the curated shared facts and the RPCN source at their binary's version, and never comes from model memory (initiative R23, architecture AD-16).

## Outcome

Developers get component answers they can trust, each claim labelled by how it is known; the signal is R23's eval check.

## Done when

- `rpcn-explain` installs through `npx skills` and answers component questions from the binary, the curated facts and `rpcn_check source` at the user's tag, labelling every claim.
- `rpcn_check source` and the per-pin source index ship, with offline CI tests and a pin-roll coverage check.
- The siblings' "Not for" and "Next" lines name `rpcn-explain` (AD-9), every description stays at or under 1,024 characters, and every SKILL.md at or under 4,803.
- Trigger, miss and answer evals pass in the eval record, including the `redpanda` cache and `dedupe` question.

## Boundaries

- In: `rpcn-explain`, `rpcn_check source`, `generated/source-index.json`, sibling description edits, evals.
- Out: designing, writing, testing or changing pipelines (rpcn-design, rpcn-author, rpcn-test); Bloblang functions and methods in the source index (Deferred in the spine); runs against the user's brokers or services without asking.
- Touch point: `raw.githubusercontent.com` for `redpanda-data/connect` and `redpanda-data/benthos` at the user's tag; owner: epic-component-questions.

## References

- parent — `_bmad-output/initiative-rpcn-skills/initiative-rpcn-skills.md`, section Requirements (R23)
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`: AD-2, AD-4, AD-9, AD-10, AD-11, AD-13, AD-15, AD-16

## Notes

- Waits on epic-release-sync because: it needs the facts-only shape and outside-services list (story 4.10), and the gen_refs and pin-roll job that the source index extends.
- Open question: how `rpcn-explain` gaps reach maintainers (an eval case, an issue or a log); settled when the epic is refined (spine Deferred).
- Decision (2026-12-05, user): written thin; refined and sliced when epic 4 closes.
