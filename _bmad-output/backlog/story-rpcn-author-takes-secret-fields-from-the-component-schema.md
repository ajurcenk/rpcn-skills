---
id: 37
type: story
title: "rpcn-author takes secret fields from the component schema"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: low
---

# rpcn-author takes secret fields from the component schema

## Description

rpcn-author makes a field `${NAME}` with no default when it judges the field a secret, password, token or address (`pipeline-files.md`). The binary's component schema marks secret fields itself; the latest Redpanda Connect plugin reads them from the schema (`<secret_fields>`) and asks the user for the variable name. This story has rpcn-author take the secret fields from the schema as well as its own judgement, so a secret field with an unusual name is never written inline.

Verify: `rpcn_check fields` reports which fields are secret on 4.100.0 and 4.123.0 (a change to the shared checker if it doesn't, AD-4); a scenario with a component whose secret field has a non-obvious name checks the pipeline; then an eval record.

## References

- plugin — https://github.com/redpanda-data/connect/tree/2f36f186ee340d0ccb4bf5ef7600ad3aacced663/.claude-plugin/plugins/redpanda-connect/skills/pipeline-assistant/SKILL.md, "When encountering sensitive fields"
- skill — `skills/rpcn-author/references/pipeline-files.md`

## Notes

- Source: the latest Redpanda Connect Claude plugin (redpanda-data/connect `main`, plugin commit 2f36f186e, 2026-12-17), compared with the rpcn skills on 2026-12-30. The benchmark arm `connect-plugin` in `../rpcn-test-skills/arms.toml` still points at an older clone (2026-10-08) without this rule.
