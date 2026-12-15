---
title: 'rpcn-author writes a pipeline that lints clean with no env vars set'
type: 'bugfix'
ticket: '8'
created: '2026-12-15'
status: 'built'
baseline_revision: 'b0531994867d1f7efe0b1f1d5cb8a082af5d59fb'
route: 'full'
route_source: 'auto'
risk: 'medium'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** When a design note names an env var for a field that lint requires, such as `consumer_group: ${CONSUMER_GROUP}`, the unset var lints as empty and lint fails. rpcn-author then hid that by linting with a made-up env file, so rpcn-test's plain lint failed the pipeline. This happened in run 2 of `rpcn-design__newcomer_e2e` in the 2026-12-10 record.

**Approach:**
- rpcn-author's `references/pipeline-files.md` ("Env vars and `.env.example`") gets two directions:
  - A field lint fails on when its env var is unset gets `${NAME:default}` with a non-secret default, or an inline value. A secret, password or token never gets a default.
  - rpcn-author lints the file as it stands, never with an env file or env values it set.
- A real-binary test proves the lint fact on both pins, and gets its own `SOURCES.md` row.
- A new scenario in the local test project checks that a design note naming `${CONSUMER_GROUP}` gives a pipeline that lints clean with no env var set.

## Boundaries & Constraints

**Always:**
- Secrets, passwords, tokens and per-environment addresses stay `${NAME}` (a non-secret address may keep a `${NAME:default}`, as today).
- `.env.example` still lists every name.
- rpcn-author's SKILL.md stays unchanged (it has 22 characters of room).
- The change lands on the `pin-roll/v4.123.0` branch, and the eval record is not run here.

**Never:**
- No change to rpcn-design, rpcn-test or `rpcn_check.py`'s commands (its `--env-file` option stays).
- No default for a secret.
- No change to existing scenarios.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Binary: bare var | `redpanda` input with `consumer_group: ${NAME}`, `NAME` unset | `lint` exits 1 and names the consumer-group error, on both pins | — |
| Binary: var with default | same with `${NAME:signups}`, `NAME` unset | `lint` exits 0 on both pins | — |
| Scenario: note names the var | a ready design note whose input reads `signups` in consumer group `${CONSUMER_GROUP}` | the pipeline lints clean with no env var set; `consumer_group` is `${CONSUMER_GROUP:…}` or an inline value | — |
| Scenario: no env file | the same run | no Bash command passes `--env-file`, and no `*.env` file is written outside `.env.example` | — |

</frozen-after-approval>

## Code Map

- `skills/rpcn-author/references/pipeline-files.md`:
  - The section "Env vars and `.env.example`" (~87–103) already says "Use `${NAME:default}` only for a non-secret default". Add the two directions there, in the same bullet style.
  - Step 5 of SKILL.md sends env vars here, and Step 6 fixes lint errors.
- `tools/shared/rpcn_check/tests/test_rpcn_check.py`:
  - `RealBinaryCommandsTest` (~2767).
  - `test_resources_flag_r_on_lint_and_run` (~3380) is the model: write files under `self.tmp`, loop `self.each()`, call the binary directly with `subprocess.run`.
  - Pass an `env` with `NAME` removed. Use a name like `RPCN_TEST_CG`, so a developer's environment can't set it.
- `SOURCES.md`: add a row like row 34 (the `-r` row).
  - File column: `skills/rpcn-author/references/pipeline-files.md` (Env vars: lint).
  - Source column: `redpanda-data/benthos` env-var interpolation and `lint`.
  - Pin column: connect `v4.100.0` (benthos `v4.76.0`) and `v4.123.0` (benthos `v4.86.0`), MIT.
  - Proof column: the new test name and what it shows.
- `../rpcn-test-skills/scenarios/` (local commits only): a new `rpcn-author__env_var_lint_default`, copied from `rpcn-author__design_note`'s shape (`expect.toml`, `prompt.md`, `fixtures/<dir>/<name>.design.md`).
  - Its note is a ready `design@1` note: a `redpanda` input on `signups` in consumer group `${CONSUMER_GROUP}`, a mapping, and a `redpanda` output.
  - Make it ready with `rpcn_check.py hash` the way the existing fixtures were. Check it with `hash --check`.
  - Checks:
    - `[status] checks.lint = "pass"`
    - `[[lint]] ok = true`, with no `env_file`
    - `[[file]]` on the YAML with `lacks = ["consumer_group: ${CONSUMER_GROUP}\n"]`, or an equivalent that fails a bare var. Pick the form the runner supports and say which.
    - `bash_lacks = ["--env-file"]`
  - Add a runner shape test if the project's tests pin new scenarios, and run that project's tests.

## Tasks & Acceptance

**Execution:**
- [ ] `skills/rpcn-author/references/pipeline-files.md` -- the two directions -- the fix
- [ ] `tools/shared/rpcn_check/tests/test_rpcn_check.py` -- `test_fact_lint_reads_an_unset_env_var_as_empty` (both matrix binary rows) -- AD-15 proof
- [ ] `SOURCES.md` -- the row for the test -- AD-15
- [ ] `../rpcn-test-skills/scenarios/rpcn-author__env_var_lint_default/` -- the scenario and fixture -- behaviour check
- [ ] `../rpcn-test-skills/tests/` -- only if the suite pins the scenario list or shapes

**Acceptance Criteria:**
- Given the edits, when `validate_skills`, `sync_shared --check`, `gen_refs --check` and every `tools/` suite run on 4.100.0 and 4.123.0, then all pass.
- Given the test project, when its tests run with both binaries, then all pass and the new scenario loads.

## Implementation Notes

- Raw `lint` (no flags) also fails any unset bare `${NAME}` with `required environment variables were not set`, secret fields included. `rpcn_check lint` passes `--skip-env-var-check` (`LINT_ARGS`), so only the field-level error remains. The test therefore goes through `rpcn_check lint` (`self.check`), not the binary directly as the `-r` model test does, so it proves the path rpcn-author actually runs. Checked by hand on both pins first.
- `test_fact_lint_reads_an_unset_env_var_as_empty` adds a third case beyond the matrix: a bare `${NAME}` on a SASL username and password lints clean, which backs "a secret stays `${NAME}`". The bare case asserts the consumer-group message is the only error.
- Scenario `rpcn-author__env_var_lint_default` (pipeline `signup_welcome`). `[[file]]` uses `lacks = ["${CONSUMER_GROUP}"]`, the runner's substring form: it fails a bare var, quoted or not, and passes `${CONSUMER_GROUP:…}`. It also has `contains = ["consumer_group"]`. The "no `*.env` file" row is `[[file]] file = "**/*.env", exists = false` (`.env.example` does not match; `.env` and `pipes/lint.env` do). This sees only the run folder: an env file written elsewhere (such as `/tmp`) is caught only if it is passed with `--env-file` (`bash_lacks`). No `unchanged` or `[[report]]` check on the note, since recording a deviation for the default is acceptable.
- The note has `inputs: []`, so `hash` has nothing to record. `hash --check` gives `ok: true, ready: true`, the same as the `rpcn-author__design_note` fixture.
- The test project pins rpcn-author scenarios in `ShippedAuthorScenarioTests.NAMES`. The new name is added there, along with `test_env_var_lint_default_scenario`.
- Verified: rpcn-skills `tools/` suites 591 passed on 4.100.0 and 4.123.0; `validate_skills`, `gen_refs --check` and `sync_shared --check` exit 0. rpcn-test-skills `tests` 459 passed (`RPCN_BINARY` 4.123.0, both binaries). The scenario was not run (no paid sessions).
- Review fixes:
  - The reference bullet now allows an inline value only for a value that is the same in every environment.
  - A secret on a field lint needs keeps `${NAME}` and is asked in Step 5's round (headless: `blocked`).
  - The scenario's YAML check is the glob `pipes/signup_welcome.*y*ml`, so a `.yml` pipeline or resources file is read too (`*yaml` misses `.yml`).
  - A new check confirms `pipes/.env.example` contains `CONSUMER_GROUP=`.
  - The shape test runs `rs.check_file` on temp run folders.

- Record fix (2026-12-15): the 4.123.0 record (stopped after 73 runs, $32.63) failed run 2 of `rpcn-author__write_resources_yml`, which wrote `${REDIS_URL:redis://localhost:6379}`. Review fix 1's sentence "a per-environment address gets `${NAME:default}`" read as applying to every address, which breaks the frozen Always rule. It now says only a field lint fails on gets a default, and an address lint accepts empty stays `${NAME}`. Smoke: the six env-var scenarios passed 3/3 on 4.123.0.

## Plan Change Log

## Review Triage Log

### Pass 1 (quick lens), 2026-12-15: 5 findings, 0 high, 1 medium, 4 low, 0 false, 0 maybe-false

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | "or an inline value" conflicts with the bullet above, which says a per-environment address is never inline | medium | patch | Confirmed in `pipeline-files.md`: the two bullets give opposite directions for a lint-required address. Fix: an inline value only for one the same in every environment. |
| 2 | No direction when the field lint needs is a secret: no default and no env file allowed | low | patch | Confirmed: no allowed fix is left. The fix is one sentence: keep `${NAME}` and ask, or headless report `blocked`. |
| 3 | The `lacks` check reads only `signup_welcome.yaml`, so a bare var in `.resources.yaml` or a `.yml` escapes it | low | patch | Confirmed: `design_note` uses the glob `pipes/order_fulfilment.*yaml` for this reason. Fix: the same glob form. |
| 4 | The new runner test asserts Python `in` on its own literals, not the runner's check | low | patch | Confirmed: the asserts never call the runner. Fix: call its file check on a temp run folder. |
| 5 | Nothing checks that `.env.example` still lists the name (a frozen Always rule) | low | patch | Confirmed: no `[[file]]` on `pipes/.env.example`. Fix: `contains = ["CONSUMER_GROUP="]`. |

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.100.0/redpanda-connect:/home/aleksejjurcenko/projects/clients/personal/rpcn-skills/.cache/rpcn/4.123.0/redpanda-connect uv run --with pytest pytest tools/shared/rpcn_check/tests tools/tests -q` -- expected: all pass
- `uv run tools/validate_skills.py`, `uv run tools/gen_refs.py --check`, `uv run tools/sync_shared.py --check` -- expected: exit 0
- in `../rpcn-test-skills`: `RPCN_BINARY=<abs 4.123.0> RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.123.0> uv run --with pytest pytest tests -q` -- expected: all pass
