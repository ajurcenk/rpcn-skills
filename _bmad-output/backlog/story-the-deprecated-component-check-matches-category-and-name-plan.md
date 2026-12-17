---
title: 'The deprecated-component check matches category and name'
type: 'bugfix'
ticket: '10'
created: '2026-12-16'
status: 'built'
baseline_revision: '815be6884898de06b7c14b493ae3b43b23c8dca0'
route: 'full'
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

**Problem:** The deprecated scan (story 4.3) flattens the index to bare names. A name deprecated in one category is then blocked in every category. In today's index:
- `sql` is a stable cache but deprecated as an output and a processor.
- `jira` and `parquet` are stable inputs but deprecated processors.

So `sql:` under `cache_resources` fails CI (epic 4 retro F2).

**Approach:**
- `load_deprecated` keeps each name's categories.
- When a blocked name is a YAML key in fenced code or a YAML file, the scan finds the nearest section key above it at a smaller indent (within the same fence or file), maps that key to a category, and blocks the name only where it is deprecated or removed in that category.
- A code span, or a key with no section above it, keeps today's any-category rule.

## Boundaries & Constraints

**Always:**
- The section keys map to categories as follows:
  - `processors` and `processor_resources`: processors
  - `input`, `inputs` and `input_resources`: inputs
  - `output`, `outputs` and `output_resources`: outputs
  - `cache_resources`: caches
  - `rate_limit_resources`: rate-limits
  - `buffer`: buffers
  - `metrics`: metrics
  - `tracer`: tracers
  - `scanner`: scanners
- The nearest such ancestor wins, so a `processors:` list inside an `input:` judges its keys as processors.
- The message names the category: "uses `sql` as an output, which is deprecated (outputs, processors)".
- Diff-fence handling, the Proof-line skip and the files that aren't scanned stay as they are.

**Never:**
- No change to the code-span rule.
- No change to the index or gen_refs.
- No YAML parser: line indentation only, as the scan works line by line today.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Stable here | fenced `cache_resources:` then `  - label: x` then `    sql:` | passes | — |
| Deprecated here | fenced `output:` then `  sql:` | fails, as an output | — |
| Nested processors | fenced `input:`, `  generate: {}`, `  processors:`, `    - jira:` | fails, as a processor | — |
| Stable input | fenced `input:` then `  jira:` | passes | — |
| No section above | fenced `sql:` at column 0 | fails (any category) | — |
| Code span | `` `sql` `` in prose | fails (unchanged) | — |
| Removed in its category | a name in `removed_since_floor.outputs` under `output:` | fails | — |
| Fence resets context | a `cache_resources:` fence, then a new fence with `sql:` at the top | the second fails (any category) | — |

</frozen-after-approval>

## Code Map

- `tools/validate_skills.py`:
  - `load_deprecated` (~238) builds `name -> {status: [categories]}` and returns `name -> text`. Return a structure that keeps the categories, for example `name -> {category: status}`, and build the "why" text from it where messages are made (~429).
  - Every caller passes `blocked` through: `check_deprecated`, `check_eval_prompts`, `deprecated_messages` and `run`. Keep the signatures simple: one type change.
  - `deprecated_uses` (~368) is the line loop. Track a stack of `(indent, category or None)` for YAML key lines inside a fence or an all-code file, and reset it when a fence opens or closes. On a blocked key, the category is the nearest ancestor entry with a category. A list item `- key:` counts its indent at the key's column, after the dash.
  - It returns `(lineno, name)` today. Add the category (`None` when there is none) so the message can name it.
  - `YAML_KEY_RE` (~169) already allows `- ` list prefixes.
- `tools/tests/test_validate_skills.py`:
  - The deprecated tests (~546–650) build a skill reference with a fixture index. Add an index with a name that is stable in one category and deprecated in another, as in today's real `sql`.
  - Add a test per matrix row.
  - `RealRepo.test_reference_with_kafka_fails` (~1215) must still pass.

## Tasks & Acceptance

**Execution:**
- [ ] `tools/validate_skills.py` -- categories kept, section tracking in `deprecated_uses`, the message names the category, and the docstring is updated -- the fix
- [ ] `tools/tests/test_validate_skills.py` -- a test per matrix row, plus a fixture index with a split-category name -- coverage

**Acceptance Criteria:**
- Given the edits, when every `tools/` suite runs on 4.100.0 and 4.123.0, and the validator and drift checks run, then all pass, and no existing deprecated test changes its expectation.

## Implementation Notes

- `load_deprecated` now returns `name -> {category: status}` (status is `deprecated` or `removed since <floor>`; deprecated wins if both). `deprecated_why` rebuilds the old "deprecated (inputs, outputs)" text in the same order, so existing messages are unchanged.
- New constants `SECTION_CATEGORIES` (the Always mapping) and `CATEGORY_NOUNS` ("an output", "a processor", "a rate limit", "a metrics exporter", ...). With no category the message says "as a component", as before.
- `deprecated_uses` keeps a stack of `(key column, category or None)` for YAML key lines in code, popping entries at column >= the current key's; a list item's column is the key's, after the dash. The stack resets when a fence opens or closes. It returns `(lineno, name, category)`.
- Tests: the shared fixture index gained `jira` (stable input, deprecated processor), `sql` as a stable cache, and `old_out` in `removed_since_floor.outputs`. One test per matrix row, plus a YAML-file case. No existing expectation changed.
- Verified: both `tools/` suites on 4.100.0 and 4.123.0 (623 passed), `validate_skills.py`, `gen_refs.py --check`, `sync_shared.py --check` all exit 0. Against the real index, `sql` under `cache_resources` and `parquet` under `input` pass, and `parquet` under a nested `processors:` fails.

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-12-16: 3 findings, 0 high, 0 medium, 3 low, 0 false, 0 maybe-false

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | The Proof-bullet comment is detached from `FACT_PROOF_LINE_RE` by the new constants | low | patch | Confirmed: the new blocks sit between the comment and its constant, so the comment reads as describing `SECTION_CATEGORIES`. |
| 2 | The module docstring's `deprecated` rule still has no category condition | low | patch | Confirmed: only `deprecated_uses`'s docstring was updated, and the plan's task says the docstring is updated. |
| 3 | One new line is about 108 characters | low | patch | Confirmed: style only, and the wrap is a direct fix. |

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.123.0/redpanda-connect uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q` -- expected: all pass
- `uv run tools/validate_skills.py`, `uv run tools/gen_refs.py --check`, `uv run tools/sync_shared.py --check` -- expected: exit 0
