---
id: 10
type: story
title: "The deprecated-component check matches category and name"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: low
---

# The deprecated-component check matches category and name

## Description

The validator's deprecated scan (epic 4, story 4.3) blocks a name if it is deprecated or removed in any category. In today's index, `sql` is a stable cache but deprecated as an output and a processor, and `jira` and `parquet` are stable inputs but deprecated processors. So a reference that writes `` `sql` `` for the cache fails CI, and story 4.10 had to work around it in prose. This story makes the scan block a name only where its category is known and the component is deprecated or removed there. A YAML key under a category's section has a known category; a backticked name with no category falls back to today's rule. It changes `tools/` only.

## Requirements

Verify: validator tests show:
- `sql:` under `cache_resources` passes;
- `sql:` under `output` fails;
- a bare `` `kafka` `` still fails;
- the two "Kafka Connect" negatives still pass;
- today's tree passes.

## References

- retrospective — _bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync-retrospective.md, Finding F2; Action items A5
- parent — _bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync.md, Requirements R2

## Notes

- Decision (2026-12-16): one of A5's four stories (user: "Start the next step").
