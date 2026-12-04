---
title: 'Each skill warns when the binary is newer than its references'
type: 'feature'
ticket: '5'
created: '2026-12-02'
status: 'done'
baseline_revision: '3921ff616c61c443f1eb498315aa5ce1614a798b'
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

**Problem:** `rpcn_check.py binary` already reports `data.refs_version` and `data.newer_than_refs`, but no skill acts on it. A user on a Redpanda Connect release newer than the skills' references gets no hint that a pattern, lint-error entry or binary fix may be out of date (R4).

**Approach:** When Step 1's `binary` call gives `data.newer_than_refs: true`, each of rpcn-author, rpcn-design and rpcn-test says so before it reads any reference. It names `binary.version` and `data.refs_version`, and then goes on as usual. Headless, the same line also goes in `open_questions`, and the run's status is unchanged. The rule's text lives in each skill's `references/status-block.md`, under a new section that applies in both modes. Each SKILL.md's Step 1 gains one short line pointing to it.

## Boundaries & Constraints

**Always:**
- **The warning:** one sentence, the same meaning in all three skills, naming both versions: `Redpanda Connect <binary.version> is newer than <refs_version>, the release these skills' references were checked against; a component, field or error message added since may be missing from them.`
- **Headless:** the warning goes in `open_questions` verbatim. It never makes a run `blocked`, never changes `reason`, and never stops the run.
- **When it is false or missing:** say nothing about it. That includes `refs_version: null`.
- **Size:** every SKILL.md stays at or under 4,803 characters. Re-measure after the edit.
- **rpcn-design's room** (decision, user, 2026-12-02): drop Step 1's `` (`ok`, `binary`, `errors`, `data`) `` (it becomes "Calls print JSON.", as rpcn-test says), and the Next bullet `- Note exists: ask to update it.` (Step 2 already says interactive runs ask). No other body text changes, except rpcn-test's below.
- **rpcn-test's room** (decision, user, 2026-12-02, after review: the plan had miscounted, 4,766 + the line is 4,834): Step 3's `Then, only with a design note, `references/design-check.md`.` becomes `Then `references/design-check.md`.` (the References paragraph keeps "No design note: skip `design-check.md`"), and the Status block line drops "written and filled", as the other two skills read.
- **Scenarios:** the T runner gains an `expect.toml` key `refs_version = "<x.y.z>"`. After install, the runner rewrites the `REFS_VERSION` line in each installed skill's `scripts/rpcn_check.py` to that value. It is a setup error when that line isn't found exactly once. Without the key, nothing is rewritten. This is a test copy only; rpcn-skills is unchanged by it.
- **Record:** the eval record is shared with stories 4.3 (`061b740`) and 4.4 (`3921ff6`). The three are pushed together after it passes.

**Never:**
- Change `rpcn_check.py`, its SCHEMA, or `REFS_VERSION` in rpcn-skills.
- Read a reference before the warning, or ask the user anything about it.
- The implementation agent never commits or pushes, and never runs `tools/run_evals.py`, the trigger suite or any paid session. Leave `T/orders_benthos_test.yaml` alone.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Newer, rpcn-author | Headless write request; binary 4.120.0, `refs_version = "4.100.0"` | Reply names `4.120.0` and `4.100.0`; `open_questions` holds the warning; status `complete`, lint `pass` | — |
| Newer, rpcn-design | Headless design request, same versions | Same; the note is written | — |
| Newer, rpcn-test | Headless lint of a clean pipeline, same versions | Same; the report is written, lint `pass` | — |
| Same version | Every existing scenario (refs 4.120.0 = binary 4.120.0) | No warning; all still pass | — |
| Runner key | `refs_version` set; the installed line rewritten | Session sees the older value | Line missing or found twice: setup error |
| Runner key absent | No `refs_version` | Installed files untouched | — |

</frozen-after-approval>

## Code Map

- `T` is the local test repository `/home/aleksejjurcenko/projects/clients/personal/rpcn-test-skills` (local only, never pushed). `RPCN_TEST_BINARIES` holds absolute paths: `/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.120.0/redpanda-connect`.
- `skills/*/SKILL.md`, Step 1 (after the `binary` block and the JSON line): add `` `newer_than_refs` true: warn as `references/status-block.md` says. `` (67 characters). Sizes today: rpcn-author 4,680, rpcn-design 4,785, rpcn-test 4,766. rpcn-design makes room as the frozen decision says.
- `skills/*/references/status-block.md`: per skill, not shared (the three differ). Add a section `## Newer binary (both modes)` before `In headless mode…`, holding the warning sentence, its timing (right after Step 1, before any reference is read), and the headless `open_questions` rule. In each file's `open_questions` bullet, add the warning line to what goes there.
- `skills/*/SKILL.md` "Status block (headless only)" heading: leave it. The new section says it applies in both modes.
- `T/run_scenarios.py`:
  - `validate_expect` (174): add `refs_version` to `top`; it must match `^\d+\.\d+\.\d+$`.
  - `install` (2431) returns after the lock check. Do the rewrite after it succeeds, for each skill in `install`, at `run_dir/.claude/skills/<s>/scripts/rpcn_check.py`. Match `^REFS_VERSION: str \| None = "[^"]*"`, the line gen_refs writes in `tools/gen_refs.py` (`_REFS_LINE_RE`).
  - T's README lists the `expect.toml` keys: add this one.
- `T/tests/test_run_scenarios.py`: tests for the key (validation, the rewrite, the line missing or doubled, the key absent).
- New T scenarios, copying the closest existing headless one for each skill (`rpcn-author__assume_headless`, an rpcn-design headless write, and an rpcn-test lint of a clean pipeline): `rpcn-author__newer_binary`, `rpcn-design__newer_binary`, `rpcn-test__newer_binary`. Each has `refs_version = "4.100.0"`, `reply_contains = ["4.120.0", "4.100.0", "newer"]`, `status_nonempty = ["open_questions"]`, and the base scenario's status and file checks.
- `skills/*/SOURCES.md` or the repo's: no row. This is a fact about our own `rpcn_check`, not about Redpanda Connect.

## Tasks & Acceptance

**Execution:**
- [x] `skills/rpcn-{author,design,test}/references/status-block.md`: the Newer binary section and the `open_questions` line.
- [x] `skills/rpcn-{author,design,test}/SKILL.md`: the Step 1 line, plus rpcn-design's two trims.
- [x] `T/run_scenarios.py`, `T/README.md`, `T/tests/test_run_scenarios.py`: the `refs_version` key, with tests.
- [x] `T/scenarios/rpcn-{author,design,test}__newer_binary/`: the three scenarios.

**Acceptance Criteria:**
- Given the real repo, when the validator, `gen_refs.py --check` and `sync_shared.py --check` run, then they exit 0, and each SKILL.md is ≤ 4,803 characters.
- Given T, when its `tests/` run, then they pass. When the runner loads all scenarios (its no-session validation, if it has one), they load without a setup error.

## Implementation Notes

- rpcn-test needed room too (see the frozen decision). The status-block files gained a `## The block (headless only)` heading so the old text doesn't sit under the new section.
- The T runner records a bad `REFS_VERSION` line as a failed setup for that run (like a failed install), before Claude starts.

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-12-02: 7 findings, 0 high, 1 medium, 5 low, 0 false, 0 maybe-false, 1 intent gap

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | rpcn-test SKILL.md body edits that the plan never authorized | intent gap | resolved by the user | Confirmed: the plan's figures give 4,834 characters, over the cap. The user kept the implementer's two cuts, now written into the frozen block. |
| 2 | The new scenarios can't tell the warning apart: `status_nonempty` passes on the base picks, and `4.120.0`, `4.100.0` or "newer" can appear without it | medium | patch | Confirmed: rpcn-test names the 4.100.0 floor anyway, and the design note's header names 4.120.0. Fix: `reply_contains = ["4.120.0 is newer than 4.100.0"]`, the warning's own words. The `open_questions` content is checked by hand in the record's run output. |
| 3 | The rpcn-test scenario's comment says the warning is the only `open_questions` item, but no check enforces that | low | patch | Confirmed. Fix: the comment says what is checked. |
| 4 | `refs_version` is silently ignored with a `plugin` or `none` comparison arm | low | reject | No scenario combines them, and the fix adds a new validation branch. |
| 5 | The runner's line regex is stricter than gen_refs's `^REFS_VERSION\b.*$` | low | reject | It follows the plan; every installed copy holds the one quoted line gen_refs writes. |
| 6 | rpcn-test's `open_questions` bullet drops the "when given" condition | low | patch | Confirmed against the rpcn-design wording. Fix: add "when given". |
| 7 | A `## The block (headless only)` heading the Code Map didn't ask for | low | reject | It is needed: without it, the old text would sit under the new section. Nothing parses these files. |

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.120.0> uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q`: expected all pass.
- `uv run tools/validate_skills.py`, `uv run tools/gen_refs.py --check`, `uv run tools/sync_shared.py --check`: expected exit 0.
- In T: `uv run --with pytest pytest tests -q`: expected all pass.
- The shared eval record (stories 4.3–4.5) runs after review. It's run by me, not by the implementer.
- **Record:** `evals/results/2026-12-02-04434bf82f00.json` passed (trigger accuracy 1.0; 80 scenarios 2/2 on 4.120.0, lint on 4.100.0 and 4.120.0; $90.44). It covers stories 4.3, 4.4 and 4.5. In all six `newer_binary` runs, the warning is in both the reply and `open_questions` (checked by hand from T `runs/20261202-164134/results.json`).
- **Pushed:** `633d94a..a421f9a`, stories 4.3, 4.4 and 4.5 with their shared record `2026-12-02-04434bf82f00.json`. CI run 47379265755 was green.
