---
id: 36
type: story
title: "rpcn-test names an admin connector list as a cause of an unrecognised component"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: low
---

# rpcn-test names an admin connector list as a cause of an unrecognised component

## Description

When a component type "was not recognised" on one host but the same config runs elsewhere, the cause is often `/etc/redpanda/connector_list.yaml`: an `allow` list that omits the component, or a `deny` list that names it, removes it from that instance. rpcn-test's lint diagnosis has no such cause today and would point at the version or the build. The latest Redpanda Connect plugin added this check.

This story adds the cause to rpcn-test's lint errors: name the file, say it is an administrator's restriction, and propose asking whoever manages it, never editing or removing it and never reinstalling Connect. rpcn-test reads the file only if it exists and the user's request allows reading it.

Verify: a scenario with a fixture lint error "was not recognised" and a fixture connector list checks the report's cause and that the list is unchanged; a smoke run of the rpcn-test lint scenarios, then an eval record.

## References

- plugin — https://github.com/redpanda-data/connect/tree/2f36f186ee340d0ccb4bf5ef7600ad3aacced663/.claude-plugin/plugins/redpanda-connect/skills/pipeline-assistant/SKILL.md, "Repairing Existing Configurations", "Diagnose"
- skill — `skills/rpcn-test/references/lint-errors.md`

## Notes

- Source: the latest Redpanda Connect Claude plugin (redpanda-data/connect `main`, plugin commit 2f36f186e, 2026-12-17), compared with the rpcn skills on 2026-12-30. The benchmark arm `connect-plugin` in `../rpcn-test-skills/arms.toml` still points at an older clone (2026-10-08) without this rule.
- Open question: the list's format and whether it exists on 4.100.0 (check the source at both pins, AD-15).
