---
title: 'Tracer: rpcn-explain answers a component question from the binary and the curated facts'
type: 'feature'
ticket: '1'
created: '2026-12-17'
status: 'built'
baseline_revision: 'dccea16a6c371cf3b0a18e9250a81844f30ed3f9'
route: 'full'
route_source: 'auto'
risk: 'high'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/initiative-rpcn-skills/tickets/epic-component-questions/epic-component-questions.md'
  - '{project-root}/_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** No skill answers a bare component question such as "can the `redpanda` cache back a `dedupe`?", so the model answers it from memory, and gets it half wrong (epic 9, R1; AD-16).

**Approach:** Add `skills/rpcn-explain`. It answers from `rpcn_check` (binary, list, fields, lint) and the curated facts, labels every claim, and offers an issue text for each `not known` claim. It writes nothing in the project. Trigger evals and a scenario in the local test project prove it.

## Boundaries & Constraints

**Always:**
- SKILL.md ≤ 4,803 characters, description ≤ 1,024 with `Use when the user says "…"`, and the AD-12 stamps (`plugin-version` "0.1.0", `rpcn-refs-version` the index pin).
- Labels per AD-16: `binary <version>`, `curated fact <id> <low>–<high>`, `not known`.
- The AD-16 Gaps rule applies to every `not known` claim.
- Headless status per AD-8: `artifacts` `[]`, `checks.lint` `skipped` unless it linted, `checks.tests` `skipped`, each `not known` claim in `open_questions`, and `blocked` only when `binary` exits 2.
- The "Not for" names designing (rpcn-design), writing or changing (rpcn-author), and testing or linting (rpcn-test) a pipeline, plus Bloblang language questions.
- Shared files reach the skill through `shared.txt` and `sync_shared` only.
- T commits stay local.

**Never:**
- No source reading, no `rpcn_check source`, no Docs MCP, no WebFetch.
- No change to rpcn-design, rpcn-author or rpcn-test (their "Not for" lines are story 7).
- No run against the user's brokers or services.
- No new runner keys in T. The `[answer]` table is story 8.

**Decisions (2026-12-17, user):**
- The tracer uses `binary`, `list` and `fields`, and `lint` only on a file the user names. It does not use `run` or `blobl`, and the skill gets no Write tool. Bounded `run` arrives with story 5.
- A curated-fact label names the fact: `curated fact <id> <low>–<high>`, such as `curated fact dedupe-redpanda-lets-repeats-through 4.100.0–4.123.0`. This adds detail to AD-16's label.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Dedupe on redpanda | headless "Can the redpanda cache back a dedupe?" | says repeats pass through, with a `binary 4.123.0` label and a `curated fact 4.100.0–4.123.0` label; `complete`, `artifacts` `[]`; no Write | — |
| Not settled by binary or facts | a field behaviour no fact covers | `not known` with what would settle it, and an issue text; an `open_questions` entry | never a guess |
| Design request | "design a pipeline that dedupes orders" | rpcn-explain does not fire | — |
| No binary | `binary` exits 2 | `blocked`, the reason is the binary error | — |

</frozen-after-approval>

## Code Map

- `skills/rpcn-design/`: the model layout. It has `SKILL.md` (frontmatter keys at `tools/validate_skills.py:154`), `shared.txt`, `references/` (one level deep) and `scripts/rpcn_check.py` (synced).
- **No skill registry exists.** gen_refs (`gen_refs.py:190`) and sync_shared glob `skills/*`, and release (`release.py:202`) uses `git ls-files`. Add a README table row (`README.md:7-13`).
- **The new `skills/rpcn-explain/shared.txt`:**
  - `rpcn_check/rpcn_check.py scripts/rpcn_check.py`
  - `facts/caches.md references/caches.md`
  - `formats/handoff-header.md`: not needed, since it writes no hand-off.
  - Failure modes, both sources:
    - `failure-modes/author-test.md references/failure-modes.md`, which satisfies `check_failure_modes`, `validate_skills.py:764`;
    - `failure-modes/design.md references/failure-modes-design.md`, a distinct destination that `sync_shared.py:122` allows.

  Confirm that the validator accepts the second line, and change the rule only if it doesn't.
- **References** (hand-written):
  - `answer.md`: the steps, the labels, the Gaps issue text, the fact citation ``(`caches.md`, `<id>`)``, and the rule that a fact outside its range is unused;
  - `status-block.md`: model it on `skills/rpcn-design/references/status-block.md:3-22`, including the newer-binary line.

  Keep SKILL.md short and push detail into these files.
- **Validator rules to pass:**
  - name (l.563; "explain" is not in `tools/clash-list.txt`);
  - description (l.626);
  - stamps (l.345);
  - `## Next` (l.1049);
  - deprecated names in `evals/*/prompt.md` (l.487, 508);
  - facts citations (l.929-1046).
- `tools/tests/test_validate_skills.py:1264` `RealRepo`: the whole repo must exit 0. Add an rpcn-explain warnings assertion beside rpcn-author's (l.1315).
- **Evals** (`evals/README.md:3-40`):
  - positives `rpcn-explain__trigger_<slug>/` (`graders/fired.md`);
  - negatives `rpcn-explain__miss_<slug>/` (`graders/not-fired.md`, `input_match` on `rpcn-explain`).

  Existing all-`rpcn-*` negatives must stay silent. These are most at risk: `rpcn-test__miss_explain_bloblang`, `rpcn-test__miss_broker_health`, `*__miss_kafka_connect`, `rpcn-design__miss_kafka_streams`. Word the description to exclude them, and leave them unchanged.
- **T scenarios:** model them on `scenarios/rpcn-design__npx_trigger` and `npx_miss` (`install`, `skill`, `silent`). The checks are `reply_contains`, `reply_lacks`, `write_lacks`, `status_nonempty`, `[status]` (with `artifacts = []` matched exactly) and `no_cd`. `[status].checks` allows only `lint` and `tests` (`run_scenarios.py:70`). Add a unit test in `tests/test_run_scenarios.py` beside `ShippedAuthorScenarioTests` (l.3451).
- **Facts:** `tools/shared/facts/caches.md`, ids `dedupe-redpanda-lets-repeats-through` (l.85), `dedupe-ristretto-lets-repeats-through` (l.91), `redpanda-cache-reads-the-whole-partition` (l.105), and the `*-drops-repeats` ids.

## Tasks & Acceptance

**Execution:**
- [x] `skills/rpcn-explain/SKILL.md`, `shared.txt`, `references/answer.md` and `references/status-block.md`: write the skill. Then run `uv run tools/sync_shared.py`, then `uv run tools/gen_refs.py` if needed for the stamps.
- [x] `README.md`: add the skill's row.
- [x] `evals/rpcn-explain__trigger_*` (3: the dedupe cache, a field's default, "which cache survives a restart") and `evals/rpcn-explain__miss_*` (3: a design request, a write request, a lint request).
- [x] `tools/tests/test_validate_skills.py`: add the RealRepo assertion for rpcn-explain.
- [x] T `scenarios/rpcn-explain__dedupe_redpanda/`: headless, `install = ["rpcn-explain"]`, `allowed_tools` without Write or Edit, `no_cd`. Checks:
  - `[status]` complete with `artifacts = []`;
  - `reply_contains` the binary label, the curated-fact label and `dedupe-redpanda-lets-repeats-through`;
  - `write_lacks` the project.
- [x] T `scenarios/rpcn-explain__npx_trigger/` and `npx_miss/`: modelled on rpcn-design's, plus a unit test in `tests/test_run_scenarios.py`.
- [x] Run every `tools/` suite on both pins, `validate_skills`, `sync_shared --check`, `gen_refs --check`, and T's tests.

**Acceptance Criteria:**
- Given the new skill, when `uv run tools/validate_skills.py` runs, then it exits 0 with no rpcn-explain error.
- Given `uv run tools/sync_shared.py --check` and `gen_refs.py --check`, when they run, then both exit 0.
- Given every `tools/` suite on both pins and T's tests, when they run, then all pass (`eval_record_check` excepted until the record).

## Implementation Notes

- The validator accepts the second failure-modes line (`failure-modes/design.md references/failure-modes-design.md`) unchanged; no rule changed. SKILL.md names all five references, so rpcn-explain has no warnings (RealRepo asserts `[]`).
- SKILL.md is 3,643 characters, its description 964.
- T's labels are matched pin-free (`binary 4.`, `curated fact dedupe-redpanda-lets-repeats-through 4.100.0`), so a pin roll leaves the scenarios as they are; the skill's own text still asks for `binary <version>` and the full `<low>–<high>` range.
- A failure-mode entry has no id or range, so `answer.md` labels it `curated fact <Source URL>`, applying while the binary is below its Fixed in.
- `tools/tests/test_release.py` listed the three skills by hand; it now lists rpcn-explain too.
- `evals/README.md` gains the rpcn-explain rows.
- Review fix: the failure-mode label is now `curated fact <## title> <low>–<high>`, the facts label's shape (from 4.100.0 up to its Fixed in, excluded, or `4.100.0–open`); the `curated fact <Source URL>` form above is gone.
- Review fix: rpcn-explain copies `facts/outside-services.md`, so `deprecated_uses` (`tools/validate_skills.py`) now judges an outside-services line in a facts copy in the category it names (`- `sql` (cache)` passes; a cache-deprecated name still fails).

## Plan Change Log

## Review Triage Log

**Pass 1 (quick lens, plus one finding of my own), 2026-12-17:** 9 findings, all medium or low and all real. All 9 are patched; none is deferred or rejected.

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | `answer.md` adds a fourth label, `curated fact <Source URL>`, for failure modes | medium | patch | The frozen Always allows only three label forms. Label a failure mode `curated fact <its ## title> <the range it states>`, in the same shape. |
| 2 | `answer.md` says "exactly one label" and also "both labels" | medium | patch | A model following the first line drops the binary label, and the dedupe scenario needs both. Change it to "at least one label; a claim two sources back carries each". |
| 3 | No AD-15 "read from source" note for facts proved by source reading | medium | patch | `dedupe-redpanda-lets-repeats-through` has a source-reading Proof, and rpcn-design says so (`patterns.md:141`). Add the rule to `answer.md`. |
| 4 | `shared.txt` lacks `facts/outside-services.md` | low | patch | AD-16 says every facts file is listed. Add the line and sync. |
| 5 | `SOURCES.md` rows don't name rpcn-explain's copies | low | patch | Rows 31-33, 37 and 38 (AD-15 Provenance). Name the new copies and `failure-modes-design.md`. |
| 6 | "never offer to run anything against them" contradicts AD-16 | medium | patch | AD-16 says such a run is offered with its exact config and never done unasked. Keep "never run". Allow offering the exact check for the user to run. |
| 7 | `evals/README.md`: the near-miss paragraph and the echo list are stale | low | patch | Add rpcn-explain's miss kinds, and list its 3 positives as echoes of the description. |
| 8 | Collides with rpcn-test's binary and version questions (`rpcn-test__trigger_rpk_version`) | medium | patch | The "Not for" doesn't name binary or version checks. Add "checking the binary or its version (use rpcn-test)" and a miss case `rpcn-explain__miss_binary_version`. |
| 9 | (mine) "Not for … Kafka … questions" also excludes Connect's Kafka components | medium | patch | A question about `kafka_franz` fields would be routed away. Reword to "Kafka itself (brokers, Kafka Connect, Kafka Streams)". |

## Design Notes

- One `references/answer.md` keeps SKILL.md small: SKILL.md has Steps 1–4 (binary, pick the question's components with `list` and `fields`, the facts in range, answer with labels) and points into it.
- An alternative cache the answer suggests must have a `*-drops-repeats` fact, never `ristretto` (its fact says it lets repeats through).

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.123.0>`: run each `tools/` suite, as `.github/workflows/ci.yml` does. Expected: all pass.
- `uv run tools/validate_skills.py && uv run tools/sync_shared.py --check && uv run tools/gen_refs.py --check`. Expected: exit 0.
- In T: `uv run python -m unittest discover tests`. Expected: OK.

**Manual checks:**
- After review, and with the user's go-ahead: a smoke run of the three new T scenarios, then the eval record (batch A).
