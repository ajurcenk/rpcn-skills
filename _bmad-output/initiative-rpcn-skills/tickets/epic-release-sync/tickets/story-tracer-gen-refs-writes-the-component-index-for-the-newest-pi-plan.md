---
title: 'Tracer: gen_refs writes the component index for the newest pin'
type: 'feature'
ticket: '1'
created: '2026-11-28'
status: 'done'
baseline_revision: 'cafde622c1a24dc0385837b84a95351bb05ff563'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** No generated component index exists, so epic 4's deprecated scan, stamps and newer-binary warning have nothing to read. `rpcn_check`'s `REFS_VERSION` is `None`, so `binary` always reports `refs_version: null` and `newer_than_refs: false`.

**Approach:** Add `tools/gen_refs.py`. It reads the newest pin's binary, and the floor's for the removed list, and writes a deterministic index into `tools/shared/generated/`. It also sets `REFS_VERSION` in `tools/shared/rpcn_check/rpcn_check.py` to that pin, then syncs into the skills. A `--check` mode fails when either is out of date, and CI runs it. The index is for checks only and is not copied into any skill (epic decision, 2026-11-28).

## Boundaries & Constraints

**Always:**
- **Reading the binaries:** the cached pinned binaries in `.cache/rpcn/<v>/redpanda-connect`, located through `tools/rpcn_versions.txt` and `fetch_rpcn`. The newest pin gives the index; the floor (first line) gives the removed list. A missing binary means exit 2, naming the fix (`uv run tools/fetch_rpcn.py`).
- **Status:** from `list --format json-full`, one call per binary, with the component's `status` field. `--status` doesn't offer `deprecated`.
- **Deterministic output:** sorted keys and names, fixed indent, a trailing newline, and no timestamps or paths.
- **Drift:** `gen_refs.py --check` exits 1, naming the stale file, when the index or the `REFS_VERSION` line differs from a fresh run. CI runs it after `fetch_rpcn`.
- **`refs_version`:** `binary`'s `refs_version` and `newer_than_refs` follow `REFS_VERSION`. `SCHEMA.md` says so.

**Never:**
- Copy the index into a skill, or have a skill read it.
- Change any SKILL.md or reference.
- Hand-edit a generated file.
- The implementation agent never commits, and never runs `tools/run_evals.py`, the trigger suite or any paid Claude session. Leave `T/orders_benthos_test.yaml` alone.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Generate | Pins 4.100.0 and 4.117.0 cached | `tools/shared/generated/components.json` holds the pin, the floor, `{category: {name: status}}`, and `removed_since_floor` `{category: [names]}`; `REFS_VERSION = "4.117.0"`; skills re-synced | — |
| Twice | Run again on the same pins | Byte-identical files, nothing rewritten | — |
| Check, clean | `--check` after a run | Exit 0 | — |
| Check, drift | Index hand-edited, or `REFS_VERSION` differs | Exit 1, naming the file | — |
| Missing binary | A pin not cached | No file written | Exit 2 with the fetch hint |
| Binary report | `REFS_VERSION` 4.117.0; binaries 4.100.0, 4.117.0 and a fake 4.118.0 | `refs_version` "4.117.0"; `newer_than_refs` false, false, true | — |

</frozen-after-approval>

## Code Map

- `tools/shared/rpcn_check/rpcn_check.py`:
  - `REFS_VERSION` at line 30 is the line gen_refs rewrites; keep its comment, updated.
  - `_newer_than_refs` (219) and `cmd_binary` (225): unchanged logic.
  - `cmd_fields` (1214) already reads `json-full` `status`; reuse its `_list_json` helper pattern, not the module itself.
- `tools/shared/rpcn_check/SCHEMA.md` lines 59–69: the `refs_version` and `newer_than_refs` rows. "`null` until references exist" becomes "the newest pin, set by `tools/gen_refs.py`".
- `tools/shared/rpcn_check/tests/test_rpcn_check.py` line 128: it expects `refs_version: None`. Update it, and add the newer-binary case (a fake binary reporting 4.118.0, using the existing fake-binary helpers).
- `tools/fetch_rpcn.py`: `read_versions` and `BINARY_NAME`. `tools/run_evals.py`'s `scenario_binaries` (202) shows the cache-path pattern to reuse.
- `tools/sync_shared.py`: run it after rewriting `REFS_VERSION` (each skill's `shared.txt` maps `rpcn_check/rpcn_check.py`).
- `.github/workflows/ci.yml`: the binaries are fetched at line 41. Add a "Generated references are current" step running `uv run tools/gen_refs.py --check` after it.
- New `tools/tests/test_gen_refs.py`: use fake binaries (shell scripts printing fixed `json-full`) so the tests are fast and offline. Add one real-pin test that is skipped when `RPCN_TEST_BINARIES` is unset.
- Real data, 4.117.0: `kafka`, `kafka_franz`, `pg_stream` and `redpanda_common` are deprecated inputs (and outputs where they exist).

## Tasks & Acceptance

**Execution:**
- [x] `tools/gen_refs.py`: generate, `--check`, exit codes and docstring.
- [x] `tools/shared/generated/components.json`: generated, not hand-written.
- [x] `tools/shared/rpcn_check/rpcn_check.py` and `SCHEMA.md`: `REFS_VERSION` and the docs; then `uv run tools/sync_shared.py`.
- [x] `tools/tests/test_gen_refs.py` and `tools/shared/rpcn_check/tests/test_rpcn_check.py`: tests for every matrix row.
- [x] `.github/workflows/ci.yml`: the `--check` step.

**Acceptance Criteria:**
- Given the change, then `sync_shared --check`, `validate_skills.py` and every `tools/` suite pass on both pins.
- Given CI, then the new step passes on this commit.

## Implementation Notes

- Index shape: `{"schema": 1, "generated_by", "pin", "floor", "components": {category: {name: status}}, "removed_since_floor": {category: [names]}}`. Categories are every top-level `json-full` list except `config` (11 on 4.117.0, bloblang functions and methods included). Status is copied as the binary gives it, so two bloblang functions carry `hidden`. `removed_since_floor` lists every category, empty lists included (all empty for 4.100.0 to 4.117.0).
- gen_refs checks the `version` field of each binary's `json-full` against its pin (a stale cache is exit 2, with the fetch hint). It imports `fetch_rpcn` (`read_versions`, `BINARY_NAME`) and calls `sync_shared.run` in-process; sync writes only the copies that differ, so a second run rewrites nothing.
- The rpcn_check tests read the expected `refs_version` from the last line of `tools/rpcn_versions.txt`, and build the newer fake as minor + 1, so a pin roll does not break them.
- CI also runs `tools/tests/test_gen_refs.py`, with `RPCN_TEST_BINARIES`, so the real-pin test runs there.
- Smoke scenarios were not run: they are paid Claude sessions, which the Never list forbids the implementation agent. The skill copies' `binary` output was checked by hand on 4.100.0, 4.117.0 and a fake 4.118.0 instead.

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-11-30: 4 findings, 0 high, 0 medium, 3 low, 1 false, 0 maybe-false

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | CI's eval-record check is red on this commit | false | reject | Expected: the skills hash changes with the synced `rpcn_check.py`, and the plan runs the record after review. Not a defect in the change. |
| 2 | The `gen_refs` docstring says an exit 2 writes nothing, but a sync failure exits 2 after both files are written | low | patch | Confirmed: `run()` writes, then calls `sync_shared.run`. Fix: a corrected docstring, or a manifest check first. |
| 3 | `test_newer_than_refs` breaks on a suffixed pin such as `-rc1` | low | reject | The pins are plain release versions (AD-5, plain build), so this is unlikely in everyday use, and the fix adds version parsing to a test. |
| 4 | Two tests copy `fetch_rpcn.read_versions` instead of calling it | low | patch | Confirmed. Fix: call `read_versions`. |

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.117.0> uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q`: expected all pass.
- `uv run tools/gen_refs.py --check`, `uv run tools/sync_shared.py --check` and `uv run tools/validate_skills.py`: expected exit 0.
- Smoke (implementer), from T, `--runs 1`: `rpcn-test__lint_broken` and `rpcn-author__design_note` (every scenario runs `binary` first). Expected: pass. The eval record runs after review.
- **Pushed:** `cafde62..74373c8`, 4.1 and its record `2026-11-30-04ac9200bc1f.json` (accuracy 1.0, 77 scenarios 2/2). CI run 46560811339 was green, including the new gen_refs drift and test steps.

