---
id: 33
type: story
title: "rpcn-design names the risks of a CDC input in the design note"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: high
---

# rpcn-design names the risks of a CDC input in the design note

## Description

A design whose input is a change data capture input (`postgres_cdc`, `mysql_cdc`, `oracledb_cdc`, `microsoft_sql_server_cdc`, `salesforce_cdc`) gets no CDC-specific warning from rpcn-design today; no rpcn skill mentions CDC at all. The latest Redpanda Connect plugin added a `cdc-operations` skill with the checks to make before starting or backfilling such an input, because these inputs act on production databases and keep a stream position that cannot be rebuilt. Several of those checks are design-time facts, for example:

- `mysql_cdc`: a snapshot starts with `FLUSH TABLES <tables> WITH READ LOCK`, which waits for open transactions and queues other sessions behind it;
- `microsoft_sql_server_cdc`: two pipelines whose built-in checkpoint tables share a schema (default `rpcn`) overwrite each other's checkpoints;
- `postgres_cdc`: a table backfills only if it is in the publication, has a primary key of a supported type, and (partitioned) the publication publishes via the root;
- `oracledb_cdc`: tables owned by a `C##` user are never discovered;
- `salesforce_cdc`: the checkpoint holds every topic's replay position; losing it with `replay_preset: latest` loses the changes in between.

This story has rpcn-design write, for a CDC input, a short "CDC risks" item in the note: the facts that apply to that input, each as intent or a `[non-blocking]` open decision, and the actions that stay with the user (schema changes, ending sessions, checkpoint resets). It never connects to a database.

Verify: each fact is proved on 4.100.0 and 4.123.0 where the binary or the source can show it (AD-15, a SOURCES.md row; `rpcn-explain`'s source index for the CDC inputs), or is dropped. New scenarios for one CDC input per kind of risk check that the note names it, and that a non-CDC design gets no CDC item. Then a smoke run of the rpcn-design pattern scenarios and an eval record.

## References

- plugin — https://github.com/redpanda-data/connect/tree/2f36f186ee340d0ccb4bf5ef7600ad3aacced663/.claude-plugin/plugins/redpanda-connect/skills/cdc-operations/SKILL.md, "General Rules" and one section per input
- skill — `skills/rpcn-design/references/patterns.md` and `note-writing.md`
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-15 and AD-16

## Notes

- Source: the latest Redpanda Connect Claude plugin (redpanda-data/connect `main`, plugin commit 2f36f186e, 2026-12-17), compared with the rpcn skills on 2026-12-30. The benchmark arm `connect-plugin` in `../rpcn-test-skills/arms.toml` still points at an older clone (2026-10-08) without this rule.
- Risk high: a CDC input that is started wrongly can stall a production database or lose changes, and a note that misstates a fact makes that more likely. Check beyond the criteria: each fact's SOURCES.md row cites the input's source at both pins.
- Open question: whether the facts live in a curated file (like `caches.md`), shared with rpcn-explain (AD-2), or in rpcn-design only.
- Open question: which facts depend on the version; some inputs are newer than 4.100.0 (check `list inputs` on both pins).
- Follow-up: story 34 covers rpcn-author and rpcn-test.
