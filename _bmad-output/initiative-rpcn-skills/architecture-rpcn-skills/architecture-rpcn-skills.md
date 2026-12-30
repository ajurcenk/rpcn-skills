---
name: 'RPCN Skills'
type: architecture-spine
purpose: build-substrate
altitude: initiative
paradigm: 'pipes-and-filters over a file-based artifact chain, with one binary adapter'
scope: 'The RPCN Skills plugin repo: seven lifecycle skills and rpcn-explain, their shared files, hand-off files, evals, CI and release'
status: final
created: '2026-10-22'
updated: '2026-12-30'
binds: [R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R15, R16, R17, R18, R19, R20, R23]
sources:
  - _bmad-output/initiative-rpcn-skills/initiative-rpcn-skills.md
companions:
  - _bmad-output/initiative-rpcn-skills/brief-rpcn-skills/addendum.md
---

# Architecture Spine — RPCN Skills

## Design Paradigm

**Pipes and filters.** Each skill is a filter: it reads files from the developer's project, does one lifecycle job, and writes its own files. The files are the pipes. Skills never call each other or read each other's folders. All contact with Redpanda Connect goes through one adapter: the check script copied into each skill.

| Layer | Lives in | Role |
|---|---|---|
| Filters | `skills/rpcn-<job>/SKILL.md` + `references/` | One lifecycle job per skill |
| Adapter | `skills/rpcn-<job>/scripts/rpcn_check.py` | The only code that runs `rpk connect` |
| Shared sources | `tools/shared/` | Canonical check script, format docs and generated references, copied into skills |
| Pipes | the developer's project, beside the pipeline config | Hand-off files with versioned frontmatter |
| Build and verify | `tools/`, `evals/`, `.github/workflows/` | Sync, generate, validate, eval, release |

```mermaid
flowchart LR
  subgraph repo[Plugin repo]
    SHARED[tools/shared: rpcn_check, formats, generated refs] -->|sync_shared copies| COPY
    GEN[tools/gen_refs] -->|via rpcn_check list| SHARED
  end
  subgraph skill[Each skill rpcn-job]
    SKILL[SKILL.md + hand-written references] --> COPY[scripts/ + synced references]
  end
  COPY --> BIN[rpk connect binary]
  SKILL -->|reads ready inputs, writes own files| FILES[(hand-off files in user project)]
```

## Invariants & Rules

### AD-1 — One repo, one install channel, self-contained skills

- **Binds:** R13, all skills
- **Prevents:** a skill that works only when the whole repo is loaded as a plugin, and breaks when `npx skills` installs its folder alone
- **Rule:**
  - Every skill lives at `skills/rpcn-<job>/`.
  - **Repo:** `github.com/ajurcenk/rpcn-skills`. Users install with `npx skills add ajurcenk/rpcn-skills`. The Claude Code plugin marketplace is not a supported channel. [ADOPTED]
  - The repo root keeps `.claude-plugin/plugin.json` (`"name": "rpcn-skills"`, `version`) as the version source (AD-12). `claude --plugin-dir` and `claude plugin eval` load the repo root during development only.
  - A skill uses only files inside its own folder: no `../`, no repo-root paths, no reads from another skill, and no plugin-only variables such as `${CLAUDE_PLUGIN_ROOT}`. `npx skills` installs each skill folder alone, whole, and lets users pick a subset (verified on vercel-labs/skills 1.7.6, 2026-11-03; users run the latest).
  - **Only `rpcn-` skills are discoverable:** `npx skills add ajurcenk/rpcn-skills --list` lists only `rpcn-` skills. `npx skills` scans many folders besides `skills/` (among them `.claude/skills/`, `.agents/skills/` and a root `SKILL.md`), so no `SKILL.md` is tracked outside `skills/rpcn-*/`. The BMad skills used to build this repo live in the gitignored `.claude/skills/` and `.agents/skills/`. `skills-lock.json` is committed, and contributors restore them with `npx skills experimental_install` (a preview command that restores into `.agents/skills/` only).

### AD-2 — Shared files: one source, copied, drift-checked

- **Binds:** R8, R11, R16, all skills
- **Prevents:** a skill breaking under a partial install, and copies of shared files drifting apart
- **Rule:**
  - **Sources:** every file used by more than one skill has one canonical source under `tools/shared/`:
    - `rpcn_check/`, the check script
    - `formats/<artifact>-format.md`, the hand-off formats with their readiness lists
    - `generated/`, the generated references
    - `facts/<topic>.md`, curated behaviour facts that more than one skill uses (such as `caches.md`), each with a `SOURCES.md` row (AD-15)
  - **Sync:** `tools/sync_shared.py` copies them byte-for-byte into each skill, as listed in that skill's `skills/rpcn-<job>/shared.txt`. CI fails if any copy differs from its source.
  - **Edits:** a skill never edits a copied file; changes go to the source.
  - **Binary calls:** no code, including `tools/gen_refs.py`, runs `rpk connect` except through `rpcn_check`. [ADOPTED]

### AD-3 — Script runtime: `uv` with PEP 723

- **Binds:** R8, every script in `tools/` and `skills/*/scripts/`
- **Prevents:** scripts that need different runtimes or undeclared packages
- **Rule:**
  - **Header:** every Python script starts with a PEP 723 header and runs as `uv run <path>`. Scripts that ship inside a skill (`skills/*/scripts/`) declare `requires-python = ">=3.10"` and use the standard library only. Developer tools (`tools/`, `rpcn-test-skills`) may declare `">=3.11"`, and may list packages in their header (for example `pyyaml` in `validate_skills.py`).
  - **Banned:** never `python` or `pip`, and no `jq`.
  - **Compatibility field:** each skill sets `compatibility: "Requires rpk with Redpanda Connect >= 4.100.0, and uv."`
  - **Calling scripts:** SKILL.md calls `uv run ${CLAUDE_SKILL_DIR}/scripts/rpcn_check.py …`, with one line saying the path is relative to this SKILL.md's folder when the variable is not expanded. [ADOPTED]

### AD-4 — The check-script interface

- **Binds:** R2, R3, R5, R8, every skill
- **Prevents:** skills parsing `rpk connect` output in different ways, or calling it with different flags
- **Rule:**
  - **Subcommands:** `binary | lint | blobl | list | fields | run | test | hash | source`.
  - **Envelope:** each prints one JSON object:
    `{"schema": 1, "ok": bool, "command": str, "binary": {"path": str, "version": str}, "errors": [{"file": str, "line": int|null, "column": int|null, "message": str}], "data": object}`.
    The `data` shape for each subcommand is fixed in `tools/shared/rpcn_check/SCHEMA.md`, versioned by `schema`.
  - **`binary`** returns `data`:
    `{"plugin_version", "refs_version", "newer_than_refs": bool, "headless": bool}`.
    Every skill calls it first.
  - **`fields <kind> <component>`** returns the component's fields from the installed binary's `list --format json-full`, which also carries defaults and descriptions (decision 2026-10-30). Author and Design use this, not the generated references, to check fields.
  - **`run`** is a bounded dry run with `--timeout` (default 10 s) and a file as input.
  - **`hash <files…>`** returns the sha256 of each file.
  - **`source`** (AD-16) fetches RPCN source for `rpcn-explain`:
    - `source <category> <component>` returns the component's file from the generated source index. `source --path <repo> <path>` returns another file in the same repo, at the same tag.
    - **Tags:** connect `v<version>` from the binary's version, only when it matches `^\d+\.\d+\.\d+$`; benthos from connect's `go.mod` at that tag. Never another tag or branch.
    - **Fetch:** `raw.githubusercontent.com` only, standard library, a per-request timeout and a 512 KiB cap, `GITHUB_TOKEN` sent when set and never required, no on-disk cache.
    - **Data:** `{"repo", "tag", "benthos_version", "path", "url", "licence", "text", "index_pin"}`, with `licence` read from the file's header (Apache-2.0, RCL or MIT). A benthos file is MIT, from its repo licence; a connect file with no licence line is `unknown`, which readers treat as RCL, so it is never quoted (decision 2026-12-18).
    - **Exit 2**, each with its own `errors` message: no network or a TLS failure, rate limited, not a release version, tag not found, component not indexed, file not found, and a file that doesn't register the component.
    - **Tests:** CI tests run offline against a fixture tree through a test-only base-URL variable. The no-network eval case sets its `EVAL_`-prefixed form to an unreachable address (AD-13).
  - **Exit codes:** `0` when `ok`, `1` when a check failed, `2` for a usage or environment error (binary missing, below 4.100.0, bad arguments).
  - **Lint output:** lint has no JSON mode, verified on both pins, so `rpcn_check` parses its text output into `errors`.
  - **Arguments** are fixed:
    - lint: `lint --deprecated --skip-env-var-check`
    - run: `run --set http.enabled=false`
    - `--resources <file>` once per unique file, then `--env-file <file>`
    - blobl: `blobl [--env-file] --file <mapping>`
    - never `-v`, `--verbose`, `-` or `--chilled`
  - **Binary lookup:**
    1. `RPCN_BINARY` or `EVAL_RPCN_BINARY`
    2. `rpk` on PATH, run as `rpk connect`
    3. `redpanda-connect` on PATH

    The version comes from the `Version:` line, with a leading `v` stripped.
  - **Showing results:** a skill shows a result only after `ok: true`, or after reporting the remaining `errors`.

### AD-5 — Supported and tested binaries

- **Binds:** R8, R12, CI
- **Prevents:** a skill tested on one RPCN version behaving differently on another
- **Rule:**
  - **Floor:** 4.100.0 is the minimum.
  - **CI test versions:** CI tests every check against the floor and the newest RPCN release, which rolls forward through AD-14.
  - **Flavour:** the plain release build, not cgo, cloud or fips.
  - **Generated references** are built from the newest pin only.

### AD-6 — Hand-off files: one writer each

- **Binds:** R2–R7, R16, all skills
- **Prevents:**
  - a skill reading an unfinished or stale file
  - two skills writing the same file
  - names drifting between skills
- **Rule:**
  - **Files and writers:** files sit beside `<name>.yaml` in the developer's project. Exactly one skill writes each:

    | File | Only writer |
    |---|---|
    | `<name>.design.md` | rpcn-design (and Deviations entries from rpcn-author, AD-7) |
    | `<name>.yaml`, `<name>.resources.yaml`, `<name>.<label>.blobl`, `.env.example` | rpcn-author updates; rpcn-migrate only creates new ones |
    | `<name>_benthos_test.yaml` (`rpk connect test` cases) | rpcn-test (epic 2 confirms `rpk connect test` finds it by default) |
    | `<name>.samples.json` | rpcn-test (format in `formats/samples-format.md`) |
    | `<name>.test-report.md` | rpcn-test |
    | `<name>.change.md` (`change@1`, change mode's proposal) | rpcn-author |
    | `<name>.capacity.md` | rpcn-scale |
    | `<name>.deploy/` with `deploy.md` | rpcn-deploy (deploy-only overrides stay here) |
    | `<name>.tune-report.md` | rpcn-tune |
    | `<name>.migration-report.md` | rpcn-migrate |

  - **Proposing changes:** Test, Tune and Deploy never edit the YAML. They put proposed diffs in their own report, and Author applies them. Author applies a diff only to the files of the second table row (`<name>.yaml`, `<name>.resources.yaml`, `<name>.<label>.blobl`, `.env.example`), plus Deviations rows and `updated:` on `<name>.design.md` from its own change proposal only; this rule is about applying diffs, and Author's direct Deviations entries under AD-7 (interactive change mode's Edits) stay allowed. A diff against any other file is reported and never applied: that file's owner applies it. Author's own change proposal (`<name>.change.md`) is applied the same way, by Author alone, and never edited in place: a new request replaces it whole, and the reply and status block name an unapplied proposal it replaces; `superseded` is not used for `change`.
  - **Frontmatter:** every Markdown hand-off file starts with:
    - `artifact: design|test-report|change|capacity|deploy|tune-report|migration-report`
    - `format: <artifact>@<major>`
    - `pipeline: <name>`
    - `status: draft|ready|superseded`
    - `produced_by: rpcn-<job>@<plugin version>`
    - `rpcn_version: <binary version>`
    - `inputs: [{file, sha256}]`: every file it was made from, a design note it was only read against included
    - `updated: <ISO date>`
  - **Readiness:** a reader uses an input only when all of these hold:
    - its `status` is `ready`
    - its `format` major is one it knows
    - every `inputs` hash matches the current file (checked with `rpcn_check.py hash`)
    - its readiness list in `formats/<artifact>-format.md` passes

    Otherwise the reader treats the input as not ready.
  - **Pipeline YAML** has no frontmatter. It counts as ready when `<name>.test-report.md` is ready, that report's `inputs` hash matches the YAML, and its verdict is `pass`, which `rpcn_check.py hash --check` reports as `pipeline_ready`. A report's `ready` means the run is complete. A failing report is still `ready`, so Author can read its proposed changes (decision 2026-10-23).
  - **Entry points:** a missing design note never blocks these skills. Minimum inputs:
    - Scale: `<name>.yaml`, plus a workload description from the user
    - Deploy: `<name>.yaml` and `<name>.capacity.md`
    - Tune: `<name>.yaml` plus logs or metrics

### AD-7 — The design note is the contract between Design and Author

- **Binds:** R1, R15, R16; rpcn-design, rpcn-author, rpcn-test, rpcn-scale
- **Prevents:** a design and a pipeline that quietly diverge, and a Design re-run erasing Author's record
- **Rule:**
  - **Sections:** `<name>.design.md` has these, in order:
    1. Purpose
    2. Inputs
    3. Outputs
    4. Components
    5. Error handling (DLQ, retries, fallback)
    6. Delivery and ordering
    7. Idempotency
    8. Batching
    9. Throughput expectations
    10. Open decisions
    11. Deviations
  - **Components:** every component listed is checked with `rpcn_check.py fields`.
  - **Ready:** the note is `ready` when Open decisions holds nothing that blocks Author.
  - **Deviations:** entries are append-only rows (section, what, why, date, resolved).
    - Author may add rows and update `updated`, and nothing else.
    - When Design rewrites the note, it keeps every row, marking any it absorbed as `resolved`.
  - **Test** checks the pipeline against Error handling, Delivery and ordering, and Idempotency. It reports each mismatch as `mismatch`, or `deviation-recorded` when an unresolved row covers it.
  - **Scale** reads Throughput expectations when present.

### AD-8 — Headless status block

- **Binds:** R17, all skills
- **Prevents:** CI and evals each parsing a different ending, and skills deciding `blocked` by different rules
- **Rule:**
  - **When:** a skill runs headless when its prompt says it runs unattended, headless or non-interactively, or when `rpcn_check.py binary` reports `headless: true` (set by `RPCN_HEADLESS=1` or `EVAL_RPCN_HEADLESS=1`).
  - **Behaviour:** it never asks. Each gap becomes an entry in `open_questions`.
  - **`blocked`:** if and only if a required check fails, or a required input is missing or not ready (AD-6). An open component question the run depends on, which nothing it may use settles, counts as a missing required input: the run ends `blocked`, and its `[blocking]` decision names `rpcn-explain` (AD-16). This wins over a skill's own "never `blocked`" draft rule.
  - **`complete`:** otherwise, with any open questions listed.
  - **Ending:** exactly one fenced `json` block at the end:
    `{"status": "complete"|"blocked", "skill": "rpcn-<job>", "reason": str|null, "artifacts": [paths], "checks": {"lint": "pass"|"fail"|"skipped", "tests": "pass"|"fail"|"skipped"}, "open_questions": [str]}`

### AD-9 — Skill shape, descriptions and sibling edits

- **Binds:** R9, R12, R19, all skills
- **Prevents:** sibling skills stealing each other's triggers, and skills drifting in size or shape
- **Rule:**
  - **Description:** a short summary, then "Use when the user says …" with quoted phrases, then "Not for … — use rpcn-<sibling>" for each colliding sibling. At most 1024 characters.
  - **SKILL.md size:** around 800 tokens, and the validator warns above 1,200.
  - **References** are one level deep: `references/<topic>.md`, with generated ones flattened as `references/generated-<kind>.json`. Each is named only at the step that loads it.
  - **Last step:** SKILL.md ends with a "Next" step that names one sibling per situation.
  - **Sibling edits:** the epic that adds a skill also updates the existing siblings' "Not for" and "Next" lines and their eval negatives. That is the one allowed edit across epics.

### AD-10 — Naming and the clash list

- **Binds:** all skills, plugin, evals
- **Prevents:** collisions with `redpanda-data/connect` (`/rpcn:*`) and `redpanda-data/skills` (`/redpanda:*`), and case folders that can't be parsed
- **Rule:**
  - **Names:** skills are `rpcn-<job>`: the lifecycle jobs design, author, test, tune, scale, deploy and migrate, plus `explain` (AD-16), which is not a lifecycle step. The plugin is `rpcn-skills`.
  - **Clash list:** `tools/clash-list.txt` lists every skill and command name in the two existing sets. The validator fails on a name in it or in `retired.toml`.
  - **Eval case folders:** `evals/<skill>__<case>/`, with a double underscore between skill and case.

### AD-11 — References and failure modes

- **Binds:** R10, R11, R18, all skills
- **Prevents:** hand edits to generated content, and deprecated components lingering in skill text
- **Rule:**
  - **Generated:** `tools/gen_refs.py` writes `tools/shared/generated/` from `rpcn_check.py list` output for the newest pin, and AD-2 copies it. It also writes `generated/source-index.json` (AD-16): for each AD-5 pin, every component under its `list` name and category, mapped to its repo (`connect` or `benthos`) and the file that registers it. Connect wins when both repos register a name, build-tagged variants (such as `_wasm`) are skipped, and config templates are indexed by their template file. Bloblang functions and methods are not indexed (Deferred). The pin-roll job (AD-14) fails when a `list` component has no entry or an entry's path is missing at the new tag. Nobody edits these files by hand.
  - **Hand-written:** each skill's own `references/*.md`.
  - **Facts files:** `tools/shared/facts/<topic>.md` hold behaviour facts only, each under `### <id>` with the bullets Claim, Applies to (the AD-5 pin range it was proved on), Proof (`binary test`, or `source reading:` and its repo and path pairs) and Sources. Directions for a skill live in that skill's own references and cite the fact's id. The validator fails a facts file outside `tools/shared/facts/`, one that names a skill, or an entry missing a bullet.
  - **Failure modes:** `references/failure-modes.md`, copied from `tools/shared/failure-modes/` (AD-2) to each skill that needs it and to `rpcn-explain`. No skill keeps a hand-written failure-modes file. The skill epic creates it. Its entries are added by the curated process from epic 4, one per case:
    - Symptom
    - Cause
    - Fix
    - Source (a GitHub issue URL)
    - Fixed in (an RPCN version, or "open")
  - **Deprecated scan:** the validator scans every SKILL.md, hand-written reference and eval prompt. It fails on component names that the generated references mark deprecated or removed, for example `kafka` and `kafka_franz`, replaced by `redpanda`.

### AD-12 — Versions and retired names

- **Binds:** R18
- **Prevents:** skills reporting different versions under a partial install, and a retired name coming back with a new meaning. A build is identified by both stamps together, `plugin-version` and `rpcn-refs-version`, since a pin roll moves the second without a release
- **Rule:**
  - **Source of truth:** the plugin version lives in `.claude-plugin/plugin.json`.
  - **Stamp:** every SKILL.md's frontmatter carries a block-style `metadata:` map with the two lines `plugin-version: "<version>"` and `rpcn-refs-version: "<newest pin>"`, which both writers rewrite in place, and `rpcn_check` carries both as `PLUGIN_VERSION` and `REFS_VERSION`. A new skill's SKILL.md starts with both lines at the current values. Each has one writer:
    - A release commit writes `plugin-version`: in `plugin.json`, in every SKILL.md and in `PLUGIN_VERSION`.
    - `tools/gen_refs.py` writes `rpcn-refs-version` and `REFS_VERSION` from the newest pin in `tools/rpcn_versions.txt`, the same pin it writes into the component index `tools/shared/generated/components.json`, so they move with each pin roll. The release never touches them.
    - The validator fails a `plugin-version` or `PLUGIN_VERSION` that differs from `plugin.json`, and a `rpcn-refs-version` or `REFS_VERSION` that differs from that `pin`.
  - **Newer binary:** a skill warns before using its references when `binary` reports `newer_than_refs`.
  - **Retired names:** `retired.toml` lists renamed and removed skills. A listed name is never reused.
  - **Release:** a git tag `v<version>` on the stamp commit on `main`. `npx skills` installs from `main`.

### AD-13 — Evals

- **Binds:** R8, R12, R15, R17, R20
- **Prevents:** one skill measured by different rules than another, an accuracy gate that the tool cannot actually enforce, and a scoped record that claims a skill it never fully re-proved
- **Rule:**
  - **Trigger evals** stay in this repo. Cases use `claude plugin eval` (Claude Code ≥ 2.1.269): `evals/<skill>__<case>/` with `prompt.md` and `graders/`.
  - **Trigger cases** run with `--ablation none`, so `tool_used` graders count toward the score:
    - a positive case asserts `tool: Skill` with `input_match` on the skill name
    - a near-miss negative, for each sibling in the skill's "Not for" lines, uses `min: 0, max: 0`
    - `tools/eval_gate.py` computes suite accuracy from `aggregate-result.json`
  - **Task, hand-off and install checks** run in the separate test project `rpcn-test-skills` (sibling folder, not in this repo):
    - **Scenarios:** each lives in `scenarios/<skill>__<case>/` with `prompt.md`, an input `fixtures/` folder and `expect.toml` (the files that must exist, their `status`, and the AD-8 block that is expected).
    - **Runner:** `uv run run_scenarios.py` handles each scenario in turn:
      1. copies the scenario into a fresh temp folder
      2. installs the skills there through the AD-1 channel, `npx skills add <source> -s <skill> -a claude-code -y --copy`, from a local path or a git commit (locally, per AD-14)
      3. runs Claude Code headless with the prompt
      4. runs the installed skill's `rpcn_check.py lint`/`blobl`/`hash` over the files left on disk
      5. parses the final AD-8 block
    - **Chains** (Design then Author then Test) run each step as a fresh headless session on the same folder. That proves R16.
    - **Benchmark arms (R20):** each scenario marked `compare = true` in `expect.toml` runs in four arms, each in its own fresh folder:
      - `ours`: `rpcn-skills`
      - `connect-plugin`: the `redpanda-data/connect` plugin only
      - `skills-repo`: `redpanda-data/skills` only
      - `bare`: nothing installed
    - **Scoring:** every arm is scored by the same objective checks, using our `rpcn_check` (lint, Bloblang output, fields present in the binary), plus a quality judgement and the turns, time and tokens used.
    - **Results:** the runner writes a per-scenario comparison table with the winner into the results file.
    - **Benchmark sources:** the benchmark sets are installed from their local folders at a recorded commit. They are never installed into or vendored in `rpcn-skills`; adapting their text follows AD-15.
    - **Installing all three together** is not tested in version 1.
    - **Source code:** the test project never holds skill source. Installed skills there are gitignored.
  - **What users install:** the gate also measures the `npx` path.
    - Negatives assert that no `rpcn-` skill fired.
    - `eval_gate.py` checks the expected case list.
    - Each skill has a positive and a near-miss trigger scenario, run through `run_scenarios.py` on an `npx` install of that skill alone.
    - Every session records the skills it could see, and fails on an unexpected one.
    - `run_evals.py` runs the `rpcn-test-skills` unit tests first.

    This was decided for epic 2 on 2026-11-05.
  - **Repetition:** each trigger case and each scenario runs at least 2 times (3 until the user's decision of 2026-11-21, recorded in the initiative's Notes).
  - **Env vars:** native cases use only `EVAL_`-prefixed env vars.
  - **Gate:** trigger accuracy is at least 90%, out-of-scope negatives trigger no skill, and every scenario's produced files lint clean and match `expect.toml`.
  - **Records:** one file per run in `evals/results/`, at schema 2, its name carrying the date, the first 12 characters of the whole skills hash, and the mode (`full` or `scoped`; `retry` only on older records). It holds:
    - the whole skills hash;
    - a hash per skill: the same files and exclusions as the whole hash, limited to `skills/<skill>/`, with repo-relative paths (one shared function in `tools/eval_record.py`);
    - a descriptions hash: every skill's frontmatter `name` and `description`, parsed as `validate_skills.py` parses them, in name order;
    - the test project's HEAD, and the hashes of its runner files (`run_scenarios.py`, `arms.toml`) and of `tools/rpcn_versions.txt`;
    - for each scenario: its `install` list, the hash of each skill it installs, the hash of its folder, and its result;
    - the skills it covers, each at its hash.
  - **Valid pass:** a scenario's pass stays valid while all of these are unchanged: the hash of every skill in its `install` list, its folder, the runner files and the pins.
  - **Coverage:** a record covers a skill when every gated scenario that installs it has a valid pass, counting the runs it made and the passes it carried.
    - Scenarios with `gate = false` don't count.
    - `compare` scenarios (the R20 benchmark, run only with `--with-compare`) are outside coverage.
    - A file directly under `skills/` belongs to no skill, and fails the eval-record check.
    - A schema-1 record covers every skill only when its whole skills hash equals the current one.
  - **What a record runs:**
    - **The trigger suite, every time**, because routing depends on every description.
    - **Every gated scenario with no valid pass:** new, changed, or installing a skill that changed. So a chain or `npx_*` scenario runs when any skill it installs changed. It carries every valid pass.
    - **`--full`** runs every scenario. It does not imply `--with-compare`.
    - **`--retry`** is an alias of the default run: a failed scenario has no valid pass, so it re-runs.
    - **Scoped and retry records** never count as `full`.

    `run_evals.py` refuses to start while `sync_shared` reports drift (AD-2). AD-2 copies the shared files into each skill folder, so a change to a shared file changes the hash of every skill that carries it, and those skills run. AD-12 stamps and pin rolls change every skill's hash, so each needs a full run.

### AD-14 — CI and release

- **Binds:** R11, R12, R18
- **Prevents:** a merge that skips a check, a skill merged with no passing record for its own content, and a release without fresh references or proven only by scoped records
- **Rule:**
  - **On every pull request:**
    - `validate_skills.py`, owned by epic 1; epic 4 adds its deprecated scan and version checks. It covers names, descriptions, size, file references, the clash list, retired names, stamps and the deprecated scan.
    - the `sync_shared` drift check
    - the `rpcn_check` unit tests on every AD-5 version
    - the eval-record check (`tools/eval_record_check.py`). It reads only the committed records, because CI never has the test project, and it trusts each record's coverage list. It passes when one committed passing record (AD-13 Coverage) covers every skill at its current hash, and its descriptions hash equals the current one.
  - **Evals run locally, not in CI.** One command, `uv run tools/run_evals.py`, runs the trigger evals and the `rpcn-test-skills` scenarios with the developer's logged-in Claude Code. It writes a record in `evals/results/` (AD-13 Records), which is committed with the change. CI holds no Claude credentials. [ADOPTED]
  - **CI environment:** GitHub Actions on the repo, with uv from `astral-sh/setup-uv`. `tools/fetch_rpcn.py` downloads each version in `tools/rpcn_versions.txt` as a release binary, checks it against the published `.sha256`, and unpacks it into `.cache/rpcn/<v>/`. The folder is cached by the versions file. The `rpcn_check` tests run against those binaries through `RPCN_TEST_BINARIES`. CI installs no `rpk` and runs no evals (see Evals, above). [ADOPTED]
  - **Weekly job:** it detects a new RPCN release, runs `gen_refs`, rolls the newest pin, and opens a PR within one week.
  - **Release** runs only from a green `main` (AD-12), with a passing `mode: full` record for the whole skills hash (`tools/release.py`). Scoped and retry records never satisfy a release.
  - **Epic close:** from epic 10 on, an epic closes with a passing full record at its closing commit. This is a process rule in the PO's closure check; CI does not enforce it.

```mermaid
flowchart LR
  PR[Pull request] --> V[validate_skills] --> D[sync_shared drift] --> U[rpcn_check tests x versions] --> E[eval-record check: one record covers every skill] --> M[merge to main]
  R[New RPCN release] --> G[weekly job: gen_refs + pin roll PR] --> PR
  M --> REL[stamp commit + tag, full record]
```

### AD-15 — Content sources

- **Binds:** R8, R10, R11, R20, every skill, and every story that writes references
- **Prevents:** two skills shipping the same fact from different sources with different answers, and a skill trusting a checkout or a doc page over the user's binary
- **Rule:**
  - **At runtime**, a skill takes every fact the binary can report (components, fields, defaults, required and deprecated status, lint and Bloblang results) from `rpcn_check` (AD-4), or from the AD-11 generated references. Its own `references/` hold only what the binary can't report, and never restate a field, default or deprecation. Skills never fetch RPCN source code, docs, or doc tools such as the Redpanda Docs MCP while they run. The one exception is `rpcn-explain`, under AD-16: source files at the user's tag through `rpcn_check source` only. The Redpanda Docs MCP is not used in v1 (AD-16).
  - **Classify a fact by what it claims, not by which skill uses it.** Any statement of what RPCN does is a behaviour fact, even inside Design, Deploy or Tune guidance. The docs supply only recommendations, and each recommendation names the behaviour fact it rests on. A behaviour fact that more than one skill uses lives once in `tools/shared/` and is copied (AD-2).
  - **Each kind of fact has one source**, distilled at authoring time:

    | Kind of fact | Source | Pin |
    |---|---|---|
    | Behaviour: retry and backoff, ack and delivery, batching, `fallback`, ordering under `max_in_flight`, lint message strings, canonical config and test examples | The engine source: `redpanda-data/benthos` (MIT) at the version that connect's `go.mod` pins, plus `redpanda-data/connect` for connect-only components | The AD-5 newest pin when written, recorded as the connect tag plus the benthos version |
    | Recommendations for Design, Deploy and Tune | Official docs and cookbooks (docs.redpanda.com/connect, read directly or through the Redpanda Docs MCP) | The URL and the date read, since the docs are unversioned |
    | Failure modes | Resolved `redpanda-data/connect` GitHub issues, in the AD-11 entry shape. Other sources stay deferred. | The AD-11 "Fixed in" field |
    | Adapted phrasing, and the benchmark baseline | The existing skill sets, at their AD-13 benchmark commits | The AD-13 recorded commit |

    A kind of fact with no row here (for example Helm or Kafka Connect mappings) gets a row added to this table before the first story that ships it.
  - **Versions:** a fact that differs between 4.100.0 and the newest pin is written once per version, or checked at runtime through `rpcn_check`.
  - **Licence:** text is copied or adapted only from Apache-2.0, MIT or BSD files. Redpanda Community License files, and the unlicensed docs, may inform a fact in our own words, but are never copied.
  - **Provenance:** `SOURCES.md` has one row per file and source, with the columns File, Source, Pin, Licence and Proof. A failure-mode entry's own AD-11 Source field is its provenance. A reference file that adapts third-party text also says so in a closing line, so that a single-skill install keeps the attribution.
  - **Proof, by kind:**
    - behaviour facts and lint strings: a test backed by the binary that runs in CI on every AD-5 version
    - examples: lint, plus `rpcn_check test` where cases exist, on both pins
    - recommendations: the behaviour fact they cite, plus an eval
    - **source reading**, only for a behaviour fact about a component on the fixed list in `tools/shared/facts/outside-services.md` (components that need a broker, database or cloud store to run); the validator fails a source-reading Proof for any other component: the Proof starts `source reading:` and lists each repo and path, read at both AD-5 pins, and the skill text says the fact is read from source. The pin-roll job diffs those files at the new pin and flags a row whose files changed. A later binary test replaces it when one becomes practical.

    The binary is the arbiter of facts wherever it can show them. Evals judge whether a skill applies its references, not whether the references are true. Epic 4's validator fails a `SOURCES.md` row with no Pin, Licence or Proof.
  - **Release sync:** the AD-14 weekly pin-roll PR diffs `tools/shared/generated/` between the old and new pins. It lists the `SOURCES.md` rows whose pin is now older, and the behaviour tests re-run on the new pin in CI.

### AD-16 — Component questions: precedence and sources

- **Binds:** R23, `rpcn-explain`, `rpcn_check source`, `tools/shared/facts/`, the siblings' "Not for" lines (AD-9), evals (AD-13)
- **Prevents:** a component question ("can the `redpanda` cache back a `dedupe`?") answered from model memory, and two skills giving different answers to the same question
- **Rule:**
  - **The skill:** `rpcn-explain` answers questions about components and their fields: whether two components work together, which component fits a need, what a field or default does. It writes nothing in the user's project and is not a pipe in the artifact chain (AD-6). It may read a pipeline file the user names, read-only. Designing, writing, testing or changing a pipeline stays with its sibling, which it names in its reply.
  - **Sources, in order:**
    1. **The user's binary**, through `rpcn_check`: `list`, `fields` and `lint`. The bounded `run` on a temporary config outside the project (`generate` or a file input, no outside-services component) is not used in v1: rpcn-explain stays read-only, and a behaviour only a run would settle is `not known`, with the run offered for the user (decision 2026-12-21).
    2. **Curated facts**, inside the version range their entry was proved on: the facts files and failure modes copied from `tools/shared/`, each with a `SOURCES.md` row.
    3. **Source at the user's version**, through `rpcn_check source`: the component files the question names, then at most 5 more files by `--path` along the code path that settles it (as `dedupe` → the cache's `add`).
    4. **The Redpanda Docs MCP**, only when the client has it: prose, examples, Cloud support and licence flags. Never required. Not used in v1, since evals can't rely on it: a later story adds it, and the `docs` label is unused until then.

    The model's own memory is never a source, in any skill: a sibling that can't settle a component's behaviour from its references or the binary records it as an open question that names `rpcn-explain`. `rpcn-explain`'s `shared.txt` lists every facts file and failure-modes source. A curated fact outside its range ranks below source at the user's tag. On a conflict, the higher source wins, and the answer says so.
  - **Design measures:** the patterns come first. For a need the request states that no pattern covers, a sibling may pick a measure from the request itself (the risk, the requirement it threatens, the options a requirement rules out) and checks its components and fields on the binary. A measure is a recommendation (AD-15): any behaviour it relies on comes only from the sources above, else it is an open question that names `rpcn-explain`. The note marks such a pick as not a pattern.
  - **Labels:** every claim says how it is known, as one of `binary <version>`, `curated fact <low>–<high>`, `source <repo> <tag>`, `docs <URL> <date>`, or `not known`. A question nothing settles gets `not known` and what would settle it, never a guess. A path the index or `--path` can't reach is `not known`.
  - **Gaps:** the reply for a `not known` claim names what would settle it and offers a ready-to-paste GitHub issue text, which the user may file. Nothing is logged locally or filed automatically. Maintainers turn reported gaps into eval cases and fact stories.
  - **Outside systems:** a run that touches the user's brokers, databases or cloud stores is offered with its exact config and never done unasked. Without network, the answer comes from the binary and the curated facts, and names what it could not check.
  - **Headless (AD-8):** `artifacts` is empty, and each check the answer ran is in `checks`. Each `not known` claim is an `open_questions` entry. `blocked` only when `binary` fails or is below the floor.
  - **Promotion:** an answer that rests on source or docs alone is a candidate fact. A maintainer story proves it (AD-15) and adds it to `tools/shared/facts/`. `rpcn-explain` never writes to the repo.
  - **Licence:** licence is per file. Connect files carry an Apache-2.0 or Redpanda Community License header, and benthos is MIT. Source under the Redpanda Community License informs an answer in its own words and is never quoted beyond identifiers (AD-15).
  - **Evals:** trigger cases for component questions, misses that keep design, author and test requests with their skills, and answer cases graded by an `[answer]` table in `expect.toml` (`must_match`, `must_not_match`, `labels_required`), such as "says `redpanda` lets every repeat through and doesn't recommend `ristretto`".

## Consistency Conventions

| Concern | Convention |
|---|---|
| Skill names | `rpcn-<job>`, matching the folder name. Lowercase, hyphens only. |
| Hand-off names | `<pipeline-name>.<artifact>.<ext>` beside `<pipeline-name>.yaml` (AD-6) |
| Script names | `snake_case.py`, with a test beside it at `tests/test_<name>.py` |
| Dates | ISO 8601 |
| Versions | RPCN versions without `v` in files. The plugin uses semver. |
| Secrets | Always `${ENV_VAR}`, with names listed in `.env.example`. Never inline values in any artifact. |
| Script errors | Shown through the AD-4 `errors` array, never as prose |
| Format changes | A breaking change bumps `<artifact>@<major>`, and readers reject unknown majors |

## Stack

| Name | Version |
|---|---|
| Redpanda Connect (floor / newest) | 4.100.0 / 4.123.0 (rolling; the last line of `tools/rpcn_versions.txt`) |
| uv | 0.13.5 |
| Python (`requires-python`) | >=3.10 shipped scripts; >=3.11 developer tools |
| Claude Code (`claude plugin eval`) | >=2.1.269 |
| vercel-labs/skills (`npx skills`) | latest (tested 1.7.6) |
| Agent Skills spec | agentskills.io, current |

## Structural Seed

```text
rpcn-skills/
  .claude-plugin/
    plugin.json
  skills/rpcn-<job>/          # design author test tune scale deploy migrate, plus explain
    SKILL.md  shared.txt
    references/               # hand-written + synced formats + generated-<kind>.json
    scripts/rpcn_check.py     # synced copy
  tools/
    shared/rpcn_check/  shared/formats/  shared/generated/  shared/facts/
    sync_shared.py  gen_refs.py  validate_skills.py  eval_gate.py
    clash-list.txt
  evals/<skill>__<case>/
  retired.toml
  .github/workflows/
```

## Capability → Architecture Map

| Capability | Lives in | Governed by |
|---|---|---|
| R1, R15 Design | `skills/rpcn-design` | AD-6, AD-7, AD-9 |
| R2 Author | `skills/rpcn-author` | AD-4 (`fields`), AD-6, AD-7 |
| R3 Test | `skills/rpcn-test` | AD-4 (`lint`, `blobl`, `run`, `test`), AD-6, AD-7 |
| R4 Tune | `skills/rpcn-tune` | AD-6 (diffs, entry point) |
| R5 Scale | `skills/rpcn-scale` | AD-6, AD-7 |
| R6 Deploy | `skills/rpcn-deploy` | AD-6, conventions (secrets) |
| R7 Migrate | `skills/rpcn-migrate` | AD-4, AD-6, AD-8 |
| R8 Binary checks | `tools/shared/rpcn_check` | AD-2, AD-3, AD-4, AD-5 |
| R9, R19 Shape, Next | every SKILL.md | AD-9 |
| R10 Failure modes | `references/failure-modes.md` | AD-11 |
| R11 Release sync | `gen_refs`, weekly job, validator | AD-11, AD-14 |
| R12 Evals | `evals/` (triggers), `rpcn-test-skills` (scenarios) | AD-13 |
| R20 Benchmark | `rpcn-test-skills` arms | AD-13 |
| R13 Install | `skills/`, `.gitignore`, `skills-lock.json`, `.claude-plugin/plugin.json` | AD-1 |
| R16 Hand-offs | user project | AD-6, AD-7 |
| R17 Headless | every SKILL.md, `binary`, scenario runner | AD-8, AD-13 |
| R18 Versioning | `plugin.json`, stamps, `retired.toml` | AD-10, AD-12 |
| R23 Component questions | `skills/rpcn-explain`, `rpcn_check source`, `tools/shared/facts/` | AD-4, AD-15, AD-16 |

## Deferred

- **Load-test environment** for the ±20% checks (R4–R6): epic 5 decides it, and it must be reproducible and recorded in `<name>.capacity.md`. Epic 6 reuses it.
- **Org-facts file:** an initiative open question. It would be a new optional input under AD-6.
- **Capacity model for Scale:** epic 5.
- **Deployment specifics** (Helm chart source, BYOC API or CLI, layout inside `<name>.deploy/`): epic 5, within AD-6.
- **Migrate mapping tables:** epic 7, producing AD-6 files and the AD-8 status.
- **VS Code extension integration:** out of scope (initiative decision 2026-10-23).
- **Failure-mode sources beyond GitHub:** later, using the AD-11 entry shape.
- **Running evals in CI** (a Claude subscription token or company credentials): later, when others contribute. AD-14's local runner and eval-record check stay valid either way.
- **Windows:** out of scope. Skills, scripts and CI target Linux and macOS only.
- **Telemetry:** out of scope.
- **Claude Code plugin marketplace install:** out of scope (user decision 2026-11-03). `npx skills` is the only user channel (AD-1).
- **Release stamp and the eval record (open):** AD-12's stamp commit, and a weekly pin-roll that changes synced references, both change AD-14's skills hash, so neither can merge without a new local eval run. Epic 4 decides, before its stamp work, whether the stamp keys are left out of the hash and who runs evals for a pin-roll PR, including the AD-15 re-proofs it triggers. That decision also covers what the stamp edits (the shared `rpcn_check` source or the copies), and whether the eval-record hash should also cover `evals/` and `tools/eval_gate.py`.
- **What users install (open):** `npx skills` installs from `main`, so between releases users get unreleased content under the last version stamp. Epic 4 picks one: treat every merge that changes `skills/` as a release, or pin the install to a tag. It also decides how a retired skill's folder is removed from users' installs.
- **Bloblang functions and methods in the source index:** later. Until then `rpcn-explain` answers them from `blobl` runs on the binary and labels the rest `not known`.
- **The trigger gate's setup:** decided on 2026-11-05 and moved into AD-13 ("What users install").
