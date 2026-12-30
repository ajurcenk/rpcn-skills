---
id: 31
type: story
title: "The DLQ copy keeps the error and the original message"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
---

# The DLQ copy keeps the error and the original message

## Description

Pattern 1 tells rpcn-design to say nothing about what the DLQ copy carries unless the request asks. In the Kafka to PostgreSQL build scenario, the judge said ours did not record the error in the DLQ headers in most runs, and one run turned `amount` into a float before the DLQ, so the DLQ copy was not the message as it arrived. skills-repo was praised for keeping the original bytes.

This story makes the DLQ copy the original message, as consumed, by default. The error goes with it as metadata or headers when the DLQ system supports them. A message that failed processing (pattern 2) goes to the DLQ unchanged.

Verify: every field used is proved on 4.100.0 and 4.123.0 (AD-15). A bounded run shows a failed message reaches the DLQ path byte-identical, with the error attached. Then a smoke run of the DLQ pattern and chain scenarios, then an eval record.

## References

- test plan — `../tmp/redpanda-connect-designer-tests.md` (local, outside the repo), "redpanda-connect-designer" test instructions
- test runs — `../rpcn-test-skills/runs/20261230-140556/` (triggers), `-140559` (vague), `-140602` (dupes_first), `-140605` (dupes_build), `-140608` (s3_build)
- skill — `skills/rpcn-design/references/patterns.md`, "1. DLQ for failed writes" and "2. DLQ for processing errors"
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-6 and AD-15

## Notes

- Source: the test plan above, run on 2026-12-30 in 4 arms (ours, bare, connect-plugin, skills-repo), 3 runs each, $44.94 in all. Ours was the only arm that never wrote YAML before asking (0 of 6 first replies; bare 5 of 6). In both build scenarios the blind judge ranked ours last, and ours cost 2–3× more. Unit tests passed on 4.100.0 and 4.123.0 in every run of every arm.
- The test scenarios are `rpcn-design__designer_*` in `../rpcn-test-skills` (uncommitted when this was written).
- The test plan says to change one rule at a time and rerun all scenarios.
- Open question: this reverses a deliberate rule, added so that notes don't claim metadata that was never tested. It needs proof on both pins and Winston's view on whether it changes the design note format (AD-6).
- Open question: DLQ systems with no headers (a file): wrap the message with the error, or write the error beside it.
- Added 2026-12-30: in the scoped eval record of 2026-12-30 (`evals/results/2026-12-30-895c90f7a0f4-scoped.failed-162339.json`), `rpcn-design__chain_dlq_retry` failed 1 of 2: the note said the DLQ copy keeps its error, rpcn-author set `meta error` but the `redpanda` output passes no metadata, and rpcn-test reported the mismatch.
