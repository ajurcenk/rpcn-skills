# Currency review: AD-16 spine update (2026-12-05)

Scope: the uncommitted diff to `architecture-rpcn-skills.md`. It adds AD-16 (`rpcn-explain`), `rpcn_check source`, `generated/source-index.json`, `tools/shared/facts/` and the AD-15 "source reading" proof kind. I checked each technical claim against the network (public, unauthenticated), the local 4.120.0 binary, and shallow clones of connect v4.100.0/v4.120.0 and benthos v4.76.0/v4.85.0 in the session scratchpad. I edited nothing in the spine.

## Verdict

The mechanism AD-16 describes works: the tag derivation, the go.mod lookup, raw fetches with the standard library, and a source index built from registrations are all confirmed. Before stories are cut, five details need fixing in the spine: two index edge cases, the "one file" wording, what happens when a fetch fails, and the licence statement and one existing `SOURCES.md` row.

## Claims checked

### 1. raw.githubusercontent.com serves files at a tag (confirmed)

| URL | Result |
|---|---|
| `https://raw.githubusercontent.com/redpanda-data/connect/v4.120.0/internal/impl/kafka/cache_redpanda.go` | 200, 5681 B, `text/plain` |
| `https://raw.githubusercontent.com/redpanda-data/connect/v4.120.0/go.mod` | 200, 29129 B |
| `https://raw.githubusercontent.com/redpanda-data/benthos/v4.85.0/internal/impl/pure/processor_dedupe.go` | 200, 5986 B |
| `.../connect/refs/tags/v4.120.0/go.mod` | 200 (the explicit-ref form also works) |
| `.../connect/4.120.0/go.mod` (no `v`) | 404 |
| `.../connect/v4.120.0/nope.go` | 404 (urllib raises `HTTPError`) |

- **Auth:** none needed. The response sends `vary: Authorization` and `access-control-allow-origin: *`, and is cached by Fastly with `cache-control: max-age=300`.
- **Rate limit:** the response carries no `x-ratelimit-*` headers, so no client can see the limit before it hits it. GitHub does throttle unauthenticated raw traffic and returns HTTP 429. I did not measure that limit (I sent a handful of requests). `source` should treat 429 and 5xx as an environment error (exit 2) whose message says "rate-limited / try later", not "no network".

### 2. Connect tags are `v<Version:>` (confirmed)

- `redpanda-connect --version` at `.cache/rpcn/4.120.0` prints `Version: 4.120.0`. `rpcn_check.parse_version` strips any leading `v`, so the tag is `"v" + version`.
- `git ls-remote` shows every release tagged `vX.Y.Z`. Pre-releases are tagged `vX.Y.Z-rcN` / `-alphaN`, matching what an rc binary prints.
- **Version strings that won't map:** dev or custom builds such as `-dirty` or a commit hash, and binaries with third-party plugins, give a tag that doesn't exist (404) or a component the index lacks. Both already end in exit 2, but the error should name the reason.
- **Benthos pin:** connect `go.mod` pins benthos as a plain semver with no `replace` directive:

  | connect | benthos |
  |---|---|
  | v4.100.0 | v4.76.0 |
  | v4.105.0 | v4.77.0 |
  | v4.110.0 | v4.80.0 |
  | v4.115.0 | v4.84.0 |
  | v4.117.0 | v4.84.0 |
  | v4.119.0 | v4.85.0 |
  | v4.120.0 | v4.85.0 |

  The only `replace` is `99designs/keyring`. Benthos tag `v4.85.0` exists. The parser should still refuse a pseudo-version (`v4.x.y-0.YYYYMMDD…-hash`) or a `replace` of benthos, rather than build a bad URL; neither appears today.

### 3. The component-to-file map can be built mechanically (confirmed, with exceptions)

I wrote a regex over non-test `.go` files for `(Must)?Register(Batch)?(Input|Output|Processor|Cache|RateLimit|Buffer|BatchScannerCreator|MetricsExporter|OtelTracerProvider)(` with a string-literal first argument, and compared the result with `redpanda-connect list --format json` at 4.120.0:

- **Plugin components:** all of them map except one: 301 of 302 (inputs 78, outputs 85, processors 93, caches 17, buffers 4, rate limits 2, metrics 8, tracers 5, scanners 12). Rate limits only matched once I normalised the category name (see the next point).
- **Category names differ:** `list` says `rate-limits` and the Go code says `RateLimit`. The index has to use `list`'s category names, since those are what users and `fields` pass.
- **Not a Go registration:** the `twitter_search` input is a config template, `internal/impl/twitter/search_input.tmpl.yaml`. The index must also scan `*.tmpl.yaml` or list templates as unmapped.
- **Registered in both repos:** the `file` output is registered in `connect:internal/impl/io/output_file.go` and in `benthos:internal/impl/io/output_file.go`. Connect's registration runs later (Go runs a dependency's `init` first), so connect's file is the live one, and the index must prefer connect on any collision.
- **Spread across files:** the `http_server` input has `input_http_server.go` and `input_http_server_wasm.go` (a build-tagged variant). The index should pick the non-wasm file, or drop files with a `//go:build` tag that excludes linux/darwin.
- **Name built at runtime:** only `internal/rpcplugin/{input,output,processor}.go` (`spec.Name`, for user RPC plugins) and a benthos test scanner. None of these are shipped components.
- **In source, not in `list`:** `kafka`, `kafka_franz`, `sql`, `pg_stream`, `zmq4`, `tigerbeetle_cdc`, `ffi`, `jira`, `a2a_message`, `redpanda_agent_runtime`, `redpanda_common`, and others. These are deprecated, build-tagged or cgo. Keying the index on `list` avoids indexing them.
- **Bloblang functions and methods (224):** benthos registers these through `registerSimpleMethod(NewMethodSpec("ceil", …` / `registerFunction(…)` in `internal/bloblang/query`, and connect through `bloblang.RegisterFunctionV2("fake", …`. A second pattern is needed for them; otherwise the spine should say `source` covers plugin components only, not Bloblang.
- **Paths are stable across pins:** comparing the indexes for v4.100.0/v4.76.0 and v4.120.0/v4.85.0, 0 components moved file and 4 are new. So an index built at the newest pin also serves users on older supported versions, but this holds only by observation, not by any guarantee.
- **The `info.csv` table:** connect ships `internal/plugins/info.csv` (name, type, support level, deprecated, cloud and the reason a component isn't on Cloud). That covers some of the "Cloud support and licence flags" that AD-16 source 4 sends to the Docs MCP, and you can read it at the user's tag.

### 4. Standard-library HTTPS fetch (confirmed on 3.12; 3.10 not run)

- **What I ran:** `urllib.request.urlopen` with the default SSL context, `python3 -I`, Python 3.12.10 / OpenSSL 3.5.9, Linux. The two files came back 200 in about 0.05 s each, and the missing file raised `HTTPError 404`.
- **3.10 not run:** no 3.10 interpreter is installed, and uv is set to manual downloads. The API I used is unchanged since 3.4, so I see no 3.10 blocker.
- **macOS risk:** the python.org installer ships without system certificates until the user runs `Install Certificates.command`. Without them `urlopen` fails with `SSLCertVerificationError`. `source` should report that as exit 2 with that hint, not as "no network".
- **Size cap:** the largest non-test component file is 191,028 B. A cap of 256 KiB or more covers every current file.

### 5. Licences (spine statement needs a fix; one existing `SOURCES.md` row is wrong)

- **Connect is licensed file by file, not by directory.** `licenses/README.md` says Apache-2.0 covers most of the code and the RCL covers enterprise features. Each file carries either `Apache-2.0_header.go.txt` or `rcl_header.go.txt` ("Licensed as a Redpanda Enterprise file under the Redpanda Community License"). There is no top-level `LICENSE` at the tag (404).
  - Across the repo: 681 RCL `.go` files and 835 Apache.
  - Across the 213 connect files in the index: 173 Apache, 40 RCL.
  - The kafka directory mixes the two. All 57 files in `internal/impl/kafka/` are Apache, including `cache_redpanda.go`, `input_redpanda.go` and `output_redpanda.go`. `internal/impl/kafka/enterprise/` (`redpanda_common`) is RCL.
  - Whole RCL areas include `internal/impl/{postgresql,iceberg,snowflake,oracledb,mssqlserver,mysql,salesforce,otlp,splunk,slack,jira,aws/dynamodb,gcp/enterprise}` and `internal/cli`.
- **Benthos is MIT** (top-level `LICENSE`), not Apache and not RCL.
- **The new AD-16 licence line** ("source read under the RCL … never quoted beyond identifiers") is correct as far as it goes. But it implies the repo-level split is known, while the real rule is per file. `source` should return the file's licence, read from its header, in `data`, for example a `"licence": "rcl" | "apache-2.0" | "mit"` field. The answer label and any later promotion can then apply AD-15 without someone checking by hand.
- **Existing row wrong:** `SOURCES.md` line 35 gives the `redpanda` input as "Redpanda Community License". `input_redpanda.go` is Apache-2.0 at both v4.100.0 and v4.120.0. The two new cache rows ("connect files under their own headers") are correct.

## Findings

1. **Medium: the index rules leave out known cases.** Add to AD-11/AD-16:
   - key the index on `list`'s category names;
   - on a collision, prefer connect over benthos;
   - prefer the file with no build tag (over a `_wasm` or `//go:build` variant);
   - list templates (`*.tmpl.yaml`);
   - state whether Bloblang functions and methods are in scope. If they are, they need their own extraction pattern.
2. **Medium: "one file" doesn't match "followed along the code path".**
   - `source <category> <component>` can only return a component's registration file. `dedupe` → cache `add` happens to work as two component fetches.
   - A path through a helper file, such as `FranzConnectionOptsFromConfig` in another kafka file, or across repos, can't be fetched.
   - Fix: allow `source --path <repo> <path>` limited to the two repos at the derived tags, with a cap on the number of fetches per answer. Or say plainly that the answer stops at the component file and labels the rest `not known`.
3. **Medium: licence handled per repo, not per file.**
   - Have `source` return the file's licence from its header, and add benthos = MIT to the AD-16 licence line.
   - Fix `SOURCES.md` line 35: the `redpanda` input is Apache-2.0.
4. **Low: the failure taxonomy is too coarse.** "No network … is exit 2" should also cover:
   - 429 or rate limiting, since raw.githubusercontent.com sends no rate-limit headers;
   - a 404 tag, from a dev/custom/rc build;
   - a benthos pin that is a pseudo-version or `replace`d;
   - a certificate failure, common on python.org macOS installs.

   Each should get its own `errors` message.
5. **Low: currency limits not stated.**
   - The index comes from the newest pin. Paths were stable from 4.100.0 to 4.120.0 (0 moved), but a user above the newest pin gets unmapped new components.
   - Say that this is expected, and that the source index is part of the AD-14 pin-roll diff.
   - Note that `internal/plugins/info.csv` at the user's tag gives support level and Cloud flags without the Docs MCP.

## Evidence locations

- Clones: `/tmp/claude-1000/-home-aleksejjurcenko-projects-clients-personal-rpcn-skills/e8f28587-8692-460b-9a36-56b1bb18132f/scratchpad/src/{connect-v4.100.0,connect-v4.120.0,benthos-v4.76.0,benthos-v4.85.0}`
- Index prototype and output: `/tmp/claude-1000/-home-aleksejjurcenko-projects-clients-personal-rpcn-skills/e8f28587-8692-460b-9a36-56b1bb18132f/scratchpad/tools/idx.py`, `/tmp/claude-1000/-home-aleksejjurcenko-projects-clients-personal-rpcn-skills/e8f28587-8692-460b-9a36-56b1bb18132f/scratchpad/idx.json`
- Fetch probe: `/tmp/claude-1000/-home-aleksejjurcenko-projects-clients-personal-rpcn-skills/e8f28587-8692-460b-9a36-56b1bb18132f/scratchpad/tools/fetch.py`
