---
title: 'rpcn-design takes "I don''t know" for the failure target as a default DLQ marked as an assumption'
type: 'feature'
ticket: '28'
created: '2026-12-30'
status: 'built'
baseline_revision: '720702bde06e69742bf3d6116485af853278e41f'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/backlog/story-rpcn-design-takes-i-dont-know-for-the-failure-target-as-a-default-dlq-marked-as-an-assumption.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** rpcn-design reads "I don't know" about the failure target (or delivery) as "not decided yet": a `[blocking]` decision, no DLQ, a `draft` note. In the 2026-12-30 s3_build runs this left all three notes as drafts, and rpcn-author built three different pipelines from them.

**Approach:** Split "A choice left open" into two cases, as story 28's criteria 1–4 say. A phrasing that leaves the choice to the skill takes the pattern 1 default (or at-least-once) as a `[non-blocking]` pick ending `— an assumption: it was left to me.`, and the note stays ready. "Not decided yet" and a request that says nothing stay `[blocking]`, as today. Add the four scenarios of criterion 5.

## Boundaries & Constraints

**Always:**
- Edits to `skills/` are confined to `skills/rpcn-design/references/`; SKILL.md is untouched.
- The assumption lines are exactly `[non-blocking] Where do failed messages go? Picked: <the DLQ> — an assumption: it was left to me.` and `[non-blocking] Delivery: at-least-once or at-most-once? Picked: at-least-once — an assumption: it was left to me.`
- Headless, each assumption pick also goes in the status block's `open_questions` as `Assumed: …` (note-writing.md, Open decisions).
- Leave-it-to-you phrasings: "I don't know", "no idea", "you decide", "up to you", "whatever is usual". Open phrasings: "not decided yet", "we'll decide later".

**Never:**
- Change the go-ahead line `— the request named none.`, or how a named DLQ, a drop, ordering or the idempotency key are handled.
- Change a headless request that says nothing about failures (still `[blocking]` with `(Suggested: …)`).
- Touch rpcn-author, rpcn-test, rpcn-explain, `tools/`, or the shared files.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Left to the skill, headless | "where failed messages go: I don't know" | default DLQ in Error handling and Components, assumption line, note `ready` | no `[blocking]`, no `the request named none` |
| Left to the skill, interactive request | same words, no "unattended" | no failure-target ask in round 1; same note | — |
| Round 1 answer | answer "Failure target: I don't know" | same note as above | — |
| Delivery left to the skill | "delivery and failed messages: up to you" | at-least-once and DLQ assumption lines, `ready` | — |
| Not decided yet | "we haven't decided yet" | `[blocking]`, no DLQ, `draft` (as today) | — |
| Says nothing, headless | no word on failures | `[blocking] … (Suggested: …)`, `draft` (as today) | — |
| Go ahead | "go ahead with your picks" | `— the request named none.` (as today) | — |

</frozen-after-approval>

## Code Map

- `skills/rpcn-design/references/questions.md` -- "The four asks" (l.31–43: what answers an ask; add that a leave-it-to-you phrasing answers it with the pick), "After the answers" (l.90–101: go-ahead line, keep), "A choice left open" (l.103–121: add the leave-it-to-you case with both example phrasings), "Headless" (l.183–194: the open-target rule now excludes the leave-it-to-you case).
- `skills/rpcn-design/references/patterns.md` -- pattern 1 (l.30–48): the non-blocking cases list "a DLQ asked for without a name" and "an interactive pick the user accepted"; add the leave-it-to-you case and its exact line.
- `skills/rpcn-design/references/note-writing.md` -- Open decisions (l.120–139): `[blocking]` covers a target "nothing settles"; add "(a target left to the skill is a `[non-blocking]` pick: questions.md)" only if needed for consistency. Inside `references/`, so allowed.
- `../rpcn-test-skills/scenarios/rpcn-design__ask_go_ahead`, `ask_answered`, `ask_failure_open`, `pattern_default_dlq` -- shapes to copy (single prompt, `[[report]]` ready, `[[file]]` contains/lacks, `reply_lacks`). `chain_dlq_retry` -- `[[step]]` shape.
- Not to change: SKILL.md (4,805 bytes, at the cap), `tools/shared/`, other skills.

## Tasks & Acceptance

**Execution:**
- [ ] `skills/rpcn-design/references/questions.md` -- add the leave-it-to-you case to "The four asks", "A choice left open" and "Headless", with both example phrasings and both exact lines -- criteria 1–4.
- [ ] `skills/rpcn-design/references/patterns.md` -- pattern 1: add the case and its line to the non-blocking list -- keep pattern 1 and questions.md agreeing.
- [ ] `skills/rpcn-design/references/note-writing.md` -- only if its Open decisions text would contradict the new case.
- [ ] `../rpcn-test-skills/scenarios/rpcn-design__dont_know_dlq/` -- headless; request names the sink and says "where failed messages go: I don't know"; `ready`, contains the assumption line and `| fallback |`, lacks `[blocking]` and `the request named none`.
- [ ] `../rpcn-test-skills/scenarios/rpcn-design__dont_know_delivery/` -- headless; "delivery and where failed messages go: up to you"; contains both assumption lines, `ready`, lacks `[blocking]`.
- [ ] `../rpcn-test-skills/scenarios/rpcn-design__dont_know_ask/` -- interactive; everything else answered, failed messages "I don't know"; `reply_lacks = ["```json", "My pick:"]`, ready note with the assumption line.
- [ ] `../rpcn-test-skills/scenarios/rpcn-design__chain_dont_know_answer/` -- two `[[step]]`s: step 1 interactive, failure target unnamed (reply holds `My pick:`); step 2 restates the request with "Failure target: I don't know" and the other answers; the final note as in `dont_know_dlq`.
- [ ] `../rpcn-test-skills/tests/test_run_scenarios.py` -- adjust any count of rpcn-design scenarios the new folders change.

**Acceptance Criteria:**
- Given the edited references, when read, then "A choice left open" names "I don't know" as leaving the choice to the skill and "we haven't decided yet" as leaving it open.
- Given the existing scenarios `ask_failure_open`, `pattern_default_dlq`, `headless_drop`, `unsettled_headless`, `ask_answered`, `ask_go_ahead`, `chain_dlq_retry`, `pattern_dlq_retry`, when their expect.toml files are compared with the new rule, then none needs a change.

## Review Triage Log

Pass 1 (quick): 8 findings: 0 high, 3 medium, 3 low, 2 false.

| # | Lens | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|---|
| 1 | quick | note-writing.md Error handling "The DLQ destination" still lists only two cases that keep the default DLQ | medium | patch | l.96–104 read nothing-settles ⇒ `[blocking]` with two exceptions; the skill reads it while writing Error handling. Fixed: third case added. |
| 2 | quick | patterns.md pattern 1 says "in two cases" with a third case in a separate sentence | low | patch | Direct wording correction: one list of three cases, each with its line. |
| 3 | quick | "That DLQ also answers delivery" can drop the delivery line when both are left to the skill | medium | patch | `dont_know_delivery` needs both lines (criterion 2). Fixed: the DLQ answers delivery only when delivery is unsaid; both lines when both are left. |
| 4 | quick | a left-to-you ask is called both settled ("The four asks") and left open ("A choice left open", "Headless") | medium | patch | The two readings sat side by side. Fixed: its own section "A choice left to you"; "A choice left open" keeps only the undecided case; the pointers name the new section. |
| 5 | quick | "After the answers" and "Headless" put the assumption suffix on every ask; the left-to-you list gives ordering and the key plain picks | low | patch | Boundary: ordering and the key keep their own picks. Fixed: the suffix is limited to the failure target and delivery. |
| 6 | quick | the scenarios check the suffix as a separate string, so in `dont_know_delivery` the delivery line satisfies it | low | patch | Fixed: the suffix is tied to the failure line with ``dlq` — an assumption: it was left to me.``. |
| 7 | quick | `chain_dont_know_answer` cannot check that step 1 asks round 1 | false | reject | The runner's step keys are prompt, skill and status (`run_scenarios.py` STEP_KEYS); the plan's step-1 check is a harness limit, stated in the scenario's comment. Adding per-step reply checks is runner work outside this story. |
| 8 | quick | `dont_know_ask` uses `reply_lacks = ["My pick:"]`, not the failure-target label | false | reject | `My pick:` is on every round 1 item, so it fails any question, the failure-target one included; the label alone could appear in a summary. |

Verification after the patches: validator and `sync_shared.py --check` exit 0; `tools/tests` 470 OK and the test project 532 OK, on 4.100.0 and 4.123.0.

## Design Notes

"Go ahead" accepts a pick that was shown; "I don't know" hands over a choice nobody checked. So the go-ahead line stays, and the new line says the pick is an assumption. A request that says "go ahead with your picks" follows the go-ahead rule.

## Verification

**Implementer limits:** offline only. Do not commit or push, and do not run `run_scenarios.py`, an eval record (`run_evals.py` without `--plan`), the trigger suite, any paid Claude session, containers or network calls. Leave `../rpcn-test-skills/orders_benthos_test.yaml` alone. `RPCN_TEST_BINARIES` uses absolute paths: `/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.123.0/redpanda-connect`.

**Commands:**
- `uv run tools/validate_skills.py && uv run tools/sync_shared.py --check` -- expected: exit 0; size caps hold.
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.123.0> uv run python -m unittest discover -s tools/tests` -- expected: OK
- `(cd ../rpcn-test-skills && RPCN_TEST_BINARIES=… uv run python -m unittest discover -s tests)` -- expected: OK; the new scenarios load.
- `uv run tools/run_evals.py --test-project ../rpcn-test-skills --plan` -- expected: runs only scenarios installing rpcn-design (plus the new ones); carries the rest.

**Smoke run (paid, after the build, on the user's go-ahead, by the parent session):** `run_scenarios.py --runs 2` on 4.123.0 over:
- the four new scenarios;
- per retro A2: `ask_failure_open`, `pattern_default_dlq`, `headless_drop`, `unsettled_headless`, `ask_answered`, `ask_go_ahead`, `chain_dlq_retry`, `pattern_dlq_retry`;
- `designer-plan/rpcn-design__designer_s3_build`, copied into `scenarios/` for the run and removed after (ours arm: the `assumption` point in each run, the same DLQ in each pipeline).

**Smoke run result (2026-12-30, 4.123.0):** all 13 scenarios PASS 2/2, $24.96 (`../rpcn-test-skills/runs/20261230-152426/`). The four new scenarios and the eight existing ones pass. `designer_s3_build` (four arms, runner fix 6412af5 in place): ours 8.00/8 in both runs (was 6.33 on 2026-12-30) and wins on score; connect-plugin 7.50, skills-repo 7.00, bare 7.00. The judge still ranks ours last (skills-repo > bare > connect-plugin > ours): no durable buffer, 3 retries then a local file. That is story 29.
