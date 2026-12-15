---
id: 8
type: story
title: "rpcn-author writes a pipeline that lints clean with no env vars set"
parent: none
covers: []
after: []
assignee: ""
refined: true
hitl: false
risk: medium
---

# rpcn-author writes a pipeline that lints clean with no env vars set

## Description

In run 2 of `rpcn-design__newcomer_e2e` in the 4.122.0 record (2026-12-10, `evals/results/2026-12-10-138f07b65827.failed-163508.json`), the run went like this:
1. The design note named `consumer group ${CONSUMER_GROUP}`.
2. rpcn-author wrote `consumer_group: ${CONSUMER_GROUP}`, and lint failed with "a consumer group is mandatory when not using explicit topic partitions".
3. rpcn-author then wrote a made-up `lint.env` setting `CONSUMER_GROUP` and linted again with it, which passed.
4. rpcn-test linted the file as it stands, and it failed.

An unset `${NAME}` lints as empty, while `${NAME:default}` lints as its default (checked by hand on 4.100.0 and 4.123.0). This story makes rpcn-author give such a field a value lint accepts, and lint only the file as it stands. It lands on the 4.123.0 pin-roll branch, so one record covers both.

## Requirements

Verify:
- A binary test on both pins proves the env-var lint fact, and it has a `SOURCES.md` row.
- A scenario in the local test project passes 2/2: its design note names `${CONSUMER_GROUP}`, and the pipeline lints clean with no env vars set.
- The shared eval record passes.

1. **A field lint needs gets a value it accepts**
   **Given** a field whose value comes from an env var, and lint fails because the unset var reads as empty
   **When** rpcn-author fixes the lint error
   **Then** the field becomes `${NAME:default}` with a non-secret default, or an inline value, and lint passes with no env var set
   **And** a secret, password or token never gets a default

2. **Lint checks the file as it stands**
   **Given** a lint error that a set env var would hide
   **When** rpcn-author lints
   **Then** it never writes an env file or sets env values to make lint pass

3. **The fact is proved** (AD-15)
   **Given** a pipeline with `consumer_group: ${NAME}` and one with `${NAME:default}`
   **When** each is linted on 4.100.0 and on the newest pin, with `NAME` unset
   **Then** the first fails with the consumer-group error, and the second passes

## Constraints

- rpcn-author's SKILL.md has 22 characters of room, so the direction lives in `references/pipeline-files.md` ("Env vars and `.env.example`"), which Step 5 already sends env vars to.

## Boundaries

- Must not change: secrets, addresses and credentials stay `${NAME}` in the YAML, and `.env.example` keeps listing every name.
- Must not change: rpcn-design's notes may still name env vars.

## References

- retrospective — _bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync-retrospective.md, process lesson A7 (a scenario for every rule)
- architecture — _bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md, AD-15

## Notes

- Decision (2026-12-15, user): fix this before the 4.123.0 roll's eval record, so one record covers both ("Start from 1").
- Risk medium: rpcn-author's YAML changes for every env-var field lint needs.
