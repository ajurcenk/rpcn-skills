---
title: 'The failure-mode miner also proposes open bug issues'
type: 'feature'
ticket: ''
created: '2026-12-04'
status: 'built'
baseline_revision: 'e62fa7ac1177d12529e169aada21315a315ca205'
route: 'oneshot'
route_source: 'pinned'
risk: 'low'
review: 'quick'
review_source: 'pinned'
lenses_ran: [quick]
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The first real run of `tools/mine_failure_modes.py` (story 4.7) kept only one candidate: #4663, for rpcn-author. Every closed bug issue that `--all` adds for rpcn-design or rpcn-test was fixed before the 4.100.0 floor, so it can't affect a supported binary. Story 4.8 needs at least one entry per version 1 skill.

**Approach:** The miner also reads `redpanda-data/connect`'s open issues labelled `bug` (decision, user, 2026-12-04, which widens the ticket's "closed"). An open issue is a candidate with `Fixed in: open` and no hint, and is never dropped as `before-floor`, since it affects current binaries. Its Fix is the last OWNER, MEMBER or COLLABORATOR comment's first paragraph, else `none found`. Its Closed line reads `open`. The duplicate, invalid, wontfix, already-curated and repeated drops apply as before. Tests run on recorded fixtures only, with no network. The docstring and the `evals/README.md` note say open issues are included. Only `tools/` and that README change, so no eval record is needed.

</frozen-after-approval>

## Code Map

- `tools/mine_failure_modes.py`:
  - `QUERY` (86): `states: CLOSED` becomes `states: [OPEN, CLOSED]`, and each node also asks for `state`.
  - `mine` (≈396): an `OPEN` state gives `fixed_in = "open"`, before the NOT_PLANNED check.
  - `Candidate.relevant_version` already returns `None` for `open`, so open issues are never dropped as before-floor.
  - Sorting by `closed_at` sends an empty date last.
  - `render`: `- Closed: open` when there's no `closedAt`.
- `tools/tests/fixtures/mine/issues_page*.json`: add open issues: one design, one test, one already curated and one labelled `duplicate`.
- `tools/tests/test_mine_failure_modes.py`: update the counts and order assertions that the new fixtures change, and add the open-issue tests.

## Implementation Notes

Oneshot: about 30 lines in one tool plus fixtures and tests, and the shape is already settled by story 4.7.

- An open issue ignores its closer (`_closing_pr`): a reopened issue keeps its old ClosedEvent, and that PR is neither its Fix nor a shared-PR group. The intent's "a closer PR can't exist" is not true of reopened issues.
- New fixtures: #120 (design, maintainer comment), #121 (test, none found), #122 (open, already curated), #123 (open, duplicate) and #124 (reopened, old closer is #101's PR). New tests: `test_open_issues` (including a floor above every release) and `test_query_reads_open_and_closed`.
- Verification: 23 of 23 miner tests; the full suite on both pins, 536 passed; the three checks exit 0. After the review patches (docstring, README, a fixture PR number) the miner tests pass again, and the other suites don't read those files.

## Review Triage Log

Quick lens, 2026-12-04: 6 findings, all low, all patched.
- low, patch: the docstring's Fix rule didn't say an open issue ignores its closing PR. Fixed.
- low, patch: the docstring's `shared-pr` rule didn't say open issues never group. Fixed.
- low, patch: the docstring's sort order didn't say open issues sort last. Fixed.
- low, patch: fixture #124's closer had PR number 5099 with #101's PR URL (5001). Changed to 5001.
- low, patch: the `evals/README.md` line wasn't re-wrapped. Fixed.
- low, patch: the docstring's "Fixed in" line was too wide. Fixed.

## Verification

- `uv run tools/tests/test_mine_failure_modes.py`: all pass.
- `RPCN_TEST_BINARIES=/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.120.0/redpanda-connect uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q`: all pass.
- `uv run tools/validate_skills.py`, `uv run tools/gen_refs.py --check`, `uv run tools/sync_shared.py --check`: exit 0.
