---
title: 'The validator blocks deprecated and removed components'
type: 'feature'
ticket: '3'
created: '2026-12-02'
status: 'done'
baseline_revision: '633d94a4332f78bc98f495ec895be755639576b7'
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

**Problem:** Nothing stops skill text from recommending a component that Redpanda Connect has deprecated or removed. Epic 4's first Done-when item ("a change that mentions a removed component is blocked in CI") and R2 need the validator to catch it. Story 4.1's index (`tools/shared/generated/components.json`) now says which components those are.

**Approach:** `tools/validate_skills.py` gains a `deprecated` rule. It reads the index and fails when a component the index marks `deprecated`, or lists in `removed_since_floor`, is used *as a component* in:
- a SKILL.md;
- any file in a skill's `references/`;
- an eval prompt (`evals/*/prompt.md`).

"Used as a component" means:
- a code span whose content is exactly the name, or `<name>:`;
- in fenced code, a line whose YAML key is the name (`<indent>[- ]<name>:`).

Plain prose never matches. The scan covers the component categories only: inputs, outputs, processors, caches, rate-limits, buffers, metrics, tracers and scanners. Bloblang functions and methods are out (decision, user, 2026-12-02), because `meta` is also the assignment keyword and `count` a field name.

The one real hit today, `` `sql` `` in `tools/shared/formats/test-report-format.md` line 107, is reworded to a non-deprecated example and synced. That changes `skills/`, so 4.3 is committed locally and pushed together with stories 4.4 and 4.5 under their shared eval record (decision, user, 2026-12-02).

## Boundaries & Constraints

**Always:**
- **Each failure** names the file, the line and the component, plus its category and status (or "removed since <floor>"). The rule id is `deprecated`.
- **The index is the only source.** A missing or unreadable index is a setup error (exit 2), as a missing `clash-list.txt` is. CI already runs `gen_refs.py --check` first.
- **Where failures go:** failures in a skill's files go in that skill's report. Eval-prompt failures go somewhere the JSON shows, without breaking the current shape, such as a top-level list. Document which in the docstring.
- **Not scanned:** generated files, `SOURCES.md` and the plan and ticket files.
- **The real repo passes** after the `sql` rewording.

**Never:**
- Scan prose, or use an allowlist.
- Change the index or `gen_refs`.
- The implementation agent never commits or pushes, and never runs `tools/run_evals.py`, the trigger suite or any paid session. Leave `T/orders_benthos_test.yaml` alone.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Code span | A reference with `` `kafka` `` | Fails: file, line, `kafka` (input/output, deprecated) | Exit 1 |
| Fenced YAML key | A fenced block with `  kafka:` or `- kafka_franz:` | Fails, naming the line | Exit 1 |
| Key-style span | `` `pg_stream:` `` in a SKILL.md | Fails | Exit 1 |
| Removed component | A name in `removed_since_floor` used in a code span | Fails, "removed since <floor>" | Exit 1 |
| Prose | "Kafka Connect" in `evals/rpcn-test__miss_kafka_connect` and `rpcn-author__miss_kafka_connect`; "kafka" in a sentence | Passes | — |
| Not a component | `` `meta error = error()` ``, `` `batching.count: <N>` ``, `` `kafka_franz_extra` ``, `redpanda` | Passes | — |
| Eval prompt | `` `kafka` `` in an `evals/*/prompt.md` | Fails, naming the prompt | Exit 1 |
| No index | `components.json` missing | — | Exit 2 |
| Real repo | After the `sql` rewording | Passes | — |

</frozen-after-approval>

## Code Map

- `tools/validate_skills.py` (400 lines):
  - the docstring rule list (lines 7–25): add `deprecated`;
  - the `Report` class and the `r.error(rule, msg)` pattern;
  - `check_skill` (334) runs the per-skill checks, and `main` builds the JSON. Add a `check_deprecated` that the per-skill checks call, plus one repo-level pass over `evals/*/prompt.md`;
  - the setup loaders (`load_clash_list` 86, `load_retired` 106): copy their pattern for `load_deprecated` (exit 2 on a missing or malformed file).
- `tools/shared/generated/components.json`: `components` is `{category: {name: status}}`, and `removed_since_floor` is `{category: [names]}`. Its categories also include `bloblang-functions` and `bloblang-methods`, which are excluded.
- Today's deprecated component names (4.120.0):
  - inputs: `kafka`, `kafka_franz`, `pg_stream`, `redpanda_common`;
  - outputs: those plus `sql`;
  - processors: `jira`, `parquet`, `sql`.
- The real hit is `tools/shared/formats/test-report-format.md:107`: "(such as `http_client`, a `redis` cache or `sql`)". Reword it to a current component such as `sql_raw`, or to prose ("a SQL database"), then run `uv run tools/sync_shared.py` (copies in rpcn-author and rpcn-test).
- `tools/tests/test_validate_skills.py` (471 lines): add tests with a temporary root holding a small `components.json`, one per matrix row.
- `.github/workflows/ci.yml`: the validator step already runs; check that the index is present at that point (it's committed).

## Tasks & Acceptance

**Execution:**
- [x] `tools/validate_skills.py`: `load_deprecated`, `check_deprecated`, the eval-prompt pass, and the docstring.
- [x] `tools/shared/formats/test-report-format.md` line 107: the rewording. Then `uv run tools/sync_shared.py`.
- [x] `tools/tests/test_validate_skills.py`: one test per matrix row.

**Acceptance Criteria:**
- Given the real repo, then `uv run tools/validate_skills.py` exits 0.
- Given a copy where one reference says `` `kafka` ``, then it exits 1, naming the file and line.

## Implementation Notes

- Eval-prompt failures go in a new top-level `evals` list (`[{"rule", "message"}]`), always present (empty when clean, and on a setup error); the docstring says so. `skills` and `errors` keep their shape.
- Messages read `<file>:<line> uses `<name>` as a component, which is deprecated (inputs, outputs)`, or `removed since <floor> (<categories>)`. Skill files are named relative to the skill folder, prompts relative to the repo root.
- Skipped inside a skill: `SOURCES.md`, any path with a `generated` segment, and stray files. Non-UTF-8 files are skipped.
- The `sql` hit was reworded to prose ("a SQL database") and synced to rpcn-author and rpcn-test. No change to `.github/workflows/ci.yml`: the index is committed, so it is present when the validator step runs.

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-12-02: 3 findings, 0 high, 2 medium, 1 low, 0 false, 0 maybe-false

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | Fence tracking ignores fence length and info strings, so the nested blocks in `test-report-format.md` and `change-format.md` swap code and prose | medium | patch | Confirmed: `FENCE_RE` captures 3 characters, and a ```` ```` ```` block holds ```` ```json ```` and ```` ```diff ```` blocks. Fix: CommonMark closing (same character, at least as long, no info string). |
| 2 | Keys in `diff` fences are missed (`+    - kafka:`), and removed lines can be flagged | medium | patch | Confirmed: `YAML_KEY_RE` has no diff prefix, and its optional `-\s+` matches a removal. Fix: strip the diff prefix in `diff` fences; check `+` and context lines only. |
| 3 | Non-Markdown files under `references/` get only the code-span check | low | patch | Confirmed; not reachable today (every file is `.md`). Fix: a non-`.md` file is all code. |

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.120.0> uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q`: expected all pass.
- `uv run tools/validate_skills.py`, `uv run tools/sync_shared.py --check` and `uv run tools/gen_refs.py --check`: expected exit 0.
- No record here. Stories 4.4 and 4.5's shared record covers the `skills/` change.
- **Pushed:** `633d94a..a421f9a`, stories 4.3, 4.4 and 4.5 with their shared record `2026-12-02-04434bf82f00.json`. CI run 47379265755 was green.
