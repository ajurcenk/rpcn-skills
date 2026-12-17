---
title: "rpcn-author's change proposals stay in their lane and go stale with their note"
type: 'feature'
ticket: '11'
created: '2026-12-17'
status: 'built'
baseline_revision: '838a6811ed53195309a299cddaab8acad35efb0c'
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

**Problem:** The A4 review found four gaps in rpcn-author's change mode:
- **M1:** AD-6 doesn't say which files Author may apply diffs to.
- **M2:** a `change@1` proposal leaves out a design note it was only read against, so it stays `ready` after the note changes.
- **M3:** a new headless request writes over an unapplied proposal with no record.
- **F4:** rpcn-author doesn't ship `handoff-header.md`, which its format docs cite.

**Approach:**
- AD-6 names Author's apply targets.
- A proposal lists a ready note it read as its last input.
- Before writing over a proposal whose inputs all still match, Author says so in the reply and in `open_questions`.
- `shared.txt` ships the header doc.
- Two new scenarios prove the behaviour.

## Boundaries & Constraints

**Always:**
- `change@1` stays `change@1`. Listing one more input is additive: old proposals still check, and readers already treat a `<name>.design.md` input as the note (`apply-report.md` §2).
- A not-ready or missing note is still not an input, since it was not used.
- Writing over a proposal never blocks the run. A proposal that is stale, or whose `hash --check` exits 2, is written over without the report. On exit 2, the reply says the old proposal could not be checked.
- rpcn-author's SKILL.md stays unchanged.
- Spine edits keep AD IDs stable, and each change gets a `memlog.py append` entry.
- T commits stay local.

**Never:**
- No change to `rpcn_check.py`, apply-report.md's target list, interactive change mode, rpcn-design or rpcn-test.
- No `superseded` status for `change`.
- No edits to existing scenarios except one added check in `rpcn-author__chain_design_change`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Design change, ready note | headless "apply the design change" | the proposal's `inputs` ends with `- file: <name>.design.md` | — |
| Note changes later | rpcn-design re-runs the note | the proposal's `hash --check` reports `ready: false` | Step 7 refuses, as today |
| Departure | a diff against the note | the note is listed once, last | — |
| Unapplied proposal exists | `<name>.change.md`, all inputs `match` | the new proposal replaces it; the reply quotes the old Request; `open_questions` names it; status `complete` | — |
| Stale or draft-stale old proposal | an input changed or is missing | written over, no report | — |
| Old proposal unreadable | `hash --check` exits 2 | written over; the reply says it could not be checked | never stops the run |

</frozen-after-approval>

## Code Map

- `tools/shared/formats/change-format.md`: the source of `skills/rpcn-author/references/change-format.md`. Never edit the copy by hand; run `uv run tools/sync_shared.py` after editing.
  - Header `inputs` (~l.24-40): the note bullet becomes "when §1 read it (a ready note) or a diff changes it". Delete the "only read against … is not an input either" sentence.
  - Status (~l.52): `superseded` stays unused. Add that a writer reports an unapplied proposal it replaces (`change.md` §5).
  - The readiness list and the example stay as they are. The rpcn_check tests hash the example.
- `skills/rpcn-author/references/change.md`:
  - §5 "The other files are every file §1 read but the note…" (~l.140-146): the note becomes the last input whenever §1 read it ready, whether or not a diff changes it.
  - §5 "an existing one is written over" (~l.154): first run `rpcn_check.py hash --check <dir>/<name>.change.md`. When every `data.inputs[].state` is `match`, the old proposal was never applied: the reply names it and quotes its Request, and `open_questions` gets one line. §7 Headless lists that line.
  - §1's "(the one command here)" is about §1 only. Leave it.
- `skills/rpcn-author/shared.txt`: add `formats/handoff-header.md references/handoff-header.md`, then sync. rpcn-design and rpcn-test already carry it.
- `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md` AD-6 (l.130-170):
  - **Proposing changes:** name the targets (the second table row's files, plus Deviations rows and `updated:` from Author's own proposal only). Any other target is reported and never applied; its owner applies it. Replace "a new request replaces it whole" with "…replaces it whole, and the reply and status block name an unapplied proposal it replaces; `superseded` is not used for `change`".
  - **Readiness:** add the bullet "a hand-off's `inputs` lists every file it was made from, a design note it was only read against included".
  - Frontmatter `updated:` is 2026-12-17.
  - Log each change in `.memlog.md` with `uv run _bmad/scripts/memlog.py append --workspace <that folder> --type decision --text "…"`, plus a closing `--type event` entry.
- T = `../rpcn-test-skills/scenarios/`:
  - `rpcn-author__design_change_edit/fixtures/bill/` (`invoice_post.yaml` and a ready note the pipeline doesn't yet match): fixtures for the stale scenario.
  - `rpcn-author__change_apply/fixtures/shop/` (`order_relay.yaml` and a ready, unapplied proposal, "drop test orders…"): fixtures for the overwrite scenario.
  - `rpcn-author__chain_design_change`: a multi-step model (`[[step]]`, `[step.status]`).
  - `rpcn-author__change_stale`: the no-stray-file glob list.
  - Runner keys: `reply_contains`, `status_nonempty`, `[[report]] ready`, `unchanged`.

## Tasks & Acceptance

**Execution:**
- [x] `tools/shared/formats/change-format.md`, then run `sync_shared`: make the inputs and Status edits above.
- [x] `skills/rpcn-author/references/change.md`: make the §5 and §7 edits above.
- [x] `skills/rpcn-author/shared.txt`: add the header line, run `uv run tools/sync_shared.py`, and confirm `--check` exits 0.
- [x] The spine's AD-6 and `.memlog.md`: make the edits above. Run `uv run .claude/skills/bmad-architecture/scripts/lint_spine.py` on the spine, or the lint the skill's `references/reviewer-gate.md` names, and get it clean.
- [x] T `scenarios/rpcn-author__change_note_stale/` (new): two headless steps.
  - Step 1: rpcn-author, "Apply the design change in bill/invoice_post.design.md to my Redpanda Connect pipeline. This run is unattended: don't ask me anything." It writes the proposal only, and the proposal contains `- file: invoice_post.design.md`.
  - Step 2: rpcn-design, "Update the design note bill/invoice_post.design.md: <a small change>. This run is unattended: …".
  - Final checks: `[[report]]` on the proposal with `ready = false`; the pipeline is `unchanged`.
- [x] T `scenarios/rpcn-author__change_overwrite/` (new): copy change_apply's fixtures. The prompt asks for a different change, such as "Change shop/order_relay.yaml so a failed post is retried 3 times. This run is unattended: …".
  - Checks: status `complete`; artifacts are the proposal; the pipeline is `unchanged`; the proposal contains the new request and lacks "drop test orders"; `reply_contains` names "drop test orders"; `status_nonempty = ["open_questions"]`.
- [x] T `scenarios/rpcn-author__chain_design_change/expect.toml`: add `"- file: order_push.design.md"` to the step 3 proposal's `contains`.
- [x] T: run the test project's tests (`uv run python -m unittest discover tests` or its README's command) and fix any that are affected, such as a scenario count.

**Acceptance Criteria:**
- Given the edits, when `uv run tools/validate_skills.py`, `uv run tools/sync_shared.py --check` and `uv run tools/gen_refs.py --check` run, then each exits 0.
- Given both pins, when every `tools/` test suite runs (as CI's steps do), then all pass.
- Given T, when its tests run, then all pass, and both new scenarios load in `run_scenarios.py --list` or the runner's dry check.

## Implementation Notes

- `tools/tests/test_validate_skills.py`: rpcn-author now carries `references/handoff-header.md`, which SKILL.md never names (SKILL.md stays unchanged), so the validator gives one more `file-refs` warning. The rpcn-author test accepts it, as it accepts failure-modes.md's.
- `change_overwrite` asks for 5 retries, not 3: `http_client`'s default `retries` is 3, so a request for 3 could be met already and write no proposal.
- `change_note_stale` step 2's change: "peaks are now 60 messages per second" (the note says 40).
- Each new scenario has a unit test in the test project's `ShippedAuthorScenarioTests` (fixtures byte-identical to their source scenario, the stray-file globs).
- `status-block.md` (not in the Code Map) still lists "an exit 2" as `blocked`; `change.md` §5 says the overwrite check's exit 2 never blocks. Left as is.
- `tools/eval_record_check.py` fails until the eval record is re-run: the skills hash moved.

## Plan Change Log

## Review Triage Log

**Pass 1 (quick lens), 2026-12-17:** 7 findings: high 1, medium 3, low 2, false 1. Six are patched; one is rejected.

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | `change_note_stale` top-level `skill = "rpcn-author"`, but the last step is rpcn-design | high | patch | `run_scenarios.py:3395` checks `ex["skill"]` against the last step's session (README l.374), so it fails every run. Set it to `rpcn-design`. |
| 2 | change-format Example leaves out the note, though its `orders.yaml` has a ready example note | medium | patch | test-report-format l.250-265 lists `orders.design.md` for the same pipeline. An agent copying the template would leave the note out. Add one lead-in line saying the example has no note beside it; the hashed block stays unchanged. |
| 3 | AD-6 Readiness bullet is a rule for writers in the reader's list | medium | patch | A reader can't check what a file was "made from", and `hash --check` doesn't. Move the rule to Frontmatter `inputs`. |
| 4 | `eval_record_check` fails in CI | false | reject | The plan expects this: the record is the Manual check after review, and the story's Verify item is met when it passes. It is not a defect in the diff. |
| 5 | `status-block.md` says any exit 2 blocks, contradicting §5's exit 2 never blocking | medium | patch | `status-block.md:29`. Add §5's check to its exception, next to Step 2's note check. SKILL.md l.28 stays as it is (frozen Always: SKILL.md unchanged). `change.md` §5 is the specific rule. |
| 6 | §7 lists §5's line on the `complete` path only | low | patch | A draft that writes over an unapplied proposal ends `blocked` and would drop the line. Say it applies on both paths. A one-clause fix. |
| 7 | AD-6 "from its own change proposal only" could be read as forbidding §6's interactive Deviations Edits | low | patch | The table row already allows AD-7 Deviations entries. One clause says direct Deviations Edits under AD-7 stay allowed. |

## Design Notes

- **No `change@2`:** an extra input only makes a proposal go stale sooner. Its sections, item shape and readiness list stay the same.
- **"Unapplied" means every input still matches.** An applied proposal always changed `inputs[0]` or another input, so it no longer matches. A draft whose inputs all match is reported as well, since it was never applied either.

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.123.0>`: run each `tools/` test suite, as `.github/workflows/ci.yml` does. Expected: all pass.
- `uv run tools/validate_skills.py && uv run tools/sync_shared.py --check && uv run tools/gen_refs.py --check`. Expected: exit 0.
- `git diff --stat`. Expected: only the files above, plus the copied `change-format.md` and the new `handoff-header.md` copy.

**Manual checks:**
- After review, and with the user's go-ahead, a smoke run of the two new scenarios plus `chain_design_change` (`run_scenarios.py --runs 2`), then the eval record (about $80).
