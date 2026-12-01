---
title: 'A weekly job opens a pin-roll pull request for a new RPCN release'
type: 'feature'
ticket: '2'
created: '2026-11-30'
status: 'done'
baseline_revision: '3f591c4b00566d75b152fedf7935867651c98633'
route: 'full'
route_source: 'auto'
risk: 'high'
review: 'quick'
review_source: 'pinned'
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/initiative-rpcn-skills/tickets/epic-release-sync/epic-release-sync.md'
  - '{project-root}/_bmad-output/initiative-rpcn-skills/plan-pin-roll-4-117-0.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A new RPCN release is noticed only when someone looks, so AD-14's "references regenerated within a week" depends on memory. The last pin roll (`plan-pin-roll-4-117-0.md`) was done by hand.

**Approach:** Add a tool, `tools/pin_roll.py`, and a scheduled workflow, `.github/workflows/pin-roll.yml`, that runs weekly and on demand. When the newest RPCN release is newer than the newest pin, the tool:
1. replaces the newest pin in `tools/rpcn_versions.txt`, keeping the floor;
2. fetches and checks its binary;
3. runs `gen_refs` (index, `REFS_VERSION` and the skill sync).

The workflow then pushes a `pin-roll/v<version>` branch and opens a pull request. It never merges. The pull request's body is a checklist of what the job can't do:
- run `run_evals.py` locally and push the record (epic decision, 2026-11-28);
- re-prove the SOURCES.md rows on the new pin;
- update the tested-pin wording in `SCHEMA.md` and `questions.md`.

The pull request uses `GITHUB_TOKEN`. The maintainer turns on the repository setting "Allow GitHub Actions to create and approve pull requests" (Settings → Actions → General → Workflow permissions) before the first run; that is this story's hitl step (decision, user, 2026-11-30). A personal access token and the branch-plus-issue option were declined. When the setting is off, the job still pushes the branch and exits non-zero with the setting's name.

## Boundaries & Constraints

**Always:**
- **Releases:** only a published release counts. Drafts, prereleases and tags with a suffix (`-rc1`) never do. The floor (first line of `rpcn_versions.txt`) never changes.
- **Idempotent:** with no newer release, nothing changes and no branch is pushed. With a `pin-roll/v<version>` branch or an open pull request for that version already there, nothing new is pushed or opened.
- **Testable offline:** the release query and the git and `gh` calls go through seams that tests replace with fixtures. The tests use no network.
- **Workflow permissions:** only what it needs: `contents: write` and `pull-requests: write`, no other secrets, and never `pull_request_target`.
- **Known limitation:** a pull request opened with `GITHUB_TOKEN` starts no CI run. The checklist says the maintainer's record push starts it.

**Never:**
- Merge, auto-approve, or touch `main`.
- Hold Claude credentials, or run evals in CI.
- Change `skills/` by hand (only `gen_refs`' sync does).
- The implementation agent never commits, pushes, opens a real pull request, calls the GitHub API for real, or runs a paid session. Leave `T/orders_benthos_test.yaml` alone.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Newer release | Release list: newest published 4.118.0; pins 4.100.0, 4.117.0 | Pins become 4.100.0, 4.118.0; binary fetched; `gen_refs` run; branch `pin-roll/v4.118.0`; pull request body with the checklist | — |
| No newer release | Newest published equals the newest pin | No change, no branch, exit 0 with "up to date" | — |
| Prerelease only | Newest is 4.118.0-rc1 or marked prerelease | Treated as no newer release | — |
| Already proposed | Branch or open pull request for 4.118.0 exists | Nothing pushed or opened, exit 0 saying so | — |
| Fetch or check fails | Checksum mismatch, or `gen_refs` exits 2 | No branch, no pull request | Exit non-zero with the error |
| Query fails | API error or unreadable reply | No change | Exit non-zero, naming the failure |
| Pull request refused | `gh pr create` refused (setting off) | The branch stays pushed | Exit non-zero, naming the setting |

</frozen-after-approval>

## Code Map

- `tools/fetch_rpcn.py`:
  - `read_versions` (48) and `RELEASE_URL` (38);
  - `fetch(version, tag)` (97) and `check_version` (83);
  - reuse them, and call `fetch` for the new pin only.
- `tools/gen_refs.py`: call its `run()` (or its CLI) after the pin roll. It rewrites `REFS_VERSION` and syncs the skills, and it fails clean before writing on a bad manifest.
- `tools/rpcn_versions.txt`: two lines, floor first, newest last. Comments are allowed.
- `.github/workflows/ci.yml`: the patterns to copy are `astral-sh/setup-uv@v10.3.0`, `actions/checkout@v7`, and the binary cache keyed on `tools/rpcn_versions.txt`. CI runs on push and on pull requests.
- The release query: `https://api.github.com/repos/redpanda-data/connect/releases?per_page=20`, filtering out `draft` and `prerelease` entries and suffixed tags, with tags `v<x.y.z>`. Pass `GITHUB_TOKEN` as a header when it is set (for the rate limit).
- What the job leaves to the checklist, from the last roll: SOURCES.md rows citing the old pin; `tools/shared/rpcn_check/SCHEMA.md` and `skills/rpcn-author/references/questions.md` naming it as a tested pin; and the eval record.
- New `tools/tests/test_pin_roll.py`: fixture release JSON, a fake fetcher, and a fake git/`gh` runner. Also wire it into CI as a step.

## Tasks & Acceptance

**Execution:**
- [x] `tools/pin_roll.py`: detect, roll, fetch, `gen_refs`, write the pull request body, and create the branch and pull request through injectable runners. Add `--dry-run`, which prints the plan and changes nothing.
- [x] `.github/workflows/pin-roll.yml`: `schedule` (weekly) plus `workflow_dispatch`; the permissions above; the binary cache; it runs the tool.
- [x] `tools/tests/test_pin_roll.py`: every matrix row, offline. Add its CI step to `ci.yml`.
- [x] `evals/README.md` or a short `docs/` note: what the pull request asks of the maintainer.

**Acceptance Criteria:**
- Given `uv run tools/pin_roll.py --dry-run` against the real release list (run by the orchestrator after review), then it reports "up to date" (4.117.0 is the newest pin) or names the newer release, and changes nothing.
- Given the workflow file, then a YAML check passes (actionlint if available, else a parse plus a test that asserts the permissions and triggers).

## Implementation Notes

- `tools/pin_roll.py`: `run(root, dry_run, base, query, fetcher, regen, runner)`; every seam defaults to the real thing (urllib release query with `GITHUB_TOKEN` as a Bearer header when set, `fetch_rpcn.fetch` for the new pin only, `gen_refs.run`, a subprocess runner for git and `gh`). Prints one JSON object (`state`: up-to-date, already-proposed, planned, proposed, failed) and a one-line message on stderr. Exit 0 or 1.
- Order: query, then the already-proposed check (`git ls-remote --heads origin`, `gh pr list --head --state open`), then (not in a dry run) a clean-tree check, the fetch, the pin write, `gen_refs`. A `gen_refs` failure restores `rpcn_versions.txt`. Then `git checkout -b`, `git add` of exactly the files written, commit, `git push origin HEAD:refs/heads/pin-roll/v<v>`, `gh pr create --base main`.
- With one version line (floor == newest pin) the new version is appended, so the floor never changes. Comments are kept.
- A pushed branch with no pull request (setting off) counts as already proposed on the next run, as the matrix says; the failure message says to open it by hand or delete the branch and re-run.
- The dry run also runs the two read-only already-proposed checks, so it needs `git` with `origin` and an authenticated `gh` when a newer release exists.
- Workflow: checks out `main`, restores the binary cache, runs `fetch_rpcn.py` (gen_refs needs the floor's binary too), sets the bot identity, runs the tool with `GITHUB_TOKEN`/`GH_TOKEN` from `github.token`. Weekly cron Monday 06:23 UTC, `concurrency: pin-roll`.
- The YAML-parse test needs pyyaml (declared in the test's PEP 723 header); under the plain `--with pytest` command it skips, and the text-rule tests still run.
- Docs: a "The weekly pin-roll pull request" section at the end of `evals/README.md`.
- After review: the real roll also requires HEAD to be the base branch and equal `origin/<base>` after `git fetch origin <base>`. A failure after the pin write and before the push restores the tree: `git checkout -- .` (or `git checkout -f <base>` once on the branch), `git clean -f --` on the files gen_refs wrote, and `git branch -D` of the unpushed local branch. The fetch also catches `tarfile.TarError`. The dry-run body says nothing has happened yet. Two tests run real local git (a bare origin in a temp folder, `gh` faked).

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-12-01: 6 findings, 0 high, 2 medium, 3 low, 1 false, 0 maybe-false

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | A failed `gen_refs` restores only the pins file, leaving the index, `REFS_VERSION` and skill copies on the new pin | medium | patch | Confirmed: `gen_refs.run` writes both files before its sync. Fix: restore every tracked change; the clean-tree precondition makes this safe. |
| 2 | A local run cuts the branch from any HEAD, so stray commits reach the pull request | medium | patch | Confirmed: the only precondition is `git status`. Fix: require HEAD = `main` = `origin/main`. |
| 3 | `tarfile.TarError` escapes `run()` as a traceback | low | patch | Confirmed: the except clause catches `OSError` and `FetchError` only. Fix: catch it too. |
| 4 | Epic R5 "dry run shows the regenerated index" is not met | false | reject | R5's wording is met by `test_rolls_regenerates_pushes_and_opens_pr`, a run against a faked newer release (4.118.0) that checks the regenerated index and the rolled pin. The story's own acceptance check is also met (orchestrator dry run, 2026-12-01). |
| 5 | The dry-run body says, in the past tense, that files changed | low | patch | Confirmed in the 2026-12-01 dry-run output. Fix: dry-run wording. |
| 6 | A local failure after `checkout -b` leaves the branch, so a re-run fails | low | patch | Confirmed. Fix: switch back and delete the unpushed branch, or say how. |

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.117.0> uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q`: expected all pass.
- `uv run tools/tests/test_pin_roll.py`: expected all pass, offline.
- `uv run tools/validate_skills.py` and `uv run tools/sync_shared.py --check`: expected clean, with `skills/` unchanged.
- Acceptance dry run (orchestrator, 2026-12-01): `uv run tools/pin_roll.py --dry-run` found v4.120.0 against the newest pin 4.117.0, printed the branch, files and checklist, and changed nothing. The pins are still 4.100.0 and 4.117.0.
- **Pushed:** `74373c8..b36f535`. CI run 46673345415 was green, and the `Pin roll` workflow is registered and active. The maintainer turned on "Allow GitHub Actions to create and approve pull requests" (2026-12-01; the API shows `can_approve_pull_request_reviews: true`). The first real run is expected to open `pin-roll/v4.120.0`.

