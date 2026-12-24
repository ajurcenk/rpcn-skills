---
title: 'rpcn-design asks a component question only when nothing settles it'
type: 'bugfix'
ticket: '16'
created: '2026-12-24'
status: 'built'
baseline_revision: '43550f9377eb0970543ab5b6cab33eda9aae68d0'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/backlog/story-rpcn-design-asks-a-component-question-only-when-nothing-settles-it.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `questions.md`'s "It is never a behaviour the request states as intent" is read two ways. In the 2026-12-24 full record, one run each of `chain_ordering` and `chain_batching` blocked on an `(ask rpcn-explain)` item about an outcome a pattern already settles. Meanwhile `unsettled_headless` rightly blocks on a stated 24 h expiry.

**Approach:** Reword the rule as story 16's criteria 1–5 say. The outcome the request wants is intent. The only question is whether the chosen component delivers it, and it is open only when nothing settles it: `list`/`fields`, `caches.md`, or a `patterns.md` entry's Note and Basis. Add the three scenarios of criterion 6.

## Boundaries & Constraints

**Always:**
- The edits to `skills/` are confined to `skills/rpcn-design/references/`, and SKILL.md is untouched.
- `uv run tools/validate_skills.py` passes, and so does `uv run tools/sync_shared.py --check`.
- Story 16's Boundaries hold: the four asks, the round-1 `Component` ask, and "never calls rpcn-explain / never from memory".

**Never:**
- Edit other skills, `tools/shared/`, or the test project's `run_scenarios.py` or `arms.toml`.
- Edit existing scenarios other than `rpcn-design__ask_first`.
- Run `run_scenarios.py`, `run_evals.py` (except `--plan`) or any Claude session.
- Commit or push.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Pattern settles ordering | headless, "keep each customer's orders in order" (`chain_ordering`, `pattern_ordering`) | intent plus pattern 6's `max_in_flight: 1`; no `(ask rpcn-explain)`; note `ready` | — |
| Pattern settles the DLQ | headless, batched S3 write, "failed writes go to `clicks.dlq`" (`chain_batching`) | pattern 1's `fallback`; no `[blocking]`; the DLQ form is absent or `[non-blocking] … Picked:`; note `ready` | — |
| Stated drop | "logged and dropped" (`headless_drop`) | intent, no `fallback`, no `(ask rpcn-explain)` | — |
| Stated, unsettled | stated 24 h expiry on `nats_kv` (`unsettled_headless`) | `[blocking] … ? (ask rpcn-explain).`, `draft`, run `blocked` | — |
| Implied reliance (new) | headless, `nats_kv` through `cache` keyed by id, a 24 h expiry stated, the dependence not named | `[blocking]` naming rpcn-explain and `nats_kv`, `draft`, `blocked` | — |
| Design holds either way (new) | headless, `nats_kv` with a 24 h expiry the request says is only a nicety (keys kept longer are fine) | `[non-blocking] … ? (ask rpcn-explain) Picked: …`, note `ready`, run `complete` | — |
| Interactive, four open (`ask_first`) | no component question | round 1 has the four asks and no `Component` ask | — |

</frozen-after-approval>

## Code Map

- `skills/rpcn-design/references/questions.md` §"A component question nothing settles" (~l.123–145):
  - l.126–128 lists what settles a behaviour ("a `patterns.md` Basis"); make that the entry's Note and Basis.
  - l.132–136 is the two-readings paragraph to rewrite, with one example each side (criterion 5).
  - Keep the `[blocking]` / `[non-blocking]` bullets and everything from "The design-time check" on.
- `skills/rpcn-design/references/patterns.md` l.22–25 ("State no behaviour beyond an entry's Basis …") and `note-writing.md` l.8–12: the same settle list. Align their wording only if it contradicts the new rule.
- Pattern 6 (`patterns.md` l.167–182) and pattern 1 (l.28–58) are the settling examples. Do not change their Notes.
- `skills/rpcn-design/SKILL.md` is 4,797 of 4,803 characters. Do not touch it.
- `../rpcn-test-skills/scenarios/rpcn-design__unsettled_headless/` is the template for the new headless scenarios: `install`, `skill`, `allowed_tools`, `no_cd`, `[status]`, `[[report]] ready`, `[[file]] contains/lacks`, `fixtures/<sub>/.keep`, and "This run is unattended: don't ask me anything."
- `../rpcn-test-skills/scenarios/rpcn-design__ask_first/expect.toml`: add `reply_lacks` entries for the `Component` ask and `rpcn-explain`.
- `../rpcn-test-skills/tests/test_run_scenarios.py`:
  - `ShippedUnsettledScenarioTests` (~l.7603) holds structural tests per scenario; add one per new scenario. Its `NAMES` tuple asserts the prompt names the question, so keep the implied scenario out of `NAMES`.
  - `test_ask_first_asks_all_four_and_writes_nothing` (~l.6798) pins `reply_contains`; extend it for the new `reply_lacks`.

## Tasks & Acceptance

**Execution:**
- [x] `skills/rpcn-design/references/questions.md` -- rewrite the rule per criteria 1–5 -- the two readings
- [x] `skills/rpcn-design/references/patterns.md`, `note-writing.md` -- align the settle list wording if needed -- one rule in three places
- [x] `../rpcn-test-skills/scenarios/rpcn-design__implied_ttl/` (new) -- the implied-reliance matrix row
- [x] `../rpcn-test-skills/scenarios/rpcn-design__nonblocking_ttl/` (new) -- the holds-either-way row
- [x] `../rpcn-test-skills/scenarios/rpcn-design__ask_first/expect.toml` -- no `Component` ask
- [x] `../rpcn-test-skills/tests/test_run_scenarios.py` -- structural tests for the three

**Acceptance Criteria:**
- Given the edited references, when `questions.md`'s section is read, then it names "logged and dropped" as no question and TTL on `nats_kv` as one, and says a `patterns.md` entry's Note and Basis settle an outcome.
- Given the repo, when the validator and the drift check run, then both pass and SKILL.md is unchanged.

## Design Notes

The new rule, in substance (wording is the implementer's):
- The outcome the request wants is intent.
- What is asked is only whether the chosen component delivers it, and only when no `list`/`fields` output, `caches.md` entry or `patterns.md` entry (Note and Basis) settles it.
- A pattern settles an outcome by its Note, claiming nothing beyond its Basis.
- A component behaviour the request never states, where the design holds either way, is at most `[non-blocking]`.

## Verification

**Commands:**
- `uv run tools/validate_skills.py && uv run tools/sync_shared.py --check` -- expected: exit 0
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.123.0> uv run python -m unittest discover -s tools/tests` -- expected: OK
- `(cd ../rpcn-test-skills && uv run python -m unittest discover -s tests)` -- expected: OK
- `uv run tools/run_evals.py --test-project ../rpcn-test-skills --plan` -- expected: runs only scenarios installing rpcn-design (plus the new ones and the ungated one); carries the rest

**Smoke run (paid, after the build, on the user's go-ahead, by the parent session):** run `run_scenarios.py --runs 2` on these scenarios:
- the three new or changed ones;
- per retro A2: `headless_drop`, `pattern_ordering`, `pattern_batching`, `pattern_default_dlq`, `pattern_dlq_retry`, `pattern_idempotency`, `chain_ordering`, `chain_batching`, `check_explain_offer`, `check_explain_answered`, `check_explain_not_known`, `unsettled_headless`.

**Smoke run result (2026-12-24, 4.123.0):** all 15 scenarios PASS 2/2, about $20 (`../rpcn-test-skills/runs/20261224-134145/`).

## Review Triage Log

| # | Lens | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|---|
| 1 | quick | the `[blocking]` bullet ("states or relies on it … whether the pipeline does what the request asks") also fits an outcome the request says it can do without, so it overlaps the Else bullet | medium | patch | `nonblocking_ttl`'s "Give each key a 24 hour expiry" matches the blocking bullet word for word; only the Else clause points the other way: the F8 two-readings problem again. Fixed: blocking covers an outcome the request needs; one it can do without goes to Else. |
| 2 | quick | the Else bullet says "leave it out, or at most `[non-blocking]`" with no rule for which, so a correct run can omit what `nonblocking_ttl` requires | medium | patch | Criterion 6 and the matrix row need the branch reached. Fixed: a stated outcome the request can do without is written as `[non-blocking] … Picked:`; an unstated component detail may be left out. |
| 3 | quick | `patterns.md`'s new list says "no entry … or `fields`" (no `list`, bare "entry"), and `note-writing.md` still says "relies on" | low | patch | Direct wording correction so the three places name one settle list. |
| 4 | quick | `implied_ttl`'s prompt is close to `questions.md`'s new TTL example, and neither new scenario checks that the section says the behaviour is unsettled | low | reject | The story names TTL on `nats_kv` as the example; another unsettled behaviour would need new research. `unsettled_headless` has the same checks and the `[blocking] … (ask rpcn-explain).` line plus `draft` already fail a note that claims the TTL from memory as ready. |
| 5 | quick | the `ask_first` test only checks the strings are listed in `reply_lacks`, never that they catch the documented `Component` ask | low | patch | A two-line test against a sample reply; added. |
