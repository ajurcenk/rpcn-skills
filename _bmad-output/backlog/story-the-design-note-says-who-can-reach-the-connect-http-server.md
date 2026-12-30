---
id: 35
type: story
title: "The design note says who can reach the Connect HTTP server"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
---

# The design note says who can reach the Connect HTTP server

## Description

Every Redpanda Connect process runs an HTTP server (metrics, ready and ping endpoints) that listens on `0.0.0.0:4195` with no authentication unless `http.address` or `http.basic_auth` says otherwise. In streams mode, `--bind-http` adds endpoints that accept pipeline configuration and run it. No rpcn skill mentions the server. The latest Redpanda Connect plugin has a rule to secure the server before the streams API is turned on, and its S3 pipeline in the 2026-12-30 test plan set `http.address` explicitly.

This story has rpcn-design add one line to the note's security or deployment part: the server's address and whether it is reachable beyond the host, with a `[non-blocking]` pick (for example `127.0.0.1:4195`, or `basic_auth`) when the request says nothing. rpcn-author writes the pick into `http`. Streams mode is out of scope unless the request uses it, in which case the note blocks on how the API is secured.

Verify: the defaults and fields are proved on 4.100.0 and 4.123.0 (AD-15). Scenarios check the note line and the `http` section; a smoke run of the rpcn-design and rpcn-author scenarios, then an eval record.

## References

- plugin — https://github.com/redpanda-data/connect/tree/2f36f186ee340d0ccb4bf5ef7600ad3aacced663/.claude-plugin/plugins/redpanda-connect/skills/pipeline-assistant/SKILL.md, "Security Requirements (Critical)", "Secure the HTTP server before you turn on the streams API"
- test run — `../rpcn-test-skills/runs/20261230-140608/rpcn-design__designer_s3_build/connect-plugin/` (its `http.address` setting)

## Notes

- Source: the latest Redpanda Connect Claude plugin (redpanda-data/connect `main`, plugin commit 2f36f186e, 2026-12-17), compared with the rpcn skills on 2026-12-30. The benchmark arm `connect-plugin` in `../rpcn-test-skills/arms.toml` still points at an older clone (2026-10-08) without this rule.
- Open question: whether the default pick is a change to every design note (and so to every rpcn-design scenario), or only when the request says the pipeline is deployed beyond one host.
- Open question: whether this changes the design note format (AD-6); settle with Winston.
