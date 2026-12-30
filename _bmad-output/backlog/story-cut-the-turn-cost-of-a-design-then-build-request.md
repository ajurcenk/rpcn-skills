---
id: 32
type: story
title: "Cut the turn cost of a design-then-build request"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: low
---

# Cut the turn cost of a design-then-build request

## Description

One request for a design, a pipeline and tests runs rpcn-design, then rpcn-author, then rpcn-test, with `rpcn_check` calls at each step. In the two build scenarios, ours took about 44 turns and $1.20–1.26 per run. The other arms took 16–35 turns and $0.56–0.92, for the same or a better result. The 2026-12-01 benchmarks showed the same for rpcn-test lint (18 turns and $0.39, against 5 turns and $0.11 for the bare model).

This story measures first. It breaks the turns down per skill and per `rpcn_check` subcommand, from the ours-arm transcripts of the two build runs, and finds repeated work: the same `list` or `fields` call made by more than one skill, references read again. It then proposes cuts, one at a time.

Verify: a named target, for example 30 turns or fewer on dupes_build, is met in a smoke run, and no existing scenario regresses. Then an eval record.

## References

- test plan — `../tmp/redpanda-connect-designer-tests.md` (local, outside the repo), "redpanda-connect-designer" test instructions
- test runs — `../rpcn-test-skills/runs/20261230-140556/` (triggers), `-140559` (vague), `-140602` (dupes_first), `-140605` (dupes_build), `-140608` (s3_build)
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-4

## Notes

- Source: the test plan above, run on 2026-12-30 in 4 arms (ours, bare, connect-plugin, skills-repo), 3 runs each, $44.94 in all. Ours was the only arm that never wrote YAML before asking (0 of 6 first replies; bare 5 of 6). In both build scenarios the blind judge ranked ours last, and ours cost 2–3× more. Unit tests passed on 4.100.0 and 4.123.0 in every run of every arm.
- The test scenarios are `rpcn-design__designer_*` in `../rpcn-test-skills` (uncommitted when this was written).
- The test plan says to change one rule at a time and rerun all scenarios.
- Open question: whether sharing a `list` result across skills in one session fits AD-4; settle with Winston if a cut needs it.
- Open question: the target, set once the breakdown is known.
- Risk low: a cost change; the scenarios guard behaviour.
- Added 2026-12-30: the Redpanda Connect plugin builds a pipeline from a scaffold (`rpk connect create <inputs>/<processors>/<outputs>`, `--small`) before filling in fields; its build arm took 15–20 turns. Consider a scaffold in rpcn-author as one of the cuts.
