---
id: 34
type: story
title: "rpcn-author and rpcn-test guard a CDC pipeline"
parent: none
covers: []
after: [33]
assignee: ""
refined: false
hitl: false
risk: medium
---

# rpcn-author and rpcn-test guard a CDC pipeline

## Description

After story 33 the design note names a CDC input's risks. rpcn-author and rpcn-test still have no CDC rule. This story has rpcn-author write a CDC pipeline that keeps those risks out of the config (for example, a checkpoint table in its own schema for `microsoft_sql_server_cdc`, no `stream_snapshot` change without the note saying so), and has rpcn-test's report list, for a CDC pipeline, what it cannot check offline (the publication, key types, open transactions) as items for the user.

Verify: scenarios with a CDC design note check the pipeline and the report; a smoke run of the rpcn-author and rpcn-test scenarios, then an eval record.

## References

- plugin — https://github.com/redpanda-data/connect/tree/2f36f186ee340d0ccb4bf5ef7600ad3aacced663/.claude-plugin/plugins/redpanda-connect/skills/cdc-operations/SKILL.md
- ticket — `_bmad-output/backlog/story-rpcn-design-names-the-risks-of-a-cdc-input-in-the-design-note.md` (story 33)

## Notes

- Source: the latest Redpanda Connect Claude plugin (redpanda-data/connect `main`, plugin commit 2f36f186e, 2026-12-17), compared with the rpcn skills on 2026-12-30. The benchmark arm `connect-plugin` in `../rpcn-test-skills/arms.toml` still points at an older clone (2026-10-08) without this rule.
- Never: connect to a database, run a snapshot, or change a checkpoint. The plugin's rule "explain the effect and ask first" applies to the user, not to an action the skills take.
