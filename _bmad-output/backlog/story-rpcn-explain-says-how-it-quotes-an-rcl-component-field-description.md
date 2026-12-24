---
id: 23
type: story
title: "rpcn-explain says how it quotes an RCL component's field description"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
---

# rpcn-explain says how it quotes an RCL component's field description

## Description

Two rpcn-explain references conflict for a component under the Redpanda Community License (retro F12). `skills/rpcn-explain/references/answer.md` says to quote the first line of a field's description from `fields` under `[binary]`. `skills/rpcn-explain/references/source.md` forbids reusing any phrase of an RCL file's text, and for an RCL component that description is a string inside the file (the `mongodb` fixture's "The field in the document that is used as the key."). Neither says which rule wins. This story settles it in one of the two references and points the other at it.

Verify: a smoke run passes `rpcn-explain__fact_beats_source` and `rpcn-explain__dedupe_redpanda` (retro A2), plus any scenario changed for the chosen rule; then an eval record passes, and the validator's size caps hold.

## References

- retrospective — `_bmad-output/initiative-rpcn-skills/tickets/epic-component-questions/epic-component-questions-retrospective.md`, finding F12 and action A5
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-16

## Notes

- Decision (2026-12-24, user): split from story 16, which keeps the rpcn-design rule.
- Open question: which wins for an RCL component, quoting the `fields` description (it is what the binary prints to anyone who runs `fields`) or paraphrasing it as `source.md` says? Settle with the user when this is refined.
- It changes `skills/rpcn-explain/` only, so its scoped record re-runs the scenarios that install rpcn-explain.
