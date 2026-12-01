---
title: 'rpcn_check links: a pipeline''s design note, test report and change proposal in one call'
type: 'feature'
ticket: ''
created: '2026-12-01'
status: 'done'
baseline_revision: 'db2b28f422db4a50a4e4cd8c2adc5b83eecacb29'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - '{project-root}/tools/shared/rpcn_check/SCHEMA.md'
  - '{project-root}/tools/shared/formats/handoff-header.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The Redpanda Connect VS Code extension wants to link a pipeline YAML to its design note and show whether the implementation is in line with it. The link exists only by naming convention (`<dir>/<name>.design.md` beside `<dir>/<name>.yaml`). The state is spread over three hand-off files, each needing its own `hash --check` plus some table reading:
- the note's status and open Deviations;
- the test report's freshness and Design check;
- a pending change proposal.

**Approach:** Add a read-only `rpcn_check.py links <pipeline>` (user, 2026-12-01: option A, no YAML change; a comment link and per-component links were declined for now). It returns one JSON envelope:
- **`design`:** the note's path and state, plus its Deviations rows (open and total);
- **`test_report`:** its state, verdict, whether its pipeline input still matches the YAML, and its Design-check rows;
- **`change`:** the proposal's state and whether its pipeline input still matches.

Each file's state comes from the same logic as `hash --check`, refactored into a shared function so `hash --check`'s output does not change.

## Boundaries & Constraints

**Always:**
- **Naming:** for `<dir>/<name>.yaml` or `.yml`, the files are `<dir>/<name>.design.md`, `<dir>/<name>.test-report.md` and `<dir>/<name>.change.md`.
- **Per-file `state`:**
  - `missing`: no file;
  - `ready`: `hash --check` exit 0;
  - `not_ready`: exit 1, with `reasons` taken from its error messages;
  - `malformed`: exit 2, with the header error.

  Each file also carries its `hash --check` `data` (`status`, `format`, `inputs`, `verdict`), unchanged.
- **Freshness:** `test_report.pipeline_current` and `change.pipeline_current` are true only when the file's first input is this pipeline and its state is `match`.
- **Deviations:** every row of the note's `## Deviations` table, as `{section, what, why, date, resolved}`, with `open` the count of `resolved: no`.
- **Design check:** the report's `## Design check` rows, as `{section, finding, result}`, plus its `Design check:` summary line from Summary (or `null`).
- **No binary needed:** the command never calls one, and `binary` is `null`, as for `hash`.
- **Exits:** 0 whenever the pipeline exists, whatever the hand-off states are. 2 for a missing pipeline, a name that isn't `.yaml` or `.yml`, or bad arguments.
- **No change to `hash --check`:** its output and exit codes are byte-identical. The existing tests prove it.
- **Docs:** `SCHEMA.md` documents the command, its fields and its exits. Then `sync_shared.py`.

**Never:**
- Write or edit any file.
- Follow links outside `<dir>/`. This means the lookup: only the three sibling names in `<dir>/` are opened as hand-off files, and a hand-off that is a symlink resolving outside `<dir>/` is reported `not_ready` with that reason, never read. Recorded inputs are hashed exactly as `hash --check` does, even when outside `<dir>/` (decision, user, 2026-12-01).
- Change a SKILL.md or reference, or any hand-off format.
- The implementation agent never commits or pushes, and never runs `tools/run_evals.py`, the trigger suite or any paid session. Leave `T/orders_benthos_test.yaml` alone.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| All present, in line | Ready note (one open, one resolved Deviations row); ready report matching the pipeline, Design check `2 ok, 1 deviation-recorded, 0 mismatch`; no proposal | design `ready`, `deviations` 2 rows, `open` 1; test_report `ready`, `pipeline_current` true, 3 `design_check` rows, summary line; change `missing` | Exit 0 |
| Pipeline edited after the test | Report's pipeline input `changed` | test_report `not_ready`, `pipeline_current` false, reasons name the change | Exit 0 |
| Only a pipeline | No hand-off files | All three `missing` | Exit 0 |
| Draft note | Note `status: draft` with a `[blocking]` item | design `not_ready`, reason the status | Exit 0 |
| Bad header | Report with a malformed header | test_report `malformed`, the header error and its line | Exit 0 |
| Pending proposal | Ready `.change.md` matching the pipeline | change `ready`, `pipeline_current` true | Exit 0 |
| `.yml` pipeline | `orders.yml` with `orders.design.md` | Links found by `<name>` | Exit 0 |
| Missing pipeline / bad name | Path doesn't exist, or `orders.json` | `ok` false, one error | Exit 2 |

</frozen-after-approval>

## Code Map

- `tools/shared/rpcn_check/rpcn_check.py` (1,653 lines):
  - `_check_handoff` (around 535–616): it emits directly. Split it into a function that returns `(exit_code, errors, data)`, and keep `_check_handoff` as the emitting wrapper, so `hash --check` is unchanged.
  - Reuse `parse_handoff_header`, `HeaderError`, `report_verdict` and `PIPELINE_EXTENSIONS`.
  - `_envelope`/`_emit` (94/105) and the subparsers (around 1564): add `links`.
- `tools/shared/rpcn_check/SCHEMA.md`: add a `## \`links\`` section after `hash`, in the same layout: a `data` example, a field table and an exit table. Add `links` to Exit codes and to the Envelope `binary` rule ("always `null` for `hash` and `links`").
- Table shapes to parse, which are fixed by the formats:
  - the note's Deviations, `| section | what | why | date | resolved |` (`tools/shared/formats/design-format.md` §Deviations, which gives the header row and separator even when empty);
  - the report's Design check rows, `| section | finding | result |` (`tools/shared/formats/test-report-format.md` §Sections 6, and its example near line 279).
- `tools/shared/rpcn_check/tests/test_rpcn_check.py`: add a `LinksTest` class built from temporary files (headers with real sha256s, as the existing `hash --check` tests make them), one test per matrix row. Keep every existing `hash --check` test as is.
- `tools/sync_shared.py`: re-sync the three skill copies afterwards.

## Tasks & Acceptance

**Execution:**
- [x] `tools/shared/rpcn_check/rpcn_check.py`: the `_check_handoff` split, `cmd_links`, the table readers and the subparser.
- [x] `tools/shared/rpcn_check/SCHEMA.md`: the `links` section and the Envelope and Exit-code notes. Then `uv run tools/sync_shared.py`.
- [x] `tools/shared/rpcn_check/tests/test_rpcn_check.py`: `LinksTest`, one test per matrix row.

**Acceptance Criteria:**
- Given the existing `hash --check` tests, then they pass unchanged.
- Given `links` on a real chain run's folder (a T run folder from `rpcn-author__chain_change_departs`, which has a note with a row, a report and a proposal), then it reports all three with the expected states. Run by hand, read-only.

## Implementation Notes

- `check_handoff(path) -> (exit_code, errors, data)` holds the old body; `_check_handoff` only emits it. No `hash --check` test changed.
- Each entry is `{file, state, reasons, error, check}`; `check` is the `hash --check` `data` as is (`null` when missing or malformed). Extras: design `deviations`/`open`; test_report `verdict`, `pipeline_current`, `design_check`, `design_check_summary` (the text after `Design check:`); change `pipeline_current`. Tables and summaries are `null` when the file is missing or malformed.
- Only the three sibling names are opened. A dangling symlink is `missing`; a symlink whose realpath is outside `<dir>/` is `not_ready` with a reason and never read (`check` null). Recorded inputs are hashed as `hash --check` does. The body comes from the same single read as the check (`_check_handoff_with_body`).
- Hand-run on rpcn-test-skills/runs/20261201-113025/rpcn-author__chain_change_departs/run-1/ledger/order_post.yaml: design ready (1 row, open 1), test_report ready/pass/current with 3 Design-check rows, change not_ready (both inputs changed after the proposal was applied). Folder unchanged.

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-12-01: 5 findings, 0 high, 1 medium, 3 low, 1 intent gap, 0 false

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | `LinksTest` sits under the fake-binary section banner | low | patch | Confirmed. Fix: move it above the banner. |
| 2 | A dangling symlink or a directory is `malformed` with a "not found" message | low | patch | Confirmed: `lexists` against `isfile`. Fix: a dangling link counts as `missing`, a directory stays `malformed` with a clear message. |
| 3 | A failed second read of the body is reported as empty tables | low | patch | Confirmed: the exception is swallowed and `body = ""`. Fix: one read, or `null` tables plus a reason on failure. |
| 4 | Frozen "never follow links outside `<dir>/`" against hashing inputs and following symlinks | intent gap | resolved by the user | The user chose the lookup-only reading plus a symlink guard (written into the frozen block). Fix: a symlinked hand-off that resolves outside `<dir>/` is `not_ready` and never read. |
| 5 | The "in line" fixture's ready note has a `[blocking]` item, and nothing says `state: ready` is not the format's readiness list | medium | patch | Confirmed. The extension could show a not-ready note as usable. Fix: a clean fixture, and a SCHEMA sentence that `ready` means `hash --check` ready, not the readiness list. |

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.120.0> uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q`: expected all pass.
- `uv run tools/sync_shared.py --check`, `uv run tools/validate_skills.py` and `uv run tools/gen_refs.py --check`: expected clean.
- The eval record runs after review: `rpcn_check` under `skills/` changes.
- **Pushed:** `db2b28f..19221df`, `links` and its record `2026-12-01-412ef7dc932a.json` (accuracy 1.0, 77 scenarios 2/2 on 4.120.0). CI run 46738408252 was green.

