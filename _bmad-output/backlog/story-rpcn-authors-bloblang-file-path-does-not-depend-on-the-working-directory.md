---
id: 40
type: story
title: "rpcn-author's Bloblang file path does not depend on the working directory"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
---

# rpcn-author's Bloblang file path does not depend on the working directory

## Description

rpcn-author moves a longer mapping into `<dir>/<name>.<label>.blobl` and loads it with `from`, as `mapping: 'from "./pipes/orders.enrich.blobl"'` (`references/pipeline-files.md`, "Bloblang files"; `blobl-files.md`). In both 2026-12-30 benchmarks after story 29 the judge marked this down: ours "loads an external blobl file by a path relative to the working directory", so the pipeline breaks when it is started from another folder. The earlier runs drew the same note.

This story makes the pipeline find its mapping wherever it is started. Settle first how Redpanda Connect resolves a `from` path (relative to the process's working directory or to the config file) on 4.100.0 and 4.123.0, with a real-binary test and a `SOURCES.md` row, then pick the rule: keep a short mapping inline (the threshold may move), and for a file, a path that works from the folder the pipeline is run from as documented in the note, or an environment variable for the folder, or another form the proof supports.

Verify: the real-binary test on both pins; rpcn-test's samples check still finds each `.blobl` file; the rpcn-author scenarios that write a `.blobl` (`write_blobl`, `assume_headless`) and the chain scenarios pass in a smoke run; `designer_s3_build` and `designer_dupes_build` no longer draw the note; then an eval record.

## References

- test runs — `../rpcn-test-skills/runs/20261230-174925/` (`designer_s3_build`) and `20261230-174928/` (`designer_dupes_build`), four arms with the judge
- skill — `skills/rpcn-author/references/pipeline-files.md`, "Bloblang files", and `blobl-files.md`

## Notes

- Source: the judge's notes in the runs above and in `20261230-140605` / `-140608`.
- Open question: whether inlining every mapping is simpler than any path rule, given rpcn-test checks a `.blobl` file against `<name>.samples.json` (that check would need another way to find the mapping).
- `blobl-files.md` is a shared format (AD-2): a change there reaches rpcn-test too.
