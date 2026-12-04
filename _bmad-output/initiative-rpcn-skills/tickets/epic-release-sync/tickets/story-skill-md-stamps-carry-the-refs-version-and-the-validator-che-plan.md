---
title: 'SKILL.md stamps carry the refs version, and the validator checks them'
type: 'feature'
ticket: '4'
created: '2026-12-02'
status: 'done'
baseline_revision: '061b740b3c3c8269ac2382bf386e02a7ca561d87'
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

**Problem:** A SKILL.md carries only `metadata.plugin-version`. Nothing checks that it matches `.claude-plugin/plugin.json`, and nothing records which RPCN release a skill's references were checked against. A partial install, or a skill left behind by a pin roll, goes unnoticed (R3).

**Approach:** Every SKILL.md gains `metadata.rpcn-refs-version`, the index's pin (today `4.120.0`). `tools/gen_refs.py` writes it, as it already writes `rpcn_check`'s `REFS_VERSION`, so the weekly pin-roll pull request (story 4.2) stays consistent. The release tool (story 4.6) then stamps only `plugin-version` (decision, user, 2026-12-02; AD-12 names the release commit for both stamps, and the architect reconciles that wording later).

`tools/validate_skills.py` gains a `stamps` rule. It fails when any of these differ from what they must equal:
- each SKILL.md's `plugin-version`, against `plugin.json`'s `version`;
- each SKILL.md's `rpcn-refs-version`, against the index's `pin`;
- `REFS_VERSION` in `tools/shared/rpcn_check/rpcn_check.py`, against the index's `pin`;
- `PLUGIN_VERSION` in the same file, against `plugin.json`.

A stamp that is missing also fails.

## Boundaries & Constraints

**Always:**
- **`gen_refs` and the stamps:** `gen_refs` rewrites only the `rpcn-refs-version:` line inside each `skills/*/SKILL.md` `metadata:` block, and adds it directly after `plugin-version:` when it's absent. Every other byte stays as it is. Its `--check` mode fails on a stale stamp, naming the file, as it does for `REFS_VERSION`. It reports the SKILL.md files it wrote, so `pin_roll.py` commits them too.
- **Validator failures:** each one names the skill, the field, the value found and the value expected. A missing or unreadable `plugin.json` or index is a setup error (exit 2), as with the other inputs.
- **Size:** every SKILL.md stays at or under 4,803 characters, and every description at or under 1,024.
- **Record:** the eval record is shared with story 4.5 and also covers story 4.3 (`061b740`). Stories 4.3, 4.4 and 4.5 are pushed together after it passes.

**Never:**
- Change any skill's body text, or the stamp's place in the frontmatter beyond adding the line.
- Change `plugin.json` or the plugin version.
- The implementation agent never commits or pushes, and never runs `tools/run_evals.py`, the trigger suite or any paid session. Leave `T/orders_benthos_test.yaml` alone.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Stamped | `gen_refs` on pin 4.120.0 | Every SKILL.md has `rpcn-refs-version: "4.120.0"` after `plugin-version`; a second run writes nothing; `--check` exits 0 | — |
| Real repo | After stamping | The validator passes | — |
| Plugin version off | A SKILL.md says `plugin-version: "0.0.9"` | Fails: skill, field, found, expected `0.1.0` | Exit 1 |
| Refs version off | A SKILL.md says `rpcn-refs-version: "4.117.0"` | Fails against the index's `4.120.0` | Exit 1 |
| Stamp missing | No `rpcn-refs-version` | Fails as missing | Exit 1 |
| `rpcn_check` off | `REFS_VERSION` or `PLUGIN_VERSION` differs | Fails, naming the file | Exit 1 |
| Stale stamp | Index pin rolled, stamps not rewritten | `gen_refs --check` exits 1, naming each SKILL.md | — |
| Pin roll | `pin_roll` on a fake newer release (its tests) | The branch includes the rewritten SKILL.md stamps | — |
| No inputs | `plugin.json` or the index missing | — | Validator exit 2 |

</frozen-after-approval>

## Code Map

- `skills/*/SKILL.md` lines 6–7: `metadata:` then `  plugin-version: "0.1.0"`. Add `  rpcn-refs-version: "4.120.0"` after it, written by `gen_refs`. Size today: rpcn-author 4,649, rpcn-design 4,754, rpcn-test 4,735. About 31 characters are added to each.
- `tools/gen_refs.py`:
  - `_REFS_LINE_RE` (72) and the line writer (80) are the pattern to copy for the SKILL.md stamp;
  - `run(root, check)` (163) writes and checks. Add the SKILL.md stamps to both, and to the reported `written` list;
  - its docstring lists what it writes (lines 20–35).
- `tools/pin_roll.py`: it commits the files `gen_refs` reports. Check that its file list (and the dry-run "files" list) includes the SKILL.md copies, and update its tests if they pin the list.
- `tools/validate_skills.py`:
  - `SPEC_KEYS` (83) allows `metadata`;
  - the loaders `load_clash_list` (86), `load_retired` (106) and story 4.3's `load_deprecated` are the pattern for loading `plugin.json` and the index pin once;
  - `check_skill` (334) is where the per-skill `stamps` check goes;
  - the repo-level `rpcn_check` constant checks go in `main`.
- `tools/shared/rpcn_check/rpcn_check.py`: `PLUGIN_VERSION = "0.1.0"` (29) and `REFS_VERSION` (30). Read them as text lines, not by importing.
- Tests:
  - `tools/tests/test_validate_skills.py`: the temporary root gains `plugin.json`, an index and an `rpcn_check.py` stub;
  - `tools/tests/test_gen_refs.py`: the stamp writing, the idempotence and `--check`;
  - `tools/tests/test_pin_roll.py`: the file list.
- `evals/README.md` or the `gen_refs` docstring: say that `gen_refs` owns the refs stamp.

## Tasks & Acceptance

**Execution:**
- [x] `tools/gen_refs.py`: write and check the SKILL.md `rpcn-refs-version` stamps, and report them as written. Then run it, which stamps the three SKILL.md files.
- [x] `tools/validate_skills.py`: the `stamps` rule, its inputs and the docstring.
- [x] `tools/pin_roll.py` (only if needed): the file list.
- [x] Tests: one per matrix row, across `test_validate_skills.py`, `test_gen_refs.py` and `test_pin_roll.py`.

**Acceptance Criteria:**
- Given the real repo, then `validate_skills.py`, `gen_refs.py --check` and `sync_shared.py --check` exit 0.
- Given the three SKILL.md files, then each is ≤ 4,803 characters.

## Implementation Notes

- The repo-level `rpcn_check.py` stamp failures go in a new top-level `repo` list of the validator's JSON (they belong to no skill, like `evals`). A missing or unreadable `rpcn_check.py` is a `stamps` failure (exit 1), not a setup error; only `plugin.json` and the index are setup errors.
- `gen_refs` exits 2, writing nothing, when a SKILL.md has no `metadata:` block or no `plugin-version:` line to put the stamp after. A skill folder without a SKILL.md is skipped.
- `pin_roll` needed no logic change (it commits whatever `gen_refs` reports written); its dry-run file list, PR body and commit message now name the SKILL.md stamps.

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-12-02: 6 findings, 0 high, 1 medium, 5 low, 0 false, 0 maybe-false

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | A single-quoted `PLUGIN_VERSION` is reported as "not a string" | low | patch | Confirmed: `CONSTANT_RE` takes double quotes only, and the release tool (4.6) may write this constant. Fix: accept both quotes. |
| 2 | `load_stamps` is dead code | low | patch | Confirmed: nothing calls it. Fix: delete it. |
| 3 | An unreadable index raises a traceback (`load_deprecated` misses `OSError`), and a non-object index gives two setup errors | medium | patch | Confirmed. This breaks the plan's "unreadable index is a setup error (exit 2)". Fix: catch `OSError`; one message. |
| 4 | The `gen_refs` docstring says "two things" but lists three | low | patch | Confirmed. Fix: correct the count. |
| 5 | A column-0 `# comment` in the frontmatter ends the metadata block early | low | patch | Confirmed in `render_skill_md`. This would break "every other byte stays". Fix: skip comment and blank lines. |
| 6 | A duplicate `plugin-version:` line is used silently | low | reject | Unlikely in practice (the frontmatter is generated and validated as YAML), and the fix adds a new branch. |

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.120.0> uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q`: expected all pass.
- `uv run tools/validate_skills.py`, `uv run tools/gen_refs.py --check` and `uv run tools/sync_shared.py --check`: expected exit 0.
- No record yet. It runs after story 4.5, covering 4.3, 4.4 and 4.5.
- **Pushed:** `633d94a..a421f9a`, stories 4.3, 4.4 and 4.5 with their shared record `2026-12-02-04434bf82f00.json`. CI run 47379265755 was green.
