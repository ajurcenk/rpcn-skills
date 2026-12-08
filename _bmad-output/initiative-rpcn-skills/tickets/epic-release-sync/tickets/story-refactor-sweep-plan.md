---
title: 'Refactor sweep'
type: 'chore'
ticket: '9'
created: '2026-12-07'
status: 'built'
baseline_revision: 'd46812c1d13f2f32067866cebcf9a6fe453d11b9'
route: 'oneshot'
route_source: 'auto'
risk: 'low'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Epic 4 left four cleanup items:
- rpcn-author writes a `<name>.resources.yaml` but never tells the user that Redpanda Connect only sees it when it's passed with `-r`. Without it, the run stops with `cache resource '<label>' was not found` (`SOURCES.md`, the `unit-tests.md` row). The user raised this on 2026-12-05 and asked for it in this sweep.
- rpcn-design `patterns.md` still names the old pin 4.117.0 as "both pins".
- Two deferred entries on the "Kafka Connect" trigger negatives are open, though story 4.2's scan already passes them (`test_validate_skills.py` ~577).
- No scenario checks the `-r` reply.

**Approach:**
- In rpcn-author `pipeline-files.md` (Resources file), add one direction: the reply says to pass the resources file with `-r <dir>/<name>.resources.yaml` to `rpk connect lint`, `run` and `test`.
- Make the `patterns.md` pin wording pin-agnostic: "on both pins (the floor and the newest)".
- Mark the two Kafka Connect deferred entries `resolved:`, as the file's first entry does.
- In the local test project, add `reply_contains` for the `-r` line to `rpcn-author__write_resources_yml`.

No SKILL.md changes. The eval record shared with 4.8 and 4.10 isn't run here.

</frozen-after-approval>

## Implementation Notes

Oneshot: about 15 changed lines across four files, all wording or metadata. The scenario edit is in the local `rpcn-test-skills` project, which isn't in this repository's diff.

- Review fixes: the `-r` direction now names only `run` and `test` and says `lint` passes without the file, proved by a new real-binary test (`RealBinaryCommandsTest.test_resources_flag_r_on_lint_and_run`, both pins) with its own `SOURCES.md` row. The scenario check is now `reply_contains = ["-r ", "enrich_orders.resources.yml"]`, and the deferred `resolved:` notes now cite the validator's pass on the real prompts.

## Review Triage Log

Pass 1 (quick lens), 2026-12-07: 5 findings, 0 high, 3 medium, 2 low, 0 false, 0 maybe-false.

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | `-r` has no proof in the repo, which uses `--resources` everywhere | medium | patch | Confirmed: no test ran `-r`. A new binary test proves `run -r` and `lint -r` on both pins, with a `SOURCES.md` row. `-r` stays, as the frozen Approach asks. |
| 2 | "Without it, a label is not found" is claimed for `lint` and `run` too | medium | patch | Confirmed on both pins: `lint` exits 0 without the file, and `run` exits 1. The direction now names `run` and `test`, and says `lint` passes without it. |
| 3 | The new behaviour bullet has no `SOURCES.md` row | medium | patch | Added the row for the new test. |
| 4 | `reply_contains` passes only on one exact wording | low | patch | Confirmed: it's a plain substring match. Now `["-r ", "enrich_orders.resources.yml"]`, matching the direction's example form for either spelling of the path. |
| 5 | The `resolved:` notes cite a test that uses made-up prompts | low | patch | Confirmed: `test_prose_passes` writes its own text. The notes now cite the validator's pass on the real prompts too. |

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.120.0/redpanda-connect uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q` -- expected: all pass
- `uv run tools/validate_skills.py`, `uv run tools/gen_refs.py --check`, `uv run tools/sync_shared.py --check` -- expected: exit 0
- in rpcn-test-skills: `uv run tests/test_run_scenarios.py` -- expected: pass (the expect.toml still parses)
