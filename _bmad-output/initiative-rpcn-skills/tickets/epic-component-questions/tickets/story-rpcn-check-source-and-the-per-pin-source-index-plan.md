---
title: 'rpcn_check source and the per-pin source index'
type: 'feature'
ticket: '2'
created: '2026-12-18'
status: 'built'
baseline_revision: '9555d68beb97d19611676dd20e69b4d03b484cc0'
route: 'full'
route_source: 'auto'
risk: 'high'
review: 'quick'
review_source: 'pinned'
lenses_ran: ['quick']
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** rpcn-explain can't yet read the RPCN source at the user's version. Nothing maps a component to the file that registers it, and `rpcn_check` can't fetch a source file (epic 9 R2; AD-4, AD-11).

**Approach:**
- `tools/gen_refs.py` builds `tools/shared/generated/source-index.json` for each pin in `tools/rpcn_versions.txt`, from the connect and benthos codeload tarballs at that pin's tags.
- `rpcn_check source <category> <name>` and `source --path <repo> <path>` fetch one file at the user's tag from `raw.githubusercontent.com`, following AD-4.
- Offline tests cover both.

## Boundaries & Constraints

**Always:**
- **AD-4 source rules:**
  - the connect tag is `v<version>`, only when the version matches `^\d+\.\d+\.\d+$`;
  - the benthos tag comes from connect's `go.mod` at that tag;
  - fetch only from `raw.githubusercontent.com`, with the standard library, a per-request timeout and a 512 KiB cap;
  - send `GITHUB_TOKEN` when set, never require it, and cache nothing on disk;
  - `data` is `{repo, tag, benthos_version, path, url, licence, text}`;
  - exit 2, each with its own message, for: no network or TLS failure, rate limited, not a release version, tag not found, component not indexed, file not found, a file that doesn't register the component.
- **Index rules (AD-11):**
  - index only the components `list` reports on that pin's binary (Bloblang excluded);
  - connect wins a clash;
  - skip a file with a positive `//go:build` tag, but keep a negated one (`!wasm`);
  - a template goes in by its `.tmpl.yaml` file, and `config/template_examples` is never indexed;
  - gen_refs exits 2 when a listed component has no entry.
- **Tests stay offline:** CI tests never touch the network. They use fixture tarballs and a test-only base-URL variable (AD-4), and `gen_refs.py --check` doesn't fetch.
- **The fetched text is only the file's content.** Nothing in rpcn_check quotes or summarizes it.

**Never:**
- No change to any skill's wording or `shared.txt`: story 4 copies the index into rpcn-explain.
- No pin-roll coverage check; that's story 3.
- No Bloblang functions or methods in the index.
- No GitHub API calls from rpcn_check.

**Decisions (2026-12-18, user):**
- **A binary that is not a pin:** take the path from the nearest pin at or below the user's version, or from the newest pin when the version is above it. Fetch the file at the user's own tag, and check that it registers the name; if it doesn't, exit 2 "doesn't register". `data` gains `index_pin`.
- **A file with no licence line:** a benthos file is `MIT`, from its repo licence. A connect file with no line is `unknown`, which readers treat as RCL, so it is never quoted. This needs a one-line note in AD-4's Data bullet, logged through `memlog.py`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Connect component | `source caches redpanda`, binary 4.123.0 | exit 0; repo `connect`, tag `v4.123.0`, its path, `licence` from its header | — |
| Benthos component | `source processors dedupe`, binary 4.123.0 | repo `benthos`, tag `v4.86.0` from go.mod, licence `MIT` | — |
| `--path` | `source --path connect internal/impl/kafka/franz_client.go` | that file at the same tag | file not found: exit 2 |
| Not a release version | binary `4.123.0-rc1` | exit 2, "not a release version" | — |
| Not indexed | `source caches nope` | exit 2, "component not indexed" | — |
| Over the cap | a file over 512 KiB | exit 2, names the cap | — |
| Moved file | the fetched file doesn't register the name | exit 2, "doesn't register" | — |
| Not a pin | binary 4.110.0 | path from pin 4.100.0, fetched at `v4.110.0`, `index_pin` `4.100.0` | doesn't register: exit 2 |
| No licence line | a benthos file; a connect file with no line | `MIT`; `unknown` | — |
| Offline check | `gen_refs.py --check` in CI | passes with no network when the index matches the pins and `list` | drift: exit 1 |

</frozen-after-approval>

## Code Map

- **`tools/gen_refs.py`:**
  - It reads each cached binary's `list --format json-full` (l.94-132) for the floor and the newest pin (l.211-215). It writes `components.json` (l.135-147), `REFS_VERSION` (l.154) and the SKILL.md stamps (l.164), then runs `sync_shared` (l.234, 258). `--check` compares bytes (l.241-255).
  - Add the index build for each pin in `rpcn_versions.txt`. Download the codeload tarballs `https://codeload.github.com/redpanda-data/{connect,benthos}/tar.gz/refs/tags/<tag>` into a `tempfile.TemporaryDirectory`, then scan the members in memory with `tarfile`: `*.go` (not `_test.go`) and `*.tmpl.yaml`.
  - Add `--source-dir connect=<p>,benthos=<p>` (a checkout or a tarball) for offline use and tests.
  - Fix the docstring at l.31.
- **Upstream shape** (checked at connect v4.123.0 / benthos v4.86.0 and v4.100.0 / v4.76.0):
  - Every component registers in `func init()` as `service.(Must)?Register<Kind>("<literal>", …)`. The kinds are Batch/Input, Batch/Output, Batch/Processor, Cache, RateLimit, BatchBuffer, BatchScannerCreator, MetricsExporter and OtelTracerProvider.
  - Templates register through `MustRegisterTemplateYAML` with an embedded `.tmpl.yaml`, whose `name:` and `type:` are at the top.
  - The regex covers every `list` component on both pins.
  - There is one clash: `outputs/file`.
- **Index shape:** `{"schema":1,"generated_by":…,"pins":{"<v>":{"connect_tag","benthos_version","components":{"<category>":{"<name>":{"repo","path"}}}}}}`. Keys are sorted and the bytes are deterministic.
- **`--check`:** it doesn't refetch. It checks that the index's pins equal `rpcn_versions.txt`, that each pin's component keys equal that pin's `list` from its cached binary, and that every `repo` and `path` is well formed.
- **`tools/shared/rpcn_check/rpcn_check.py`:**
  - the envelope helpers (l.90-107), the exit codes (l.36-38), `find_binary` and `require_binary` (l.166-205), and `build_parser` (l.1703-1780) are where `cmd_source` is added;
  - fetching uses `urllib.request` with a timeout, and reads at most 512 KiB + 1 bytes;
  - the index sits at `Path(__file__).resolve().parent.parent / "generated" / "source-index.json"`. In the repo that is `tools/shared/generated/`. In an installed skill it is `<skill>/generated/`, which story 4 copies. A missing index is exit 2 ("no source index in this skill");
  - the test-only base URL comes from `RPCN_SOURCE_BASE_URL` (or `EVAL_RPCN_SOURCE_BASE_URL`, AD-13).
- `tools/shared/rpcn_check/SCHEMA.md`: add a `## source` section shaped like the others (usage, call, `data` table, Exit codes paragraph), plus rows in the exit-code table. `binary` is always required, `--path` included, because the tag comes from the binary's version.
- **Tests:**
  - `tools/tests/test_gen_refs.py` (fake binaries at l.107-146): add fixture tarballs built in `setUp`. They hold a connect `go.mod`, an Apache file, an RCL file, a `wasm` / `!wasm` pair, a clash, a `.tmpl.yaml` and a `template_examples` decoy.
  - `tools/shared/rpcn_check/tests/test_rpcn_check.py` (`fake_rpk` l.55): add `source` tests against a `file://` fixture tree through the base-URL variable.
- **Licence headers:**
  - Apache: `// Licensed under the Apache License, Version 2.0`.
  - RCL: `// Licensed as a Redpanda Enterprise file under the Redpanda Community` / `// License`.
  - Benthos files carry no licence line (the repo is MIT), and 5 connect impl files have none.
- **Validator:** `validate_skills.py:506` skips any path that contains `generated`, so the index (which contains "kafka" and similar names) passes the deprecated scan.

## Tasks & Acceptance

**Execution:**
- [x] `tools/gen_refs.py`: build the index, add `--source-dir`, extend `--check`, update the docstring.
- [x] `tools/shared/generated/source-index.json`: generate it for 4.100.0 and 4.123.0 (a local network run).
- [x] `tools/shared/rpcn_check/rpcn_check.py`: add the `source` command. Then run `uv run tools/sync_shared.py` (this changes the copies in the 4 skills).
- [x] `tools/shared/rpcn_check/SCHEMA.md`: add the `source` section and its exit rows.
- [x] `tools/tests/test_gen_refs.py` and `tools/shared/rpcn_check/tests/test_rpcn_check.py`: add offline tests for every matrix row, the build-tag rule, the clash, a template and the decoy.
- [x] Spine AD-4: the licence note in the Data bullet (Decisions above), logged through `memlog.py` (`uv run _bmad/scripts/memlog.py append --workspace _bmad-output/initiative-rpcn-skills/architecture-rpcn-skills --type decision --text …`). Keep `lint_spine.py --workspace` clean.
- [x] `tickets.py mark epic-component-questions 1 done` (story 9.1).

**Acceptance Criteria:**
- Given both pins' binaries, when `uv run tools/gen_refs.py --check` runs offline, then it exits 0.
- Given every `tools/` suite on both pins, when they run, then all pass, apart from `eval_record_check` until the batch B record.
- Given `validate_skills` and `sync_shared --check`, when they run, then both exit 0.

## Implementation Notes

- **Shared rules.** The registration regex, the kind/template maps, the go.mod parse, the licence read and the path check live once in `rpcn_check.py` (stdlib, ships in skills); `gen_refs.py` imports them, so the index build and the `source` "doesn't register" check read files the same way.
- **`--source-dir`** is `[<pin>:]connect=<p>,benthos=<p>` and repeatable: without `<pin>:` it serves every pin that has no option of its own, and the benthos version then comes from that connect source's go.mod. With `--check` it is a usage error, since `--check` reads no source.
- **Go-ignored folders.** Besides `_test.go`, `config/template_examples` and positive `//go:build` files, the scan skips what the Go tool ignores (`testdata`, `vendor`, names starting with `.` or `_`).
- **Same-repo duplicates** would take the first path in sorted order; none exist on either pin. The only clash is `outputs/file` (connect wins), as planned.
- **`index_pin`** is always in `data`: the pin used, or `null` for `--path`. The token goes only to the real raw.githubusercontent.com, never to a test base URL. Rate limited is HTTP 429, or 403 with `X-RateLimit-Remaining: 0`; another 403 is a plain HTTP error. A usage error found inside `source` gives `data` `{}`, like a parser error.
- **Tests that run gen_refs for real** now need sources: `test_gen_refs.py` uses fixture tarballs (and, for the real-pin test, a fixture repo built from the real binaries' `list`), and `test_pin_roll.py` passes fixture folders through its `regen` hook. A real pin roll (`pin_roll.regenerate`) downloads the tarballs and commits `source-index.json` as a written file. Its dry-run "planned" list does not name the source index (story 3).
- The committed index: 311 components on 4.100.0 (benthos 4.76.0), 315 on 4.123.0 (benthos 4.86.0).

## Plan Change Log

## Review Triage Log

**Pass 1 (quick lens), 2026-12-18:** 9 findings: medium 2, low 7. 7 are patched and 2 rejected.

| # | Finding | Verdict | Route | Evidence / action |
|---|---|---|---|---|
| 1 | `check_source_index` skips a pin entry that isn't a dict, so `--check` passes | low | patch | `continue` with no error. Add a "malformed pin entry" error. |
| 2 | `cmd_source` crashes with a traceback on a malformed index | low | patch | `load_source_index` checks only `pins`. Validate pin keys, entries and `components`, and exit 2 "unreadable source index". |
| 3 | `GITHUB_TOKEN` follows a redirect to another host | medium | patch | urllib's `redirect_request` copies `Authorization`. Refuse a redirect off `raw.githubusercontent.com`, or drop the header on a host change. Add a test. |
| 4 | `http.client.HTTPException` and `ValueError` escape `fetch_source` and `gen_refs._download` | medium | patch | Only `HTTPError`, `URLError` and `OSError` are caught. Catch both and map them to the network exit 2. Add a test. |
| 5 | `//go:build !(wasm \|\| js)` reads as positive tags | low | reject | No such line on either pin. If one appears, the component goes missing and gen_refs exits 2 loudly. A full build-expression evaluator is more complexity than the risk warrants. |
| 6 | Build constraints implied by file names (`_js.go`, …) aren't applied | low | reject | Same as 5. It only matters for a duplicate in one repo, and there is none on either pin. `source` still verifies the fetched file registers the name. |
| 7 | `--source-dir <pin>:` with an unknown pin is silently ignored | low | patch | A typo falls back to a download. Error with the unknown pin's name. |
| 8 | The pin-roll commit message and PR body don't name the source index | low | patch | `pin_roll.py` around l.268/273. Name the index. |
| 9 | A missing benthos tag is reported as "file not found" | low | patch | Only connect's `go.mod` is probed. On a benthos 404, probe benthos `go.mod` at that tag and report "tag not found". |

## Verification

**Commands:**
- `RPCN_TEST_BINARIES=<abs 4.100.0>:<abs 4.123.0>`: run each `tools/` suite, as `.github/workflows/ci.yml` does. Expected: all pass.
- `uv run tools/gen_refs.py --check && uv run tools/validate_skills.py && uv run tools/sync_shared.py --check`. Expected: exit 0.

**Manual checks:**
- `RPCN_BINARY=<abs 4.123.0> uv run tools/shared/rpcn_check/rpcn_check.py source caches redpanda` (network, local only). Expected: exit 0 with repo `connect` and the cache file's text.
