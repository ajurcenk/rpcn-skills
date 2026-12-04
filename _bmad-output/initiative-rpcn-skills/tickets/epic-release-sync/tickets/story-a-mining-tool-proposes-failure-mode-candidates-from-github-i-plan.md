---
title: 'A mining tool proposes failure-mode candidates from GitHub issues'
type: 'feature'
ticket: '7'
created: '2026-12-04'
status: 'done'
baseline_revision: '9df7418334fede3f72a7f9073d74fbabd663eee2'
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

**Problem:** Story 4.8 needs at least one failure-mode entry per version 1 skill, in AD-11's shape (Symptom, Cause, Fix, Source, Fixed in), picked by the user from `redpanda-data/connect` bug issues (R7, decision 2026-11-28: a tool proposes, the user picks). Nothing lists the candidates.

**Approach:** `tools/mine_failure_modes.py` reads the repository's closed `bug` issues through `gh` and writes a Markdown candidates file, one section per candidate, for the user to pick from. Each candidate gives the issue URL, a symptom and fix drawn from the issue, the RPCN version that fixed it, and the version 1 skill it fits (rpcn-author, rpcn-design or rpcn-test). It prints a JSON summary. It never writes a skill file.

## Boundaries & Constraints

**Always:**
- **Input:** one paginated `gh api graphql` query for closed issues labelled `bug`: number, URL, title, body, `stateReason`, labels, `closedAt`, the last `ClosedEvent`'s closer (a pull request's repository, number, title, URL, merged state and merge commit, or a commit's oid), and the last 5 comments with `authorAssociation`. The release tags come from `gh release list`.
- **Symptom:** the title, plus the body's first prose paragraph outside fenced code, HTML comments and template headings, cut to 300 characters on a word boundary.
- **Fix:** the closing pull request's title and URL. Otherwise, the last comment by an `OWNER`, `MEMBER` or `COLLABORATOR`, as its first paragraph, cut to 300 characters. Otherwise `none found`.
- **Fixed in:** for a merged closing pull request in `redpanda-data/connect`, the oldest `vX.Y.0` release tag whose history contains the merge commit, found with `gh api repos/redpanda-data/connect/compare/<tag>...<sha>` (`identical` or `behind` means the commit is in that tag). The search is binary over those tags, and each sha's answer is cached for the run. `open` when the issue was closed as `NOT_PLANNED`. Otherwise (closed as completed with no linked fix, or fixed by a `redpanda-data/benthos` PR or a bare commit) `unknown`, with `Hint: first release after the close date: X.Y.Z`, meaning the oldest release published after `closedAt` (decision, user, 2026-12-04). The user confirms the version in 4.8.
- **Skill fit:** a fixed keyword and label table in the tool, checked over title, body and labels in this order:
  - rpcn-test: `lint`, `unit test`, `rpk connect test`, `dry run`, `testing`;
  - rpcn-design: `performance`, `memory`, `buffers`, `rate limits`, `caches`, `backpressure`, `ordering`, `delivery`, `at-least-once`;
  - rpcn-author: everything else, including `bloblang`, `configuration` and component labels.
  
  The candidate names the rule that matched, so the user can see why.
- **Dropped:** issues closed as `DUPLICATE` or labelled `duplicate`, `invalid` or `wontfix`. Also an issue number seen twice, and an issue whose URL already appears in any `skills/*/references/failure-modes.md`. A second issue with the same closing pull request is dropped too, and the kept one (the lowest number) lists it under "Also". Each drop is counted in the summary by reason.
- **Relevance:** a candidate fixed in, or (for `unknown`) hinted at, a version older than the floor (the first line of `tools/rpcn_versions.txt`) is dropped, since no supported binary has the bug. `--all` keeps them.
- **Output:** `--out` (default `.cache/failure-mode-candidates.md`, which is gitignored). Candidates are sorted by skill, then newest closed first. Each section has a `- [ ] pick` line, the five fields, the matched rule, and empty `Cause:` and `Proof:` lines for story 4.8. The candidate order is deterministic for the same `gh` replies. The JSON summary on stdout has `ok`, `out`, `counts` (per skill and per drop reason) and `errors`.
- **Exit codes:** exit 0 on success, 1 on a `gh` failure (its stderr in `errors`), 2 on setup errors (no `gh`, bad arguments).
- **Seams:** every `gh` call goes through a `Runner` as in `pin_roll.py`, so the tests replay recorded replies.

**Never:**
- Write or edit any file under `skills/`, `evals/` or `tools/shared/`. Call Claude or any model. Comment on, label or change an issue.
- The implementation agent never commits, pushes, runs `tools/run_evals.py`, the trigger suite or any paid session, and never makes a network call. Recorded fixtures only. The real run is the user's.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Fixed by a PR | Closed `COMPLETED`, closer is a merged connect PR, commit in `v4.105.0` but not `v4.104.0` | Candidate with every field, `Fixed in: 4.105.0`, a skill and its rule | Exit 0 |
| Not planned | Closed `NOT_PLANNED` | `Fixed in: open`, Fix `none found` or a maintainer comment | Exit 0 |
| No linked fix | Closed `COMPLETED`, no closer (or a benthos PR, or a commit), closed after `v4.110.0` was published | `Fixed in: unknown`, `Hint: … 4.111.0`; hinted before the floor → dropped | Exit 0 |
| Fixed before the floor | Fix in `v4.90.0` | Dropped (`before-floor`); kept with `--all` | Exit 0 |
| Duplicates | `DUPLICATE` reason, `duplicate` label, a repeated number, two issues with one closing PR, a URL already in a `failure-modes.md` | Each dropped and counted by reason; "Also" lists the shared-PR one | Exit 0 |
| Skill fit | Titles hitting each table row, and one hitting none | test / design / author per the table; none → author | Exit 0 |
| gh fails | Non-zero exit from the query | No file written, stderr in `errors` | Exit 1 |
| No gh / bad args | `gh` missing, unknown flag | JSON summary with the reason | Exit 2 |

</frozen-after-approval>

## Code Map

- `tools/pin_roll.py`: copy the `Proc`/`Runner` dataclass and the type alias (85–98), `make_runner` (128) and `vkey` (140), plus the shape of the JSON summary in `main` (425). Don't import from it. Tools stay standalone `uv run` scripts with the `# /// script` header.
- `tools/release.py`: `_ArgError`/`_Parser` (514–520) is the pattern for printing the JSON summary on bad arguments (exit 2). `check_tools` (264) is the pattern for the no-`gh` setup error.
- `tools/rpcn_versions.txt`: the first line is the floor (4.100.0).
- Upstream facts (checked 2026-12-04, read-only):
  - 192 closed `bug` issues;
  - most closers are `none` (closed by hand), about 40 are connect PRs and a few are `redpanda-data/benthos` PRs or bare commits;
  - all closes are `COMPLETED` today;
  - the CHANGELOG rarely names issue numbers, so it isn't a usable source;
  - 4.100.0 was released 2026-07-09.
- New `tools/tests/test_mine_failure_modes.py` and `tools/tests/fixtures/mine/`: recorded GraphQL pages, a release list and compare replies, as JSON. A fake runner keyed on argv serves them. One test per matrix row, plus one test that a second run gives identical output bytes.
- `.github/workflows/ci.yml`: add a "mine_failure_modes tests (recorded gh replies)" step after the release tests (76–77).
- `evals/README.md`: a short "Failure-mode candidates" note under Releasing: run the tool, pick in the file, then story 4.8's entries.

## Tasks & Acceptance

**Execution:**
- [x] `tools/mine_failure_modes.py`: the query, parsing, the skill table, Fixed in, the drops, the Markdown and JSON output, and the docstring.
- [x] `tools/tests/test_mine_failure_modes.py` + `tools/tests/fixtures/mine/`: the matrix rows and determinism.
- [x] `.github/workflows/ci.yml`: the test step.
- [x] `evals/README.md`: the note.

**Acceptance Criteria:**
- Given the recorded fixtures, when the tests run, then every kept candidate has a Source, Symptom, Fix, Fixed in and skill, and nothing under `skills/` changed.
- Given all `tools/` suites, when they run on both pins, then they pass.

## Implementation Notes

- Fixed in falls back to `unknown` plus the hint when a merged connect PR's commit is in no `vX.Y.0` tag yet. When no release follows the close, the hint reads "no release after the close date yet" and the candidate is kept.
- A failed compare call stops the run with exit 1. If one odd merge commit returns 404 on the real run, treat that case as `unknown` in a follow-up.
- Keywords match whole words, ignoring case. The title, the body without comments or fences, and the labels are matched. A non-`bug` label gives the author "component label" rule.
- Review patches: the hint is the earliest-published release; skill fit skips code and comments; `curated_urls` handles Markdown forms and anchors; Fix uses only the last maintainer comment; a direct cache test.
- The GraphQL query and the compare call were written from the API shapes, with no network call. The user's real run is their first live check.

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-12-04: 6 findings, 0 high, 1 medium, 5 low, 0 false, 0 maybe-false

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | `hint_after` takes the lowest version published after `closedAt`, not the earliest published | medium | patch | Confirmed: `min(..., key=vkey)`. Upstream publishes patch releases on older lines after newer minors (`v4.115.3` on 2026-11-29, after `v4.120.0`), so the hint can fall below the floor and wrongly drop a candidate. Fix: earliest by `published`. |
| 2 | `skill_fit` matches the raw body, fenced code and HTML comments included | low | patch | Confirmed: `mine` passes `issue["body"]` unstripped. A pasted `buffer: memory` routes an issue to rpcn-design. Fix: strip comments and fences first. |
| 3 | Literal whole-word match misses `cache`, `buffer`, `rate_limit`, `linter` | low | reject | Real, but the plan's table lists these exact words, and stems would change the table. The user picks every candidate and sees the matched rule. |
| 4 | `curated_urls` misses backticked, bold, bracketed or anchored URLs | low | patch | Confirmed: `\S+` keeps a trailing backtick, and only `).,>` is stripped. Story 4.8 will likely write backticked Sources. Fix: a stricter character class and drop the fragment. |
| 5 | `fix()` falls back to an earlier maintainer comment when the last has no prose | low | patch | Confirmed: the loop `continue`s past it. The plan says the last maintainer comment, else `none found`. Fix: stop at the last one. |
| 6 | The cache test never sends one sha to `find` twice | low | patch | Confirmed: 112 is dropped as `shared-pr` before the lookup. Fix: a direct `FixedInFinder` test. |

## Verification

**Commands:**
- `uv run tools/tests/test_mine_failure_modes.py`: expected all pass, offline.
- `RPCN_TEST_BINARIES=/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.120.0/redpanda-connect uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q`: expected all pass.
- `uv run tools/validate_skills.py`, `uv run tools/gen_refs.py --check`, `uv run tools/sync_shared.py --check`: expected exit 0.
- No eval record: nothing under `skills/` changes.

Pushed: `9df7418..3deba2e` on 2026-12-04; CI run 47409270105 green (mine_failure_modes tests step included).
