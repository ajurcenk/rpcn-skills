---
title: 'A pin roll fails CI until the shared facts are proved on the new pin'
type: 'feature'
ticket: '7'
created: '2026-12-10'
status: 'built'
baseline_revision: '26c253ce45b2e7463a3ce1553008cb2648d52b6c'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A pin roll moves `REFS_VERSION` and the SKILL.md stamps, but every shared fact's "Applies to" range keeps its old upper end. The validator checks only each range's form, and the roll's checklist leaves out `tools/shared/facts/`, so a roll can merge with green CI and facts nobody proved on the new pin (retro F1). Separately, a `binary test: <name>` Proof is checked only for its form, so a renamed or deleted test leaves a fact looking proved (retro F4).

**Approach:**
- The validator's `facts` rule fails an entry whose "Applies to" upper end is not the index's pin.
- It also fails a `binary test:` Proof that names no test in the rpcn_check test suite.
- The pin-roll pull request's checklist asks the maintainer to re-prove each fact on the new pin and move its upper end. Its "lines naming" list covers `tools/shared/facts/`.

## Boundaries & Constraints

**Always:**
- Today's repository passes unchanged: its pin is 4.120.0, and every fact says `4.100.0–4.120.0`.
- Messages name the file, the fact id and both versions, or the test name.
- The checks run in the existing `facts` repo rule, and the index pin is the one `load_pin` already gives.

**Never:**
- No change to the facts' shape rules, the source-reading rule (AD-15) or `outside-services.md`.
- No change to `skills/`, so no eval record.
- The pin-roll job never edits facts itself and never merges, and its other checklist items stay.
- No lower-bound (floor) check: it's out of scope.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Range at the pin | `Applies to: 4.100.0–4.120.0`, pin 4.120.0 | passes | — |
| Range behind the pin | same fact, index pin 4.121.0 | `facts` error naming the file, id, 4.120.0 and 4.121.0 | exit 1 |
| Range past the pin | upper end 4.122.0, pin 4.121.0 | `facts` error (the upper end must equal the pin) | exit 1 |
| Malformed range | not X.Y.Z–X.Y.Z | the existing form error only, with no second pin error | exit 1 |
| Proof test exists | `binary test: RealBinaryCommandsTest.test_x`, and the class has `def test_x` | passes | — |
| Proof test missing | no such method, or the class has no such method | `facts` error naming the id and the test | exit 1 |
| Undotted test name | `binary test: test_x` | passes when any test file defines `def test_x` | exit 1 when none does |
| Roll body | old 4.120.0, new 4.122.0 | the checklist has a facts item; the mentions include `tools/shared/facts/caches.md:<n>` lines | — |

</frozen-after-approval>

## Code Map

- `tools/validate_skills.py`:
  - `check_facts_files` (~879) is where the range is checked (~936), next to `FACT_RANGE_RE` and `FACT_BINARY_RE` (~762–763).
  - `check_fact_proof` (~806) accepts any well-formed `binary test:` name today.
  - `check_facts(root)` (~833) is called from `run` (~1039), after `load_pin` has filled `stamps.pin`. Pass the pin through `check_facts` → `check_facts_files`.
  - The module docstring (~80) describes the `Applies to` bullet: extend it.
- The test suite for Proof names is `tools/shared/rpcn_check/tests/*.py`, with names such as `RealBinaryCommandsTest.test_fact_dedupe_cache_lru` (class at ~2767). Find names by parsing the files with `ast` (class → methods) rather than with a regex. A missing tests folder means no test exists.
- `tools/tests/test_validate_skills.py`:
  - `FactsRule` (~939) builds a temp tree with `FACTS` (~916), whose Proofs cite `RealBinaryCommandsTest.test_fact_dedupe_cache_lru`. Its fixture must now also write a minimal `tools/shared/rpcn_check/tests/test_rpcn_check.py` that defines the cited tests.
  - `COMPONENTS` (~41) has pin 4.120.0, and ~722 shows how a test overrides the pin.
  - `RealRepo` (~1109) checks the real tree.
- `tools/pin_roll.py`:
  - `PIN_WORDING_FILES` (~75) feeds `pin_mentions` (~188). Add the facts files: either each `tools/shared/facts/*.md` except `outside-services.md`, globbed at run time, or the folder. Keep `pin_mentions` file-based.
  - `pr_body` (~203): add one checklist item after the `SOURCES.md` item.
  - The `MAX_MENTIONS` cap (40) already exists. 17 fact lines plus about 22 others is about 39, so raise it modestly (to 80) to keep the list whole.
- `tools/tests/test_pin_roll.py` holds the existing `pr_body` and mention tests: extend them.

## Tasks & Acceptance

**Execution:**
- [ ] `tools/validate_skills.py`:
  - Pass the index pin into the facts checks, and fail a well-formed range whose upper end isn't the pin.
  - Add a loader for the test names from the rpcn_check tests folder, and fail a `binary test:` Proof whose name doesn't resolve.
  - Update the docstring.
- [ ] `tools/tests/test_validate_skills.py`:
  - Fixture: the stub tests file.
  - New `FactsRule` tests for each matrix row on the validator side.
  - `RealRepo` still passes.
- [ ] `tools/pin_roll.py`:
  - Add the facts files to the mentions.
  - Add the checklist item: "Re-prove each fact in `tools/shared/facts/` on `v{new}` and move its 'Applies to' upper end to `{new}`; CI fails until every fact reaches the pin."
  - Raise `MAX_MENTIONS`.
- [ ] `tools/tests/test_pin_roll.py`: tests for the checklist item and for the facts mentions, in a dry-run body and a real-run body.

**Acceptance Criteria:**
- Given the repository at the baseline, when the validator, `gen_refs --check`, `sync_shared --check` and every `tools/` suite run on both pins, then all pass with no fact changed.
- Given a temp tree whose index pin is newer than a fact's upper end, when the validator runs, then it exits 1 with a `facts` error naming both versions.
- Given a roll from 4.120.0 to a newer release, when `pin_roll.py --dry-run` prints the body, then the body has the facts checklist item and the `tools/shared/facts/caches.md` lines.

## Implementation Notes

- `validate_skills.py`: `check_facts(root, pin)` → `check_facts_files(root, pin)`, with `run` passing `stamps.pin`. The pin check is an `elif` after the form check, so a malformed or inverted range gets only the form error. `load_test_names` walks `tools/shared/rpcn_check/tests/*.py` with `ast`: it records `<Class>.<method>` for each class method, and the bare name of every function or method. A file that doesn't parse is skipped. A missing folder gives an empty set.
- Unplanned change: `tools/tests/test_release.py` copied `tools/shared/` without any `tests` folder, so the validator inside its temp tree failed every `binary test:` Proof (11 failures). Its fixture now also copies `tools/shared/rpcn_check/tests/*.py`, without the fixtures folder.
- `pin_roll.py`: `wording_files(root)` returns `PIN_WORDING_FILES` plus the `tools/shared/facts/*.md` files other than `outside-services.md`, globbed at run time. `MAX_MENTIONS` is now 80. The real dry run (4.120.0 → 4.122.0) lists 45 mentions, so the old cap of 40 would have cut the list.
- Review fixes: `load_test_names` keeps only names starting with `test`, so `setUp` or a helper proves nothing. `pin` is now a required parameter of `check_facts` and `check_facts_files`.
- Verified: both pins' suites, 590 passed. The validator, `gen_refs --check` and `sync_shared --check` exit 0. The `pin_roll.py --dry-run` body has the facts item and all 17 `caches.md` lines.

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-12-10: 4 findings, 0 high, 1 medium, 3 low, 0 false, 0 maybe-false

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | `load_test_names` records every function and method, so `binary test: setUp` or a helper passes | medium | patch | Confirmed: the `ast.walk` branch adds every `FunctionDef`, and the class branch adds every method, so F4's gap stays open for non-test names. Fix: record only `test*` names, with a subtest. |
| 2 | A test a subclass inherits is rejected as `Subclass.test_x` | low | reject | Confirmed but latent: every Proof cites a method defined on `RealBinaryCommandsTest`. Resolving base classes adds a branch for a case no fact meets. |
| 3 | A test file that doesn't parse is skipped silently, and the error points at the Proof | low | reject | Confirmed. A syntax error in the suite already fails the CI test step first, and reporting skipped files adds a branch. |
| 4 | `pin` defaults to `None`, so a caller that omits it skips the range rule | low | patch | Confirmed: `run` is the only caller and passes `stamps.pin`. Making the parameter required is a direct correction. |

## Design Notes

- The upper end must **equal** the pin, not just reach it. A range past the pin claims a proof on a binary the repo doesn't test.
- The test-name check reads source, not a pytest collection, so the validator stays fast and needs no binaries.

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.120.0/redpanda-connect uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q` -- expected: all pass
- `uv run tools/validate_skills.py`, `uv run tools/gen_refs.py --check`, `uv run tools/sync_shared.py --check` -- expected: exit 0
- `uv run tools/pin_roll.py --dry-run` -- expected: the body lists the facts item and the `tools/shared/facts/caches.md` lines
