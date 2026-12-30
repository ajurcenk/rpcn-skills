---
id: 28
type: story
title: "rpcn-design takes \"I don't know\" for the failure target as a default DLQ marked as an assumption"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
---

# rpcn-design takes "I don't know" for the failure target as a default DLQ marked as an assumption

## Description

When nothing settles where failed messages go, rpcn-design writes a `[blocking]` open decision, adds no `fallback` or DLQ, and leaves the note `draft`. Run headless, it may only add `(Suggested: <the DLQ>)`. That holds even when the user said "I don't know". In the HTTP to S3 build scenario, where the request gives exactly that answer, all 3 runs missed the test plan's check "proposes a default for failed messages and marks it as an assumption". rpcn-author then built three different pipelines from the same kind of draft: one wired the suggested DLQ as a Deviation, one had no DLQ (`reject_errored` only), and one was different again. The judge said the runs disagree with each other and the notes are left as drafts.

This story makes an explicit "I don't know", or a request that leaves the choice to the skill, a default DLQ written as a `[non-blocking]` pick marked as an assumption: `[non-blocking] Where do failed messages go? Picked: <default DLQ> — assumption: the request did not name one.` The note stays ready. A request that says nothing about failures, in an interactive run, still gets the `[blocking]` question.

Verify: the s3_build scenario scores its assumption point in 3 of 3 ours runs, and the three pipelines agree on the failure path. Then a smoke run passes the scenarios that exercise the rule (`rpcn-design__pattern_default_dlq`, `headless_drop`, `unsettled_headless`, `ask_failure_open`, `chain_dlq_retry`), then an eval record.

## References

- test plan — `../tmp/redpanda-connect-designer-tests.md` (local, outside the repo), "redpanda-connect-designer" test instructions
- test runs — `../rpcn-test-skills/runs/20261230-140556/` (triggers), `-140559` (vague), `-140602` (dupes_first), `-140605` (dupes_build), `-140608` (s3_build)
- skill — `skills/rpcn-design/references/patterns.md`, "1. DLQ for failed writes"
- skill — `skills/rpcn-design/references/questions.md`, "A choice left open" and "Headless"
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-8 and AD-16

## Notes

- Source: the test plan above, run on 2026-12-30 in 4 arms (ours, bare, connect-plugin, skills-repo), 3 runs each, $44.94 in all. Ours was the only arm that never wrote YAML before asking (0 of 6 first replies; bare 5 of 6). In both build scenarios the blind judge ranked ours last, and ours cost 2–3× more. Unit tests passed on 4.100.0 and 4.123.0 in every run of every arm.
- The test scenarios are `rpcn-design__designer_*` in `../rpcn-test-skills` (uncommitted when this was written).
- The test plan says to change one rule at a time and rerun all scenarios.
- Open question: which phrasings count as leaving the choice to the skill ("I don't know", "you decide", "whatever is usual").
- Open question: a headless request that says nothing about failures: keep `[blocking]` (today), or take the default as an assumption too.
- Open question: whether rpcn-author should refuse to build from a draft whose only `[blocking]` item is the failure target, so runs can't disagree.
- This changes rules set in epic 9 and story 16; the spine wording for AD-16 and AD-8 may need a line, settled with Winston.
