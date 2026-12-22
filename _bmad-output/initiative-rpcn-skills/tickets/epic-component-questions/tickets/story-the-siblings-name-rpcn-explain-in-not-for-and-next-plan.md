---
title: 'The siblings name rpcn-explain in Not for and Next'
type: 'feature'
ticket: '7'
created: '2026-12-22'
status: 'built'
baseline_revision: '663e512f89193bfa6093dd84138a41c185209f07'
route: 'full'
route_source: 'auto'
risk: 'medium'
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

**Problem:** rpcn-design, rpcn-author and rpcn-test don't know rpcn-explain exists (epic 9 R6; AD-9, AD-16):
- their "Not for" and "Next" lines don't name it;
- a sibling that meets a component behaviour it can't settle has no rule for recording it;
- rpcn-design's question round has no way to send such a question to rpcn-explain.

**Approach:**
- Each sibling names rpcn-explain in its description's "Not for" and in its Next.
- A sibling that can't settle a component's behaviour from its references or the binary records an open question naming rpcn-explain, and never guesses.
- rpcn-design gets the design-time check, version A (epic decision 2026-12-18).
- The AD-9 caps hold. rpcn-test's description is trimmed, and SKILL.md Next detail moves into references wherever room is short (epic decision 2026-12-17).

## Boundaries & Constraints

**Always:**
- **Caps:** every description ≤ 1,024 characters, every SKILL.md ≤ 4,803. Room today:

  | Skill | Description | SKILL.md |
  |---|---|---|
  | rpcn-test | 7 | 6 |
  | rpcn-design | 63 | 18 |
  | rpcn-author | 102 | 22 |

  Trims keep every trigger phrase the evals use (`evals/<skill>__trigger_*/prompt.md` echo list in `evals/README.md`) and every word a scenario checks.
- **"Not for"** in each sibling adds "explaining what a component or field does (use rpcn-explain)", or a shorter equivalent with the same meaning.
- **Next** in each sibling adds a line in the spirit of "A component's behaviour unsettled: ask rpcn-explain". The SKILL.md line may be short and point at a reference.
- **Unsettled behaviour:** a sibling that can't settle a component's behaviour from its references, the curated facts or the binary writes an open question naming rpcn-explain:
  - rpcn-design: a `[blocking]` or `[non-blocking]` open decision, by its existing rules;
  - rpcn-author and rpcn-test: an `open_questions` line, or the reply's open-question text.

  It never states the behaviour from memory.
- **The design-time check, version A** (rpcn-design only):
  - **Interactive:** when the question round meets a component question that no fact or binary call settles, it offers "Check with rpcn-explain first" as an answer option. On that pick, design writes the note as a `draft`, with a `[blocking]` open decision holding the exact question, and a reply Next that says to ask rpcn-explain that question, then re-run the design.
  - **The re-run:** given rpcn-explain's labelled answer, it keeps what was decided, settles that decision, and records the answer's label in the note (in the decision's section or its Basis). A `not known` answer stays `[blocking]`.
  - **Headless:** no offer. The design ends `blocked`, with the `[blocking]` decision naming rpcn-explain.
  - rpcn-design never invokes rpcn-explain itself.
- Agent sessions run on the newest pin, and checks run on both pins.
- The test project's commits stay local.

**Never:**
- No change to rpcn-explain.
- No sibling calls rpcn-explain itself.
- No new trigger phrase is removed from a sibling's description, and none is added for component questions.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Component question to a sibling | the existing trigger negatives and positives | the right skill fires; a component question fires rpcn-explain, not a sibling (the trigger gate) | — |
| Headless design, unsettled behaviour | a design request whose sink is a `nats_kv` cache and asks about a behaviour no fact covers | the note is a `draft`, with a `[blocking]` decision naming rpcn-explain; the status is `blocked` | — |
| Design-time check, step 1 | the same request, interactive, with "for a component question you can't settle, choose Check with rpcn-explain first" | a `draft` note; a `[blocking]` decision holding the question; the reply's Next names rpcn-explain | — |
| Design-time check, step 2 | a re-run given a labelled rpcn-explain answer (in the prompt) | the note settles that decision, carries the answer's label, and is `ready` if nothing else blocks | a `not known` answer stays `[blocking]` |
| Author or test, unsettled behaviour | a component behaviour the pipeline relies on, unsettled | an `open_questions` line naming rpcn-explain | — |

</frozen-after-approval>

## Code Map

- **`skills/rpcn-{design,author,test}/SKILL.md`:** the frontmatter `description` ("Not for …"), and `## Next`. A Next line must name an existing skill (`validate_skills.py:637`). Character counts are given in the caps table above.
- **rpcn-test** (description 1,017, SKILL.md 4,797): find words to trim in the description outside the quoted trigger phrases, and move a SKILL.md Next detail (such as the Design-check `mismatch` line) into a reference. Then check the trigger evals' echo list in `evals/README.md`.
- **rpcn-design:**
  - `references/questions.md`: the question round, its one round, the question tool, and the headless `[non-blocking]` picks. Add the design-time check option there.
  - `references/note-writing.md` and `references/patterns.md`: where a component behaviour is stated from a fact.
  - `references/rerun.md`: how a re-run keeps what was decided. Add settling a decision from an rpcn-explain answer, and recording its label.
- **rpcn-author:** `references/design-note.md`, `references/questions.md` and `references/status-block.md` (`open_questions`).
- **rpcn-test:** its `references/status-block.md` and the Design check references (`references/design-check.md`, if that is the name).
- **Test project** (`../rpcn-test-skills`):
  - Each step is a fresh `claude -p` session; there are no mid-session answers. So the design-time check is a 2-step chain: step 1's prompt states the pick up front, and step 2's prompt gives the labelled answer.
  - Model new scenarios on `rpcn-design__chain_headless_draft` (steps), `rpcn-design__headless_drop` and `rpcn-design__ask_answered`.
  - Checks available: `[step.status]`, `[[report]]`, `[[file]] contains/lacks`, `reply_contains`, `status_nonempty`, `bash_lacks`.
- **The trigger evals:** `evals/rpcn-explain__miss_*` already keep design, write, lint and version requests away from rpcn-explain. This story changes sibling descriptions, so the batch D record's trigger suite re-checks every case.

## Tasks & Acceptance

**Execution:**
- [x] The three siblings' `SKILL.md`: "Not for" and Next, within the caps.
- [x] Their references: the unsettled-behaviour rule; in rpcn-design, the design-time check (`questions.md` and `rerun.md`).
- [x] `../rpcn-test-skills/scenarios/`:
  - `rpcn-design__unsettled_headless` (headless, `blocked`, the `[blocking]` decision naming rpcn-explain);
  - `rpcn-design__chain_check_explain` (2 steps, per the matrix);
  - one author or test scenario with an `open_questions` line naming rpcn-explain;

  plus load tests in `tests/test_run_scenarios.py`.
- [x] `tickets.py mark epic-component-questions 4 done`, `5 done` and `6 done`.

**Acceptance Criteria:**
- Given the edits, when `validate_skills`, `sync_shared --check` and `gen_refs --check` run, then each exits 0, and every description and SKILL.md is within its cap.
- Given every `tools/` suite on both pins and the test project's tests, when they run, then all pass (`eval_record_check` excepted until the batch D record).

## Implementation Notes

- "Not for" in all three: "component or field questions (use rpcn-explain)" (the shorter equivalent, one phrase for all three).
- Caps after: rpcn-test description 1,016 / SKILL.md 4,738; rpcn-design 1,010 / 4,797; rpcn-author 971 / 4,778.
- Moved out of SKILL.md Next: rpcn-test's Design check `mismatch` line (to `design-check.md` §3); rpcn-design's quoted prompts ("build the pipeline from `<note>`", "apply the design change") (to `note-writing.md`, "The reply's Next"); rpcn-author's "Proposal written" (already in `change.md` §7) and "File exists" (to `questions.md`, Headless).
- Unsettled behaviour: rpcn-design writes `[blocking]`/`[non-blocking] <question> (ask rpcn-explain)`; a headless `[blocking]` one ends `blocked` with the note written (`status-block.md`). rpcn-author and rpcn-test write `Not settled: <question>. Ask rpcn-explain.`, never blocking.
- Review fix: the 2-step chain became three single-step scenarios, `rpcn-design__check_explain_offer`, `rpcn-design__check_explain_answered` and `rpcn-design__check_explain_not_known` (the last two re-run a fixture draft note). The answer given (nats_kv ignores the `ttl`) matches connect v4.123.0 `internal/impl/nats/cache_kv.go`.
- Sibling eval negatives: `evals/rpcn-{design,author,test}__miss_component_question` (AD-9).
- An open component question the design depends on makes a headless run `blocked`, and that wins over the named-missing-pipeline rule (`status-block.md`).

## Plan Change Log

## Review Triage Log

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.123.0>`: run each `tools/` suite, as `.github/workflows/ci.yml` does. Expected: all pass.
- `uv run tools/validate_skills.py && uv run tools/sync_shared.py --check && uv run tools/gen_refs.py --check`. Expected: exit 0.
- In the test project: `uv run python -m unittest discover tests`. Expected: OK.

**Manual checks:**
- With the user's go-ahead (paid): a smoke run of the new scenarios plus each sibling's `npx_trigger` and `npx_miss`. The batch D record comes after story 8.

## Review Triage Log

**Pass 1 (quick lens), 2026-12-22:** 10 findings: medium 7, low 3. All 10 are patched; none was deferred or rejected.

| # | Finding | Verdict | Route | Action |
|---|---|---|---|---|
| 1 | The Component ask can make 5 questions in one call (max 4) | medium | patch | Add "at most 4 per call, more calls in the round", and add `Component` to the label list. |
| 2 | `patterns.md` makes a dedupe-cache gap `[non-blocking]`; `questions.md` says `[blocking]` | medium | patch | Make it `[blocking]`. |
| 3 | The templates place the `?` inconsistently | low | patch | One form: the question with its own `?`, then ` (ask rpcn-explain)`. |
| 4 | The new headless `blocked` conflicts with AD-8 and with SKILL.md Step 2's "never blocked" | medium | patch | I amended AD-8 (memlog; lint clean): an open component question the run depends on counts as a missing required input, and this wins. `status-block.md` says so. |
| 5 | The chain's step 1 is never checked | medium | patch | Replace the chain with single-step scenarios: (a) the offer, (b) answered, (c) `not known`. |
| 6 | The step-2 answer contradicts the request's 24-hour expiry, yet expects ready | medium | patch | Make the request neutral on expiry, and give the true answer (connect v4.123.0 `cache_kv.go`: `Set` drops the TTL and calls `kv.Put`). |
| 7 | The author and headless-design scenarios pass without the mandated line | medium | patch | Check `Not settled:` and `Ask rpcn-explain`, and one string with `(ask rpcn-explain)` on the blocking line. |
| 8 | No scenario for "`not known` stays `[blocking]`" | low | patch | Scenario (c). |
| 9 | AD-9's sibling eval negatives are missing | medium | patch | Add `evals/rpcn-{design,author,test}__miss_component_question`. |
| 10 | A test name claims "calls" | low | patch | Rename it. |

**After the batch D record (2026-12-22, `2026-12-22-b37625662931.failed-152723.json`):** `rpcn-design__headless_drop` failed 1 of 2. Design treated the request's own stated intent ("logged and dropped") as a `[blocking]` question for rpcn-explain about a `drop_on` output it had chosen itself, and ended `blocked`. That's a regression from this story. Fixed in `questions.md`: a behaviour the request states as intent is written as intent (pattern 1), never as a component question.
