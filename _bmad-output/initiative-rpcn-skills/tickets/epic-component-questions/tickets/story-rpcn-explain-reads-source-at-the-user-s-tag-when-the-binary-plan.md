---
title: "rpcn-explain reads source at the user's tag when the binary and facts don't settle it"
type: 'feature'
ticket: '4'
created: '2026-12-18'
status: done
baseline_revision: '62ef24d5e9f5508430e0f6556f3ea0ef15404697'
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

**Problem:** rpcn-explain answers only from the binary and the curated facts, so a question neither settles ends as `not known`, even though the source at the user's version would settle it (epic 9 R4; AD-16 source 3).

**Approach:**
- rpcn-explain reads source as AD-16's third source. First it fetches the component's file with `rpcn_check source`, then at most 5 more files with `--path` along the code path.
- Those claims are labelled `source <repo> <tag>`.
- It applies the ranking and conflict rule, and never quotes a Redpanda Community License (RCL) file.
- The skill ships the source index.
- The test project gets the runner keys and scenarios that prove all of this.

## Boundaries & Constraints

**Always:**
- **Source order (AD-16):** the binary, then curated facts in their range, then source at the user's tag. A fact outside its range ranks below source.
- **On a conflict:** the higher source wins, and the reply names both.
- **Fetching:**
  - only through `rpcn_check source` and `source --path`, with no WebFetch and no other URL;
  - at most 5 `--path` calls per question;
  - an index miss, a `--path` exit 2, or a component file that doesn't settle it gives `not known`, with what would settle it, under the AD-16 Gaps rule;
  - a fetch's own exit 2 (network, rate limit, tag) never blocks the run: that claim is `not known`, naming the error.
- **Labels:**
  - `source connect v<version>`, or `source benthos v<tag>` with the benthos tag that `data.tag` gives;
  - when `data.index_pin` differs from the binary's version, the reply says which pin's index found the file.
- **Licence:** when `data.licence` is `RCL` or `unknown`, the reply paraphrases and quotes nothing beyond identifiers (field, function and type names). An Apache-2.0 or MIT file may be quoted in short lines.
- **Size and layout:**
  - SKILL.md stays at or under 4,803 characters, and the description changes only to name the `source` label (user, 2026-12-21), with the detail in `references/answer.md` or a new `references/source.md`;
  - `shared.txt` gains `generated/source-index.json generated/source-index.json`.
- **Sessions and checks:** agent sessions run on the newest pin, and checks run on both pins. The test project's commits stay local.

**Never:**
- No source reading for a question the binary or an in-range fact already settles.
- No Docs MCP (out of v1), no run against the user's systems (that is story 5), and no change to rpcn-design, rpcn-author or rpcn-test.
- Never quote an RCL or `unknown`-licence file beyond identifiers.

**Decisions (2026-12-18, user):**
- **Scenario 1 (only source settles) reads real GitHub** at the pinned tag: one `source` call plus at most 5 `--path` calls per run. Eval runs need network.
- **The conflict rule is proved with fixture source files.** A new runner key, `env`, takes `EVAL_`-prefixed variables only, and a `{fixtures}` value means the run's fixture folder. It sets `EVAL_RPCN_SOURCE_BASE_URL` to the scenario's `fixtures/source/` tree, where one file contradicts an in-range fact, so the fact wins and the reply says so. Story 5 reuses the key.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Only source settles | a component question with no fact, on an outside-services component | `rpcn_check source` called; claim labelled `source connect v4.123.0`; at most 5 `--path` calls; no file written | — |
| Fact against source | an in-range fact and a source file that disagree | the fact wins; the reply names both sources and says the fact won | — |
| Fact out of range | a fact whose range doesn't cover the binary | source wins, and the reply says the fact is out of range | — |
| Not indexed | a Bloblang method (not in the index) | `not known`, what would settle it, and an issue text | — |
| Fetch fails | `source` exits 2 (no network) | that claim is `not known` with the error; the run is `complete` | never `blocked` |
| RCL file | `data.licence` is `RCL` | paraphrase only | — |
| Nearest pin | `data.index_pin` ≠ binary version | the reply names the index pin | — |

</frozen-after-approval>

## Code Map

- **`skills/rpcn-explain/SKILL.md`** (3,725 characters, so about 1,078 of room): Steps 1–4 are binary, `list`/`fields`, facts and answer. Step 3 or a new step points to the source rules: "when Steps 2–3 leave a claim open, read `references/source.md`". Never add `source` before then.
- **`skills/rpcn-explain/references/answer.md`:** the labels (add `source <repo> <tag>`), the ranking and conflict wording, and the Gaps rule.
- **`skills/rpcn-explain/shared.txt`:** add the index line, then run `uv run tools/sync_shared.py`. `rpcn_check` looks for `<skill>/generated/source-index.json` (`rpcn_check.py:1821-1823`), and the validator skips `generated` paths (`validate_skills.py:506`).
- **The `rpcn_check source` contract** (`tools/shared/rpcn_check/SCHEMA.md`, `## source`): `data` is `{repo, tag, benthos_version, path, url, licence, text, index_pin}`, plus the exit-2 messages. The test-only base URL is `EVAL_RPCN_SOURCE_BASE_URL` (`rpcn_check.py:1714`), and the token is never sent to it.
- **Test project runner** (`../rpcn-test-skills/run_scenarios.py`; expect keys at :189-193; `check_bash_lacks` :864; `session_env` :3039):
  - `bash_contains = [str]`: each string is in some Bash call;
  - `bash_max = {"<substring>" = N}`: at most N Bash calls contain the substring;
  - `env`: `EVAL_`-prefixed variables only, where a `{fixtures}` value means the run's fixture folder (Decisions).
  - Each key gets unit tests in `tests/test_run_scenarios.py`.
- **Scenarios:** `../rpcn-test-skills/scenarios/rpcn-explain__*`, modelled on `rpcn-explain__dedupe_redpanda`: headless, no Write or Edit, `no_cd`, `[status]` with `artifacts = []`.
- **Curated facts:** `tools/shared/facts/caches.md`, with every fact at `Applies to 4.100.0–4.123.0`. No fact is out of range on the newest pin, so the out-of-range row is proved by `answer.md` wording and the review. The fact-beats-source row is proved by the fixture scenario.

## Tasks & Acceptance

**Execution:**
- [x] `skills/rpcn-explain/`: add the source step to SKILL.md, write `references/source.md` (or extend `answer.md`), add the `shared.txt` index line, and sync.
- [x] `../rpcn-test-skills/run_scenarios.py` and `tests/test_run_scenarios.py`: add `bash_contains` and `bash_max` and `env`, with unit tests.
- [x] `../rpcn-test-skills/scenarios/`:
  - `rpcn-explain__source_only` (scenario 1);
  - `rpcn-explain__fact_beats_source` (fixture source through `env`);
  - `rpcn-explain__not_indexed` (a Bloblang method).

  Plus unit tests that the scenarios load.
- [x] `tickets.py mark epic-component-questions 2 done`, `3 done`, and `mark backlog 15 done`, `13 done`.

**Acceptance Criteria:**
- Given the edits, when `validate_skills`, `sync_shared --check` and `gen_refs --check` run, then each exits 0.
- Given every `tools/` suite on both pins and the test project's tests, when they run, then all pass (`eval_record_check` excepted until the batch C record).

## Implementation Notes

- SKILL.md (4,241 characters): the intro allows `source` only at Step 4; a new Step 4 "Read source, only for an open claim" names `references/source.md` and both `source` forms; Answer is now Step 5. Description unchanged.
- `references/source.md` (new): the call rules (component file first, at most 5 `--path` along the code path from a fetched file, never a guessed path), Bloblang functions and methods `not known` with no call, the `source <repo> <tag>` label and file citation, the index-pin line, exit-2 handling, the licence rule and the conflict rule.
- `references/answer.md`: the `[source <repo> <tag>]` label, an out-of-range fact leaves the claim open for source, and a Ranking section with a fixed `Conflict: [<higher>] wins over [<lower>]: …` line (what the fixture scenario matches). `references/status-block.md`: a `source` exit 2 never blocks.
- `shared.txt` gains the source index line; `sync_shared` copied it to `skills/rpcn-explain/generated/source-index.json`.
- Test project: `bash_contains`, `bash_max` and `env` keys (`{fixtures}` is the run folder's absolute path, which holds the copied fixtures; a token with no fixtures/ folder is a setup error; only `EVAL_` names, checked again in `session_env`). `run_claude` takes `extra_env`, passed for single and chained runs.
- Scenarios: `rpcn-explain__source_only` (the `redis` cache's `get` on a missing key, real GitHub), `rpcn-explain__fact_beats_source` (the `mongodb` cache; an RCL fixture `cache.go` at v4.123.0 whose add is an upsert, against `dedupe-mongodb-needs-a-unique-key-field`), `rpcn-explain__not_indexed` (the Bloblang method `parse_duration`; the prompt names rpcn-explain because of the description's Bloblang exclusion). A unit test fails when the fixture tag no longer matches the newest pin.

## Plan Change Log

## Review Triage Log

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.123.0>`: run each `tools/` suite, as `.github/workflows/ci.yml` does. Expected: all pass.
- `uv run tools/validate_skills.py && uv run tools/sync_shared.py --check && uv run tools/gen_refs.py --check`. Expected: exit 0.
- In the test project: `uv run python -m unittest discover tests`. Expected: OK.

**Manual checks:**
- With the user's go-ahead (paid): a smoke run of the 3 new scenarios plus `rpcn-explain__dedupe_redpanda`. The batch C record comes after stories 5 and 6.

## Review Triage Log

**Pass 1 (quick lens), 2026-12-21:** 7 findings. 5 are patched, 1 is rejected, and 1 is an intent question for the user.

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | An inherited `RPCN_SOURCE_BASE_URL` or `EVAL_RPCN_SOURCE_BASE_URL` overrides the scenario, so `source_only` might not read real GitHub | medium | patch | `session_env` copies all of `os.environ`, and `_source_base` checks the plain name first. Strip both names before the scenario's `env` is applied. Add a test. |
| 2 | The `index_pin` line misfires on every `--path` call (`null` ≠ version) | medium | patch | `cmd_source` sets `index_pin` only on the component branch. The rule applies only to the component call, when `index_pin` is non-null. |
| 3 | `not_indexed` doesn't forbid a `source` call, and its comment contradicts `source.md` | low | patch | Add `rpcn_check.py source` to `bash_lacks` and fix the comment. |
| 4 | Nothing stops `fact_beats_source` from reading the fixture tree with Read | medium | patch | The fixtures sit in the session's working directory. Add `read_lacks = ["source/redpanda-data"]` to both source scenarios. |
| 5 | The matrix row "Fetch fails" has no proving scenario | medium | reject | Epic decision (2026-12-17, set check ask 3): story 5 owns the no-network simulation. Its scenario proves this row in the same batch C record. |
| 6 | The description's "(binary, curated fact or not known)" now leaves out `source` | low | intent question, resolved | The user chose (a), 2026-12-21. The description now says "(binary, curated fact, source or not known)", 1,020 characters, and the frozen Always records the change. The batch C record's trigger suite checks the routing. |
| 7 | The out-of-range conflict line asks to state a claim that "Which facts apply" calls unused | low | patch | For out of range, the reply says a curated fact for `<range>` doesn't cover `<version>`, without stating its claim as fact. |

**After the batch D record (2026-12-22):** `rpcn-explain__fact_beats_source` failed 1 of 2. The reply paraphrased the RCL fixture, but reused one of its comment's phrases word for word, without quotation marks. Fixed in `source.md`: paraphrase means new wording, with no phrase of the file's comments or text reused.
