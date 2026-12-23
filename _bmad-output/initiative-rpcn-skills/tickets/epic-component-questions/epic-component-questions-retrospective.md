---
epic: epic-component-questions
date: 2026-12-23
verdict: accepted-with-open-items
criteria: declared
headless: false
---

# Retrospective: epic 9, Component questions

## Epic summary

**Tickets** (`tickets.py status`, build order). Stories 9.1 to 9.8 are `done`. Story 9.9 is `built` (state `review`): the build finished it and pushed it (`522ebba`, CI green), but it is not yet marked done. `pending_tickets` is empty.

| Ref | Title | Status | Commit(s) |
|---|---|---|---|
| 9.1 | Tracer: rpcn-explain answers from the binary and the curated facts | done | `59908f7`, `2020a24` |
| 9.2 | rpcn_check source and the per-pin source index | done | `3d1d29a` |
| 9.3 | The pin-roll job checks the source index's coverage | done | `435c664` |
| 9.4 | rpcn-explain reads source at the user's tag | done | `b0d6b79` |
| 9.5 | rpcn-explain offers runs against outside systems, answers without network | done | `87b6faa` |
| 9.6 | The redpanda cache's produce timing is a curated fact | done | `e6720cf` |
| 9.7 | The siblings name rpcn-explain in Not for and Next | done | `ddfaf07` |
| 9.8 | Component-question evals grade answers and their labels | done | `bc70ff1` |
| 9.9 | Refactor sweep | **built** | `522ebba` |

Work outside the epic that landed in its ranges: backlog bug 15 (`160013f`), backlog story 13 (`--retry`, `3c07750`), backlog stories 13 and 14 opened (`9555d68`), the batch D skill fix (`96ff29f`), and the eval records `2bccc49`, `62ef24d`, `663e512` and `8a5ebfb`.

**Ranges.** Each plan's `baseline_revision` runs to the next one. The last range ends at HEAD and is inferred.

| Ticket | Range | Commits |
|---|---|---|
| 9.1 | `dccea16..9555d68` | 5 |
| 9.2 | `9555d68..3d1d29a` | 1 |
| 9.3 | `3d1d29a..62ef24d` | 4 (with bug 15, story 13 and the batch B record) |
| 9.4 | `62ef24d..b0d6b79` | 1 |
| 9.5 | `b0d6b79..87b6faa` | 1 |
| 9.6 | `87b6faa..663e512` | 2 (with the batch C record) |
| 9.7 | `663e512..ddfaf07` | 1 |
| 9.8 | `ddfaf07..8a5ebfb` | 3 (with the fix `96ff29f` and the batch D record) |
| 9.9 | `8a5ebfb..522ebba` (HEAD, inferred) | 1 |

**Evidence inventory**
- **Read:**
  - the epic file;
  - all 9 plans, with frontmatter, Review Triage Log, Verification and smoke-run notes;
  - the `git_evidence.py` output per range;
  - every eval record of the epic, including the 6 gitignored `*.failed-*.json` files, all still present;
  - the test project's local commits `8e1fce2..28bb536`;
  - the previous retro, epic 4's.
- **Read on demand:** the spine (AD-16, AD-4) and the scenario `expect.toml` files the findings cite.
- **Missing:**
  - Story files: none was pulled, and the plans carry the tickets.
  - Run folders: none in the epic folder.
  - Session logs: not read. The working session's transcript exists, but process lessons below come from plans, commits and records, not from it.

**Weighting** (agreed with the user before Phase 1):
1. the eval records: what failed them and what they cost;
2. the regression that 9.7 caused in rpcn-design;
3. source reading and the licence rules.

Stories 9.2, 9.3 and 9.6 got the standard pass only.

## Findings

Sources: **[R]** a record or file read directly; **[L-adv]**, **[L-edge]** and **[L-gap]** the adversarial, edge-case and verification-gap lenses run over the epic diff (`/tmp/…/retro9/epic9.diff`, `t-runner.diff`). Lens findings were re-checked against the file before they were kept.

### Weight 1: what failed the eval records, and what they cost

**F1. The epic's eval spend was $675.85, and 42% of it ($284.27) re-ran a record after a failure.** [R]

| Batch | Runs | Spend |
|---|---|---|
| A (9.1) | `c622f50b94fd.failed-135908` $98.79 (fail); `c622f50b94fd` $82.07 (full, pass) | $180.86 |
| B (9.2, 9.3, bug 15) | `f3f7b6d72ea9.failed-172142` $81.18 (fail); `98bb0091aed5.failed-180827` $88.12 (fail); retry $3.72 | $173.02 |
| C (9.4–9.6) | `52de359762ac.failed-124643` $101.53 (fail); retry $0.57 | $102.10 |
| D (9.7, 9.8) | `b37625662931.failed-152723` $110.08 (fail); `25f8a75d4779.failed-182537` $109.09 (fail); retry $0.70 | $219.87 |

Disposition: accept (the record of cost). Lesson: F3, F5 and F6.

**F2. Every failure was 1 run of 2.** [R] All 7 failing scenarios across the 6 failed records show `passed: 1, runs: 2`. A single run per case would have passed each of them about half the time. Disposition: accept. This is a win: running 2 times per case is what caught them.

**F3. 4 of the 7 failures were a check that only one wording could pass.** [R]
- Two were old scenarios from earlier epics that epic 9 never touched: `rpcn-author__design_not_ready` (batch A) and `rpcn-author__ask_existing` (batch B). Fixed in T `b328ea3` and `0572292`, and audited across 5 scenarios in `bcb5728`.
- Two were the epic's own new scenarios, and each had passed its smoke run: `rpcn-explain__outside_cluster` (batch C, fixed in T `617c38f`) and `rpcn-design__check_explain_answered` (batch D, a label wrapped across lines, fixed in T `28bb536`).

Disposition: fixed. Lesson: a reply check tests a property (unbreakable tokens, a regex, a behaviour check), never one phrase. The audit in `bcb5728` covered 5 scenarios, not the whole suite (A3).

**F4. Retry mode paid for itself at once.** [R] After story 13 (`3c07750`), the three wording-only fixes cost $3.72, $0.57 and $0.70, against $82–110 for a full run. Before it, batch A's wording failure cost a full $82.07 re-run. Disposition: accept. This is a win.

**F5. A retry can't help once a skill changes, so each real defect still cost a full run: $197.21.** [R] Bug 15 (a `skills/` change) forced the $88.12 run. The batch D fix `96ff29f` (rpcn-design and rpcn-explain) forced the $109.09 run. Both re-ran all 86–99 scenarios. `--retry` refuses a different skills hash, by design (`tools/run_evals.py`, story 13 plan). Backlog story 14 (a record per skill) is the lever, and it waits on an AD-13 / AD-14 decision. Disposition: defer (A4).

**F6. Every smoke run covered only the story's own new scenarios, never the existing scenarios of the skill it edited.** [R] Five plans say so:
- 9.1, plan line 155: "the three new T scenarios";
- 9.4, line 127: "the 3 new scenarios plus dedupe_redpanda";
- 9.5, line 119: "the new scenarios";
- 9.7, line 134: "the new scenarios plus each sibling's npx_trigger and npx_miss";
- 9.8, line 132: "the 4 answer cases".

Story 9.7 changed rpcn-design's `questions.md`, and its plan names `rpcn-design__headless_drop` as a model (line 91), yet that scenario was not smoke-run. The regression it then showed (a stated intent became a `[blocking]` component question) surfaced only in the $110.08 batch D record. Disposition: fixed for that case (`96ff29f`). Lesson: A2.

### Weight 2: the regression 9.7 caused in rpcn-design

**F7. The same regression can come back in its non-blocking form, and no scenario would fail.** [L-gap, L-adv; verified]
- `skills/rpcn-design/references/questions.md:141-143` defines `[non-blocking] <q>? (ask rpcn-explain) Picked: <pick>.`, with the note still ready.
- `rpcn-design__headless_drop/expect.toml` lacks only `[blocking]`, `| fallback |`, `.dlq` and "the request named none".
- The `pattern_*`, `chain_*`, `ask_*` and `describe_*` scenarios likewise never check for the absence of `ask rpcn-explain`.

Disposition: fix now. This is free and in the test project only (A1).

**F8. Where the stated-intent rule ends is open to two readings.** [L-adv; verified] `questions.md:131-136` reads "It is never a behaviour the request states as intent". Yet `unsettled_headless` and `check_explain_offer` state an intent ("each key must expire 24 hours after it is written") and expect a `[blocking]` question, while `headless_drop` states one and expects none. The intended line is "the wanted outcome is intent; whether the chosen component delivers it is the question", but the text doesn't say that. Disposition: defer to the next story that touches `skills/`, because a `skills/` change needs a record (A5).

**F9. No scenario covers the rule's real trigger.** [L-adv; verified] Every component-question prompt spells the question out ("whether the nats_kv cache honours the ttl"). None covers:
- a behaviour the request relies on without naming it;
- the `[non-blocking] … Picked:` branch;
- `ask_first` gaining an extra `Component:` ask.

Disposition: defer, since new scenarios are paid (A5).

### Weight 3: source reading and the licence rules

**F10. The RCL paraphrase rule is checked by one phrase, from the half of the answer that doesn't need source.** [L-gap, L-adv; verified] `rpcn-explain__fact_beats_source/expect.toml` has `reply_lacks = ["so a held key never fails the call"]`, which is Add's comment. The question's `get` half is answered from Get's comment, and nothing checks that half. Nothing checks the "paraphrased because of its licence" sentence that `source.md:69-71` requires either. It is the only scenario with an RCL fixture. Disposition: fix now. This is free and in the test project only (A1).

**F11. The RCL rule has no deterministic guard.** [L-adv; verified] `rpcn_check source` returns the full RCL text in `data.text`, with `licence: "RCL"` (seen in the behaviour check below). Only the model's reading of `source.md` keeps wording out of the reply. One possible guard is a runner check that fails when any 6-word run of the fixture's comments appears in the reply. Disposition: defer (A6).

**F12. Two references conflict for RCL components.** [L-adv; verified]
- `answer.md:15` says to quote the first line of a field's description from `fields` under `[binary]`.
- `source.md:66-68` forbids reusing any phrase of an RCL file's text.

For an RCL component, the description is a string inside that file; the `mongodb` fixture's `"The field in the document that is used as the key."` is an example. Neither reference says which rule wins. Disposition: defer, a wording fix in the next `skills/` story (A5).

**F13. Nothing ties `fact_beats_source`'s fixture to the source index's path.** [L-gap, L-edge; verified] The test project's tests check that the fixture folder is `v<newest>` and read a hard-coded `internal/impl/mongodb/cache.go`. They never read `source-index.json`. A pin roll that moves the mongodb cache's file would fail only in a paid run. Disposition: fix now. This is free and in the test project only (A1).

**F14. A binary between two pins gets the floor's index.** [L-adv, L-edge; verified]
- `index_pin_for` (`rpcn_check.py:1851`) picks the nearest lower pin, and the index holds only `4.100.0` and `4.123.0`.
- A user on 4.112.0, which is what `rpk` on this machine reports (behaviour check), gets the 4.100.0 index.
- So a component added after 4.100.0 is "component not indexed" even though their binary lists it, and the message doesn't say the index is behind.

Disposition: defer (A6).

**F15. The build-tag rule skips any file whose build line has a positive tag (`gen_refs.py:264`), and `linux`, `cgo` and `amd64` count too.** [L-adv; verified code, not observed in the index] A `//go:build linux` implementation with a `//go:build !linux` stub would index the stub with no gap. 9.9's docstring names two limits, not this one. Disposition: defer (A6). It has not been seen in the 311 and 315 indexed components.

**F16. When several files register a component, the first sorted path wins silently (`gen_refs.py:356`).** [L-adv] 9.9 documented this. Disposition: accepted as a known limit. Re-open if a spot check finds a wrong path.

**F17. The plain `RPCN_SOURCE_BASE_URL` is honoured in the shipped skill copies, beside `EVAL_RPCN_SOURCE_BASE_URL` (`rpcn_check.py:1714`).** [L-adv, L-edge; verified] The spine's AD-4 note names an `EVAL_`-prefixed override. A stray variable in a user's shell would send source reads elsewhere, still labelled `[source connect vX]`. Disposition: defer, a small spec and code reconciliation (A6).

### Story boundaries: --retry and gate = false

**F18. `--retry` checks only `run_scenarios.py` and `arms.toml` for runner changes (`run_evals.py:727`).** [L-adv; verified] The test project's `skills-lock.json` and `tests/` are not in that list. Disposition: defer, low (A6).

**F19. Two gate edge cases at `run_evals.py:563-572` and `:1094`.** [L-adv, L-edge; verified]
- A requested scenario with no result gets a gated FAIL row even when it is `gate = false`.
- A record where every row is ungated passes, because `all([])` is true.

Disposition: defer, low. Neither case has happened (A6).

**F20. A retry never re-runs a failed ungated scenario, and the carried row isn't marked as carried (`run_evals.py:894`).** [L-adv; verified] The epic Notes' reworded-case result (6/6) was fresh in both batch D runs, so the Notes stand. Disposition: defer, low (A6).

**F21. Runner `[answer]` edge cases.** [L-adv, L-edge; verified in `run_scenarios.py:902-947`] A crashed run would still fail its other checks.
- `label_present` matches by prefix, so a longer, invented fact id passes.
- A reply that is empty passes a table that has only `must_not_match`.
- `{fixtures}` is not URL-quoted inside a `file://` base.

Disposition: defer, low (A6).

### Review process

**F22. The per-story quick reviews worked.** [R] Each plan's Review Triage Log shows 7–10 findings: 9.1 9, 9.2 9, 9.3 8, 9.4 7, 9.5 7, 9.6 8, 9.7 10, 9.8 9, 9.9 8. Almost all were patched, with a few medium ones. Examples: 9.6's claims resting on franz-go, and 9.9's tombstone narrowing, which was reverted. Disposition: accept. This is a win.

**F23. The epic-wide review that epic 4's retro asked for (its A6) did not run before the closing record.** [R] All 9 plans have `review: 'quick'`. This retro's lens pass was the first review of the whole diff, and it found the three cross-story gaps F7, F10 and F13, which each per-story review missed because none saw both sides. Disposition: process lesson (A7).

## Behavior verification

Offline, on `RPCN_BINARY=.cache/rpcn/4.123.0/redpanda-connect`, with no paid session:
- `source caches mongodb` with `EVAL_RPCN_SOURCE_BASE_URL=file://…/fact_beats_source/fixtures/source` returns `ok: true`, `tag v4.123.0`, `benthos_version 4.86.0`, `path internal/impl/mongodb/cache.go`, `licence RCL`, `index_pin 4.123.0` and the full file text.
- `source caches redpanda` with `EVAL_RPCN_SOURCE_BASE_URL=http://127.0.0.1:9` returns `ok: false` with "no network or a TLS failure fetching …: Connection refused".
- `source caches nope` returns `ok: false` with "component not indexed: caches/nope has no entry in the source index for pin 4.123.0".
- Without `RPCN_BINARY`, `rpcn_check` found `~/.local/bin/rpk` at 4.112.0: the between-pins case of F14.

Agent behaviour (the skills' replies) was not exercised here. It rests on the batch D record `evals/results/2026-12-22-25f8a75d4779.json`: 99 scenarios, `passed: true`, trigger accuracy 1.0, `mode: retry` from a full run.

## Previous-retro follow-through

From `epic-release-sync-retrospective.md`, Action items:

| Item (owner) | Landed? | Evidence |
|---|---|---|
| A1: facts in the pin-roll checklist; the validator checks "Applies to" against the index pin, and that a `binary test:` Proof names a real test (Dev) | Yes | `ef64726` (backlog 7); `tools/validate_skills.py:985-1049` and `:830`, `:910` |
| A2: roll 4.122.0, not 4.121.0; close PR #3 (Maintainer) | Yes, as 4.123.0 | `304b6a0`, `5f8e825` (PR #5, v4.123.0) |
| A3: decide the failed records (User) | Yes | `26c253c` gitignores `*.failed-*.json` (`.gitignore:24`) |
| A4: reconcile AD-12's Stamp rule and AD-6 `change@1` (Architect) | Yes | `f763009` |
| A5: backlog stories for the deprecated scan, the pin-roll lifecycle and a shared tools helper (PO) | Yes | `c19ac15`; backlog 9 (`815be68`), 10 (`f06bcad`), 12 (`838a681`) all done |
| A6: a thorough review of the whole epic diff before the closing record (User) | **No** | All 9 plans `review: 'quick'`; no epic-diff review before batch D (F23) |
| A7: a size cut names the condition it removes, with a scenario; T's tests before any record (User) | Yes | 9.7 plan line 46 (trims keep every trigger phrase and every checked word); T's tests ran before each record (Verification sections) |

## Action items

Nothing was applied. Each item was re-checked against its source.

| # | Action | Owner | Kind | Source |
|---|---|---|---|---|
| A1 | **Test project only, free.** (a) Add `(ask rpcn-explain)` to the `lacks` (and `reply_lacks`) of every rpcn-design scenario that must raise no component question: `headless_drop`, `pattern_*`, `chain_*`, `ask_answered`, `ask_go_ahead`, `ask_key_open`, `describe_*` and `newcomer_e2e`, checked against each one's intent. (b) In `fact_beats_source`, add `reply_lacks` phrases from Get's comment and an `[answer] must_match` for the "paraphrased because of its licence" note. (c) Make the fixture test read `source-index.json` and assert the fixture holds the indexed path. Then run T's tests. The checks take effect at the next record, where `--retry` re-runs only the changed scenarios. | Dev (`bmad-build` oneshot) | remediation | F7, F10, F13 |
| A2 | **Process: a smoke run covers the edited skill.** A plan that edits a skill's references names, and smoke-runs, that skill's existing scenarios that exercise the edited rule, not only the new ones. | User, through the plan step | process lesson | F6 |
| A3 | **Finish the wording audit.** Sweep the remaining `reply_contains` phrases in T for checks that only one wording could pass. Move them to tokens, a regex, or a behaviour check (`bcb5728` covered 5). Free. | Dev | remediation | F3 |
| A4 | **Raise backlog story 14** (a record per skill). It needs the AD-13 / AD-14 decision first, and it would have saved most of the $197.21 that skill fixes cost in full re-runs. | Architect with the user, then the PO | decision, then a story | F5 |
| A5 | **The next story that touches `skills/`:** (a) reword the stated-intent rule as outcome versus whether the component delivers it, with one example each side; (b) say whether a `fields` description line may be quoted for an RCL component; (c) add scenarios for a reliance the request implies, the non-blocking branch, and `ask_first` gaining no `Component:` ask. | PO (`bmad-agent-po`), backlog story | spec reconciliation (proposed) + remediation | F8, F9, F12 |
| A6 | **Backlog story, low priority:** a deterministic RCL-reuse check in the runner (F11); the between-pins index lookup, or a clearer message (F14); a third build-tag limit (F15); `EVAL_`-only base URL (F17); the retry and gate edge cases (F18–F20); the runner `[answer]` edge cases (F21). | PO | remediation, deferred | F11, F14, F15, F17–F21 |
| A7 | **Process, second time:** run a thorough review of the whole epic diff before the closing story's record. Epic 4's retro asked for it (its A6), and here it would have caught F7, F10 and F13 before batch D. | User | process lesson | F23 |

**The user's decisions (2026-12-23):**
- **A1 and A3** are built first (below).
- **A2 and A7** are adopted as process rules for the next epic.
- **Epic 9 is closed** with Sofia: story 9.9 is done, and the epic is `done`.
- **A4** waits on the AD-13 / AD-14 decision with the architect: backlog story 14, which now carries a note.
- **A5** is backlog story 16.
- **A6** is backlog story 17. The whitespace item from A3 is included.

**A1, done** (test project commit `4ed7a18`, local; T tests 530 OK):
- **(a) Narrowed to `headless_drop`.** It now lacks `(ask rpcn-explain)`, and its unit test asserts that. It is the only rpcn-design scenario whose request states the outcome itself; a grep of the prompts finds "dropped" only there.
  - The saved notes show the regression's two forms in the pre-fix run `20261222-150424`, and neither form in the post-fix run `20261222-180151`.
  - `pattern_batching` and `chain_batching` write a correct `[non-blocking] … (ask rpcn-explain)` in passing runs. That item asks whether the DLQ gets the batch or its messages, which the request does not state. So the check would fail correct replies there, and they were left out.
- **(b) `fact_beats_source`:**
  - `reply_lacks` adds three one-line phrases from the RCL fixture: "returned as it is" and "whose key field holds key" from Get's comment, and "the same way Set does".
  - `[answer] must_match` adds two independent patterns: the licence named, and a paraphrase stated.
  - All 12 saved replies pass. The only `reply_lacks` hit is the reply that failed before the fix.
- **(c)** The newest-pin fixture test reads `tools/shared/generated/source-index.json` and asserts that the fixture holds the indexed path for `caches/mongodb`, and the indexed benthos version's `go.mod`.

**A3, done, with no change.** Every remaining reply check either holds wording a skill mandates (labels, `Not settled:`, `would connect to`, `Where do failed messages go`, status-block lines), or passed every saved reply:
- `assume_headless` "failure path": 101 replies;
- `change_overwrite` "drop test orders": 18;
- the three `curated fact <id> 4.100.0` checks: 39;
- `no_network` "no network": 8;
- the five `[answer]` tables: 49.

Collapsing whitespace in `reply_contains` would remove the line-wrap failure class, but it is a runner change. `--retry` then refuses, and the next record must be full, so it is added to A6.

## Decision records

The test was applied to the decisions in the nine plans' frozen blocks and notes. No decision passes on its own:
- rpcn-explain is read-only, with no bounded run (9.5): already in spine AD-16 and the epic Notes.
- RCL files are paraphrased (9.4): in AD-16 and `source.md`.
- `--retry` refuses a different skills hash, and a release needs a `mode: full` record (story 13): in `evals/README.md` and the story plan. It is reversible.
- `gate = false` (9.8): reversible and documented in `run_evals.py`.
- A stated intent is never a component question (`96ff29f`): a wording rule, reworded under A5.

No ADR file was written.

## Acceptance verdict

**accepted-with-open-items** (declared criteria). Evidence against Done when:
- rpcn-explain installs through `npx skills` (`rpcn-explain__npx_trigger` and `npx_miss` pass) and labels every claim: `[answer] labels_required` passes in `dedupe_redpanda`, `ttl_redpanda` and `send_timing_redpanda` in record `25f8a75d4779`.
- `rpcn_check source` and the per-pin index ship with offline tests and the pin-roll check (9.2, 9.3; CI green on `522ebba`; behaviour check above).
- The siblings' Not for and Next name rpcn-explain. Every description is at or under 1,024 and every SKILL.md at or under 4,803: rpcn-test 1,016 / 4,738, rpcn-design 1,010 / 4,797, rpcn-author 971 / 4,778 (validator).
- The produce-timing fact is proved on both pins with a `SOURCES.md` row (9.6, `e6720cf`).
- Trigger, miss and answer evals pass in the record, including the redpanda-cache dedupe question, and CI is green.

Open items: F7, F10 and F13 (A1) are verification gaps, not failing behaviour. F8, F9 and F12 (A5) and F11, F14–F21 (A6) are deferred and tracked above. Story 9.9 is at `built`, so its done mark belongs to the close.

## Open questions

- Is A1 built before the epic closes, or after? It changes no skill, so it needs no full record.
- A4: does the user want the AD-13 / AD-14 decision on per-skill records before the next epic? It decides whether real defects keep costing a full run.
- F14: should the source index keep every rolled pin, at the cost of a larger index, or should the message only say that the index is behind?
