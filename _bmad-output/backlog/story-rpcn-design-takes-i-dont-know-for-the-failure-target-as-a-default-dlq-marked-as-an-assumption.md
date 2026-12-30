---
id: 28
type: story
title: "rpcn-design takes \"I don't know\" for the failure target as a default DLQ marked as an assumption"
parent: none
covers: []
after: []
assignee: ""
refined: true
hitl: false
risk: medium
---

# rpcn-design takes "I don't know" for the failure target as a default DLQ marked as an assumption

## Description

When nothing settles where failed messages go, rpcn-design writes a `[blocking]` open decision, adds no `fallback` or DLQ, and leaves the note `draft`. Run headless, it may only add `(Suggested: <the DLQ>)`. That holds even when the user said "I don't know". In the HTTP to S3 build scenario, where the request gives exactly that answer, all 3 runs missed the test plan's check "proposes a default for failed messages and marks it as an assumption". rpcn-author then built three different pipelines from the same kind of draft: one wired the suggested DLQ as a Deviation, one had no DLQ (`reject_errored` only), and one was different again. The judge said the runs disagree with each other and the notes are left as drafts.

This story makes an explicit "I don't know", or a request that leaves the choice to the skill, a default DLQ written as a `[non-blocking]` pick marked as an assumption: `[non-blocking] Where do failed messages go? Picked: <default DLQ> — an assumption: it was left to me.` The note stays ready. A request that says nothing about failures, in an interactive run, still gets the `[blocking]` question.

## Requirements

1. **"I don't know" hands the choice to the skill**
   **Given** a request, or an interactive round 1 answer, that says the user doesn't know or leaves it to the skill where failed messages go ("I don't know", "no idea", "you decide", "up to you", "whatever is usual")
   **When** rpcn-design writes the note
   **Then** the failure target is the pattern 1 default, written in Error handling and Components (a `fallback` row and the DLQ output) as if the request had named it
   **And** Open decisions holds exactly `[non-blocking] Where do failed messages go? Picked: <the DLQ> — an assumption: it was left to me.`
   **And** the note is `ready`, in both modes
   **And** an interactive run whose request already says this asks no failure-target question in round 1

2. **The same for the delivery guarantee**
   **Given** a request or answer that leaves the delivery guarantee to the skill in the same words
   **When** rpcn-design writes the note
   **Then** it picks at-least-once, writes `[non-blocking] Delivery: at-least-once or at-most-once? Picked: at-least-once — an assumption: it was left to me.`, and the note stays `ready`

3. **"Not decided yet" stays open**
   **Given** a request or answer that says the choice is not decided yet, or will be decided later ("we haven't decided where failed messages go yet")
   **When** rpcn-design writes the note
   **Then** it is `[blocking]`, no DLQ or `fallback` is added, and the note is `draft`, as today

4. **A request that says nothing stays as today**
   **Given** a headless request that says nothing about failures
   **When** rpcn-design writes the note
   **Then** the failure target is `[blocking]` (with the headless `(Suggested: …)`), and the note is `draft`, as today

5. **Scenarios** (in `../rpcn-test-skills`)
   - new: a headless design whose request says "where failed messages go: I don't know" gets the assumption line, the `fallback` and DLQ rows, and a `ready` note, and the note lacks `[blocking]` and `the request named none`;
   - new: an interactive chain whose round 1 answer to the failure target is "I don't know" gets the same;
   - new: a headless design whose request leaves delivery "up to you" gets the at-least-once assumption line and a `ready` note, lacking `[blocking]`;
   - new: an interactive design whose request says "failed messages: I don't know" asks no failure-target question in round 1 (`reply_lacks` the failure-target label);
   - `designer-plan/rpcn-design__designer_s3_build` scores its `assumption` point in 3 of 3 ours runs, and the three pipelines route a failed write to the same DLQ. Its `assumption` point only matches "assum" anywhere in DESIGN.md, so the new scenarios carry the proof.

Verify:
- `tools/` test suites (both pins) and the test project's tests pass; the validator's size caps hold.
- `questions.md`, "A choice left open", names one phrasing that leaves the choice to the skill ("I don't know") and one that leaves it open ("we haven't decided yet").
- A smoke run passes the new scenarios and the existing ones that exercise the rule: `ask_failure_open`, `pattern_default_dlq`, `headless_drop`, `unsettled_headless`, `ask_answered`, `ask_go_ahead`, `chain_dlq_retry`, `pattern_dlq_retry`, plus `designer_s3_build` copied in for the run (ours arm only matters; about $15–20 in all).
- Before the record, `uv run tools/run_evals.py --plan` is shown to the user; a scoped eval record then passes and turns CI R12 green.

## Constraints

- Only `skills/rpcn-design/references/` changes: `questions.md`, and `patterns.md` pattern 1 only if its wording needs the new line. SKILL.md is at its size cap.
- Agent sessions run on the newest pin; checks run on both pins.

## Boundaries

- Must not change: the "go ahead" line, `[non-blocking] Where do failed messages go? Picked: <the DLQ> — the request named none.`
- Must not change: a request that names a DLQ, or says failures are dropped, is handled as today.
- Must not change: ordering and the idempotency key keep their own picks.
- Must not change: rpcn-author's, rpcn-test's and rpcn-explain's references.

## References

- test plan — `../tmp/redpanda-connect-designer-tests.md` (local, outside the repo), "redpanda-connect-designer" test instructions
- test runs — `../rpcn-test-skills/runs/20261230-140556/` (triggers), `-140559` (vague), `-140602` (dupes_first), `-140605` (dupes_build), `-140608` (s3_build)
- skill — `skills/rpcn-design/references/patterns.md`, "1. DLQ for failed writes"
- skill — `skills/rpcn-design/references/questions.md`, "A choice left open" and "Headless"
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-8 and AD-16

## Notes

- Source: the test plan above, run on 2026-12-30 in 4 arms (ours, bare, connect-plugin, skills-repo), 3 runs each, $44.94 in all. Ours was the only arm that never wrote YAML before asking (0 of 6 first replies; bare 5 of 6). In both build scenarios the blind judge ranked ours last, and ours cost 2–3× more. Unit tests passed on 4.100.0 and 4.123.0 in every run of every arm.
- The test scenarios are `rpcn-design__designer_*` in `../rpcn-test-skills` (uncommitted when this was written).
- The test plan says to change one rule at a time and rerun all scenarios.
- Decision (2026-12-30, approved by the user): "I don't know", "no idea", "you decide", "up to you" and "whatever is usual" leave the choice to the skill; "not decided yet" and "we'll decide later" leave it open.
- Decision (2026-12-30, approved by the user): a headless request that says nothing about failures stays `[blocking]` (criterion 4); changing that is a separate story if the test plan's results call for it.
- Decision (2026-12-30, approved by the user): rpcn-author building from a draft is out of scope; this story removes the draft in the case the test plan found.
- Decision (2026-12-30, approved by the user): the delivery guarantee gets the same rule (criterion 2), because `questions.md` treats the two asks together.
- Decision (2026-12-30, approved by the user): one assumption line for both the request and a round 1 answer: `— an assumption: it was left to me.`
- Decision (2026-12-30, approved by the user): "go ahead" after a shown `My pick:` accepts it and keeps the line `— the request named none.`; "I don't know" or "you decide", before a pick is shown or as the answer, gets the assumption line; a request that says "go ahead with your picks" follows the go-ahead rule.
- Open question: this changes rules set in epic 9 and story 16; whether the spine wording for AD-16 and AD-8 needs a line, settled with Winston during the build.
- Story 16 also edits `questions.md`; it is built and committed (196e009) and waits only for the eval record, so this story builds on its text.
