---
id: 26
type: story
title: "rpcn-explain links a source claim to the lines that show it"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
---

# rpcn-explain links a source claim to the lines that show it

## Description

A `[source …]` claim in an rpcn-explain answer cites the fetched file as (`<repo>`, `<path>`). To check that claim, the user has to open the file at the right tag and look through it for the code. This story gives each source claim a link to the file at that tag and the lines that show it, for example `https://github.com/redpanda-data/connect/blob/v4.123.0/<path>#L120-L135`. A claim that the cited lines don't support then shows in one click. `rpcn_check source` returns the file's text with no line numbers today, so the model can't cite a line range it has checked. The story has `source` return line numbers, or a form of the text that carries them. The skill then cites only lines it was given.

Verify: `rpcn_check` tests cover the new line data on both pins, from local fixtures with no network. Then a smoke run passes the scenarios that read source (`rpcn-explain__source_only`, `fact_beats_source`, `dedupe_redpanda`, `send_timing_redpanda`, `ttl_redpanda`, `no_network`, `not_indexed`), with a check that each `[source …]` claim carries a `blob/<tag>/<path>#L…` link. Then an eval record passes, and the validator's size caps hold.

## References

- book — https://learning.oreilly.com/library/view/agent-skills/0642572327590/ch07.html, Agent Skills (Lucas Soares), chapter 7, "Question-Bound Reports"
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-4 and AD-16

## Notes

- Source: chapter 7 of the book above, checked against rpcn-explain on 2026-12-24.
- Open question: the shape of the line data: numbered lines in `data.text`, or a separate field. Either changes the `source` envelope (AD-4), so the spine needs a line, settled with Winston.
- Open question: how the link is built. The model can write it from `data.repo`, `data.tag` and `data.path`, or `rpcn_check` can return a ready `blob_url`, which gives the model less to get wrong. Recommended: return it from `rpcn_check`.
- Open question: an RCL file (story 23). A link to the lines is not reuse of the file's text, so it is allowed for every licence. Confirm when this is refined.
- Open question: a claim built from several places in one file. Allowed: one link per range, or only the narrowest range that shows the claim.
- The shared `rpcn_check` changes, so every skill's hash changes and its eval record runs every scenario.
