---
id: 22
type: bug
title: "rpcn-test writes unit tests for a pipeline with no processors"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
severity: P2
---

# rpcn-test writes unit tests for a pipeline with no processors

## Description

`skills/rpcn-test/references/unit-tests.md` says every case uses "`target_processors: /pipeline/processors` always" (§3), and §1 "When it does not run" lists only lint errors and unclear intent. A pipeline with an `input` and an `output` and no `pipeline:` key therefore gets cases that `rpk connect test` cannot resolve, and the report's verdict is fail although the pipeline is fine.

The fix check then proposes adding `pipeline: processors: []` to the pipeline. That breaks the rule at the top of the same file: rpcn-test "never edits the pipeline ... to make them testable: the cases fit the pipeline as it is".

## Reproduction

Environment: rpcn-skills at `122429a`, Redpanda Connect 4.100.0 and 4.123.0 (reproduced on both, 2026-12-23). Reported by the Redpanda Connect VS Code extension's assistant (`/test`), for a pipeline rpcn-author built from a ready note ("generate 5 JSON messages with an id and a timestamp and print them to stdout"):

1. The pipeline has `input: generate` and `output: fallback` (`stdout`, then a `file` DLQ), and no `pipeline:` key.
2. rpcn-test writes `<name>_benthos_test.yaml` with two pass-through cases, each `target_processors: /pipeline/processors`.
3. `rpk connect test` fails before any case runs: `failed to initialise processors '/pipeline/processors': failed to resolve case processors from '<name>.yaml': pipeline: key not found in mapping`.

**Actual:** Unit tests 0 passed, 2 failed; verdict fail; one Proposed change adds `pipeline: processors: []` to the pipeline.
**Expected:** Unit tests not run, no `<tests>` file, the verdict decided by the other checks, no change proposed to the pipeline.

With `pipeline: { processors: [] }` the same cases pass on both pins (they check a pass-through), so that form fails nothing; whether it should also skip unit tests is a choice, below.

## Requirements

1. **No processors, no cases**
   **Given** a pipeline with no `pipeline:` key (open question: or an empty `processors` list) and no `<tests>` file
   **When** rpcn-test runs its unit tests
   **Then** the section is `Not run: no pipeline processors to test.`, the Summary line is `Unit tests: not run`, no `<tests>` file is written, and the verdict and `checks.tests` are unaffected, as for the other §1 cases

2. **An existing file for such a pipeline**
   **Given** a `<tests>` file whose cases fail to resolve `/pipeline/processors` because the pipeline has no `pipeline:` key
   **When** rpcn-test runs it (§2)
   **Then** the report says why, and any fix proposes removing or retargeting the cases, never editing the pipeline

3. **The fix check never edits a pipeline to suit tests**
   **Given** any failing unit test
   **When** `fix-check.md` builds its Proposed changes
   **Then** none adds an empty `pipeline:` or `processors: []` to the pipeline only so cases resolve

Verify:
- A new rpcn-test scenario: a ready note and a no-processors pipeline; no `<tests>` written, Unit tests not run, verdict pass, no Proposed change to the pipeline.
- The existing rpcn-test scenarios with processors pass unchanged (a scoped record re-runs every rpcn-test scenario).

## Constraints

- A pipeline with processors gets its cases exactly as today.
- `test-report-format.md` and the status block stay unchanged; `Unit tests: not run` is an existing value.
- rpcn-test stays the only writer of `<tests>` (AD-6).
- The skill's SKILL.md stays within its size limit; the directions live in references.

## References

- change request — `../rpcn-vscode-byoc-plugin/_bmad-output/initiative-rpcn-vscode-designer/epic-rpcn-ai-assistant/rpcn-skills-change-requests/rpcn-test-no-processors-unit-tests.md`
- skill — `skills/rpcn-test/references/unit-tests.md` (top rule, §1, §3), `skills/rpcn-test/references/fix-check.md`

## Notes

- Decision (2026-12-23, user): registered from the extension's change request after the failure was reproduced on both pins.
- Open question: should an empty `processors: []` also skip unit tests? Its cases run and pass, but check only a pass-through.
