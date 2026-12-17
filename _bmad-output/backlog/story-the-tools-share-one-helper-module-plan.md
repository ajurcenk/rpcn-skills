---
title: 'The tools share one helper module'
type: 'refactor'
ticket: '12'
created: '2026-12-16'
status: 'built'
baseline_revision: 'f06bcadf95d196b9ef27a5b6e5ec178b7ab4a74b'
route: 'full'
route_source: 'auto'
risk: 'low'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Epic 4's tools each carry their own copy of the same helpers (epic 4 retro F16, F18, F19), so a fix in one copy misses the others:
- X.Y.Z parsing: `vkey` in `pin_roll.py`, `release.py` and `mine_failure_modes.py`.
- The command runner: `Proc`, `Runner` and `make_runner` in `pin_roll.py` and `mine_failure_modes.py`. `release.py` imports them from `pin_roll.py`, and so pulls in gen_refs and fetch_rpcn.
- The JSON-reporting `_ArgError`/`_Parser` in `release.py` and `mine_failure_modes.py`.
- The SKILL.md `metadata:` block scan: `gen_refs.render_skill_md` and `release.render_skill_md`, which says it was copied from gen_refs.
- `mine_failure_modes.read_floor`, which re-reads `tools/rpcn_versions.txt`.

`pin_roll.py` also has no `--root`.

**Approach:**
- Add one stdlib-only module, `tools/tool_common.py`, with:
  - `parse_version(text, error)`, which raises the caller's error class;
  - `Proc`, `Runner` and `make_runner(root, timeout)`;
  - `JsonArgParser`, with its `ArgError`;
  - `metadata_lines(rel, lines, error)`, which returns the frontmatter bounds and the `metadata:` keys' line numbers and indents.
- Each tool imports from it and keeps its old public names as thin aliases or wrappers, so callers and tests keep working.
- `mine_failure_modes.py` uses `fetch_rpcn.read_versions`.
- `pin_roll.py` gains `--root`.

## Boundaries & Constraints

**Always:**
- Behaviour is byte-for-byte the same: outputs, messages (each tool keeps its own error class and wording), exit codes and the files written.
- The runner timeouts stay as they are: 300 seconds in `pin_roll`, 600 in `mine_failure_modes`.
- `tool_common.py` imports only the standard library, so every PEP 723 script can import it through `sys.path`, as gen_refs does.
- The names `pin_roll.Proc`, `pin_roll.Runner`, `pin_roll.make_runner`, `pin_roll.vkey`, `release.vkey`, `mine_failure_modes.vkey`, `mine_failure_modes.read_floor` and both `render_skill_md` functions still exist.

**Never:**
- No change to the three `plugin.json` readers or to any GitHub access code.
- No change to `pin_roll`'s exit codes.
- No change to `validate_skills.py`, `sync_shared.py`, `run_evals.py`, `eval_*.py` or `fetch_rpcn.py`, beyond `fetch_rpcn` being imported.
- No test expectation changes, except tests that must import a moved name from its new home.

</frozen-after-approval>

## Code Map

- `tools/pin_roll.py`:
  - `Proc` (~117), `Runner` (~123), `make_runner` (~162, timeout 300) and `vkey` (~174, raises `RollError`).
  - `main` (~600+) uses a plain `argparse`. Add `--root` (default `DEFAULT_ROOT`) and pass it to `run(root=...)`, which already takes it.
- `tools/mine_failure_modes.py`:
  - `Proc` (~135), `Runner` (~141), `make_runner` (~144, timeout 600) and `vkey` (~154, raises `SetupError`).
  - `read_floor` (~399) can become `fetch_rpcn.read_versions(path)[0]`. Map `fetch_rpcn.FetchError` to `SetupError` with the same messages ("cannot read …" and "… is empty"). Check `read_versions`' wording and keep the old messages where the tests assert them.
  - `_ArgError`/`_Parser` (~566).
  - It has no `sys.path` insert today. Add one, as `gen_refs.py:67` does.
- `tools/release.py`:
  - `from pin_roll import Proc, Runner, make_runner` (~72) becomes an import from `tool_common`.
  - `vkey` (~101, raises `ReleaseError`), `_ArgError`/`_Parser` (~514) and `render_skill_md` (~128) share the block scan with gen_refs.
- `tools/gen_refs.py`: `render_skill_md` (~164) uses the shared `metadata_lines`. It keeps its own insert-after-`plugin-version` behaviour and its `GenError` messages.
- The tests: `tools/tests/test_pin_roll.py`, `test_release.py`, `test_mine_failure_modes.py` and `test_gen_refs.py` must pass unchanged. Add `tools/tests/test_tool_common.py` with small unit tests for the four helpers, plus one `pin_roll.py --root <tmp> --dry-run` test using the existing `TreeCase` fakes.

## Tasks & Acceptance

**Execution:**
- [x] `tools/tool_common.py` -- the four shared helpers -- one home
- [x] `tools/pin_roll.py`, `tools/release.py`, `tools/mine_failure_modes.py`, `tools/gen_refs.py` -- import the helpers, keep the old names, and add `pin_roll --root` -- dedupe
- [x] `tools/tests/test_tool_common.py`, plus one `--root` test in `test_pin_roll.py` -- coverage

**Acceptance Criteria:**
- Given the refactor, when every `tools/` suite runs on 4.100.0 and 4.123.0, and the validator and drift checks run, then all pass with no changed expectation in the existing tests.
- Given `grep -n "def vkey\|class Proc\|class _Parser\|def make_runner" tools/*.py`, when it runs, then each name is defined only in `tool_common.py`, or as a one-line alias or wrapper.

## Implementation Notes

- `tool_common.parse_version(text, error, message=...)` takes an optional message template, because `release.vkey` words its error differently ("version {!r} is not X.Y.Z") from pin_roll and mine_failure_modes ("{!r} is not a plain x.y.z version", the default). That keeps each tool's wording.
- `metadata_lines` returns a `MetadataBlock(end, meta, keys)` whose `keys` are `MetaKey(line, key, indent)` in file order. The callers keep their own duplicate and missing-key checks and messages. gen_refs still inserts after the *last* `plugin-version:` line, as the old loop did. A small `eol_of(line)` helper sits beside it, so the two render functions share the line-ending code too.
- `release.make_runner(root)` is now a one-line wrapper around `tool_common.make_runner(root, 300)`, the timeout it used to get from pin_roll. release no longer imports pin_roll, so it no longer pulls in gen_refs or fetch_rpcn. `Proc`, `Runner`, `_ArgError` and `_Parser` stay importable from every tool as aliases.
- `mine_failure_modes.read_floor` uses `fetch_rpcn.read_versions`. It maps `OSError` to "cannot read …" and `FetchError` (no versions) to "… is empty", then checks with `vkey` as before. One edge case behaves differently, on input that does not occur today: `read_versions` drops `#` comments and a leading `v`, and reads with the default locale encoding instead of explicit UTF-8. So a commented first line or `v4.100.0` is now accepted, where the old code refused it. This matches how pin_roll and gen_refs already read the file.
- I also added a CI step to `.github/workflows/ci.yml` for `tools/tests/test_tool_common.py`, which the plan did not list. CI runs each suite by name, so without the step the new suite would never run there.
- The `--root` test (`DryRunTest.test_cli_root_dry_run_plans_on_that_tree`) patches `pin_roll.query_releases` and `pin_roll.make_runner`. It checks that `main` reads the pins from the temp tree, builds the runner on the resolved `--root`, runs only the read-only calls and changes no file.
- After review, a real roll refuses a `--root` other than this repo. It exits 1 through `fail` with "`--root` other than this repo is only for `--dry-run`", before any query, fetch, git or gh call. The reason: the real fetcher writes into this repo's `.cache/rpcn`, but gen_refs looks under `<root>/.cache/rpcn`. The guard applies only with the default fetcher (`fetch_binary`), so the existing `run()` tests that inject a fake fetcher on temp trees still work. The `--root` help text says the same, and `test_cli_other_root_without_dry_run_is_refused` covers it.
- Verified: the full pytest run on 4.100.0 and 4.123.0 (632 passed); validate_skills, `gen_refs --check` and `sync_shared --check` exit 0; `pin_roll --dry-run` reports up-to-date and exits 0; the `--help` of release and mine_failure_modes is unchanged; `git diff tools/tests` removes no line.

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-12-17: 3 findings, 0 high, 1 medium, 0 low, 0 false, 0 maybe-false, 2 for the user

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | A real roll with `--root` at another tree fetches into this repo's cache, but gen_refs looks under `<root>` | medium | patch | Confirmed: `fetch_rpcn.CACHE_DIR` is fixed, while gen_refs.py:95 reads `root/.cache/rpcn`. A real roll now refuses another root, with a test. |
| 2 | `read_floor` through `fetch_rpcn.read_versions` breaks the frozen "byte-for-byte" rule (comments, a leading `v`, locale encoding) | intent conflict | resolved by the user | The frozen Approach names `read_versions` and the Always rule says byte-for-byte. The user accepted the shared reader on 2026-12-17. No current input differs. |
| 3 | The `ci.yml` step for `test_tool_common.py` is outside the Code Map | — | resolved by the user | It's needed for the suite to run in CI. The user kept it on 2026-12-17. |

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.123.0/redpanda-connect uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q` -- expected: all pass
- `uv run tools/validate_skills.py`, `uv run tools/gen_refs.py --check`, `uv run tools/sync_shared.py --check` -- expected: exit 0
- `uv run tools/pin_roll.py --dry-run`, `uv run tools/release.py --help`, `uv run tools/mine_failure_modes.py --help` -- expected: they run as before
