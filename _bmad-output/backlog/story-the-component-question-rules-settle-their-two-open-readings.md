---
id: 16
type: story
title: "The component-question rules settle their two open readings"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
---

# The component-question rules settle their two open readings

## Description

The epic 9 retrospective found two rules that can each be read two ways, plus three behaviours that no scenario covers (retro A5; F8, F9 and F12):

- **rpcn-design's stated-intent rule.** `references/questions.md` says a behaviour the request "states as intent" is never a component question. Yet "each key must expire 24 hours after it is written" is intent, and it still needs a `[blocking]` question on `nats_kv` (scenarios `unsettled_headless`, `check_explain_offer`). Reword the rule: the wanted outcome is intent, and the question is whether the chosen component delivers it, open only when nothing settles it. Give one example on each side ("logged and dropped" is not a question; TTL on `nats_kv` is).
- **rpcn-explain's quoting rule for RCL components.** `references/answer.md` says to quote the first line of a field's description from `fields` under `[binary]`. `references/source.md` forbids reusing any phrase of an RCL file, and for an RCL component that description is a string in the file. Say which rule wins.
- **Scenarios:**
  - a headless design whose request relies on a component behaviour without naming it;
  - the `[non-blocking] … (ask rpcn-explain) Picked:` branch, with the note ready;
  - `rpcn-design__ask_first` gaining no `Component` ask.

Verify: the test project's new and changed scenarios pass a smoke run. Per retro A2, so do rpcn-design's existing scenarios that exercise the reworded rule (`headless_drop`, `pattern_*`, `chain_batching`, `check_explain_*`, `unsettled_headless`), and rpcn-explain's `fact_beats_source` and `dedupe_redpanda`. Then an eval record passes, and the validator's size caps hold.

## References

- retrospective — `_bmad-output/initiative-rpcn-skills/tickets/epic-component-questions/epic-component-questions-retrospective.md`, findings F8, F9, F12 and action A5
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-16 and AD-8

## Notes

- Decision (2026-12-23, user): opened from the epic 9 retro's A5. It changes `skills/`, so it needs an eval record. It can share one with the next story that touches `skills/`.
- rpcn-design's SKILL.md has 6 characters of room (4,797 of 4,803), so the rewording lives in `references/questions.md`.
