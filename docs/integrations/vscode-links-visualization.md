# Instructions for Claude Code: show a pipeline's design links in the VS Code extension

You are working in the Redpanda Connect VS Code extension's repository. Add a
view that links each pipeline YAML file to its design note, test report and
change proposal, and shows whether the implementation is in line with the
design. Get the data from the `rpcn_check.py links` command that ships with
the rpcn-skills skills. Never parse the hand-off files yourself.

Read this whole file, then this repository's own conventions (its README,
`CLAUDE.md` or `AGENTS.md` if any, the extension's existing commands,
providers and tests), before you write code.

## Sources of truth (pinned)

Everything below is pinned to rpcn-skills commit
`3b66fdbaa5d4f0bc933b1b7f76145efbdba54afa`. If an rpcn-skills update changes the
contract, the `schema` field and these files say so.

| What | Link |
|---|---|
| **The `links` contract** (command, `data` fields, states, exit codes) | [`tools/shared/rpcn_check/SCHEMA.md`, section `links`](https://github.com/ajurcenk/rpcn-skills/blob/3b66fdbaa5d4f0bc933b1b7f76145efbdba54afa/tools/shared/rpcn_check/SCHEMA.md#links) |
| The JSON envelope every command prints | [`SCHEMA.md`, section Envelope](https://github.com/ajurcenk/rpcn-skills/blob/3b66fdbaa5d4f0bc933b1b7f76145efbdba54afa/tools/shared/rpcn_check/SCHEMA.md#envelope) |
| The header every hand-off file starts with | [`tools/shared/formats/handoff-header.md`](https://github.com/ajurcenk/rpcn-skills/blob/3b66fdbaa5d4f0bc933b1b7f76145efbdba54afa/tools/shared/formats/handoff-header.md) |
| The design note, `<name>.design.md` (`design@1`), and its Readiness list and Deviations table | [`tools/shared/formats/design-format.md`](https://github.com/ajurcenk/rpcn-skills/blob/3b66fdbaa5d4f0bc933b1b7f76145efbdba54afa/tools/shared/formats/design-format.md) |
| The test report, `<name>.test-report.md` (`test-report@2`), and its Design check section | [`tools/shared/formats/test-report-format.md`](https://github.com/ajurcenk/rpcn-skills/blob/3b66fdbaa5d4f0bc933b1b7f76145efbdba54afa/tools/shared/formats/test-report-format.md) |
| The change proposal, `<name>.change.md` (`change@1`) | [`tools/shared/formats/change-format.md`](https://github.com/ajurcenk/rpcn-skills/blob/3b66fdbaa5d4f0bc933b1b7f76145efbdba54afa/tools/shared/formats/change-format.md) |
| The implementation, to read for edge cases | [`tools/shared/rpcn_check/rpcn_check.py`, `cmd_links`](https://github.com/ajurcenk/rpcn-skills/blob/3b66fdbaa5d4f0bc933b1b7f76145efbdba54afa/tools/shared/rpcn_check/rpcn_check.py) |
| Why a described note doesn't hash its pipeline | [ADR: described notes keep the pipeline out of `inputs`](https://github.com/ajurcenk/rpcn-skills/blob/3b66fdbaa5d4f0bc933b1b7f76145efbdba54afa/docs/decisions/adr-described-notes-keep-the-pipeline-out-of-inputs.md) |
| Why a departure becomes a Deviations row | [ADR: a departure is a note diff inside the change proposal](https://github.com/ajurcenk/rpcn-skills/blob/3b66fdbaa5d4f0bc933b1b7f76145efbdba54afa/docs/decisions/adr-a-departure-is-a-note-diff-inside-the-change-proposal.md) |

## The link: how files are found

The link is a naming convention. Nothing is written into the YAML. For a
pipeline `<dir>/<name>.yaml` (or `.yml`):

| File | Written by | Shows |
|---|---|---|
| `<dir>/<name>.design.md` | rpcn-design | the design the pipeline should follow, and its Deviations (where the pipeline deliberately departs) |
| `<dir>/<name>.test-report.md` | rpcn-test | whether the pipeline was tested as it is now, and its Design check: each design section `ok`, `deviation-recorded` or `mismatch` |
| `<dir>/<name>.change.md` | rpcn-author (headless change mode) | a change proposal waiting to be reviewed and applied |

## The command

```bash
uv run <skill dir>/scripts/rpcn_check.py links <path to pipeline .yaml or .yml>
```

- **Where it is:** every installed rpcn-skills skill carries the same copy:
  `rpcn-author`, `rpcn-design` and `rpcn-test`, each in `scripts/rpcn_check.py`.
  In a workspace that installed the skills, that is
  `<workspace>/.claude/skills/<skill>/scripts/rpcn_check.py`. Look for the
  first one present, in that skill order, and make the path a setting the
  user can override.
- **Needs:** `uv` on `PATH`. It needs no Redpanda Connect binary and no
  network. It is read-only and fast (it hashes a few files), so it is safe to
  run on every save.
- **Working directory:** run it from the workspace root, and pass the pipeline
  path relative to it, or as an absolute path.
- **Output:** one JSON object on stdout (the Envelope, `schema` 1). Read
  `data` from it. Never parse stderr.
- **Exit codes:**
  - **0:** the pipeline exists; read `data`, even when every hand-off file is
    `missing`.
  - **2:** the pipeline is missing, isn't a file, doesn't end in
    `.yaml`/`.yml`, or the arguments are bad. `errors[0].message` says which.
    Show nothing for that file.
  - **Anything else, or JSON that doesn't parse:** treat it as "links
    unavailable", log it once, and show nothing.

## What to show

Keep each surface small, and drive every one from the same `data`:

1. **A CodeLens on line 1 of the pipeline file.** One lens per hand-off file,
   for example:

   ```
   Design: ready · 1 open deviation   |   Test: pass · current   |   Change: proposal ready
   ```

   Clicking a lens opens that file. A `missing` file shows an action instead,
   such as "Describe this pipeline" or "Test this pipeline", only if the
   extension already has such a command. Otherwise leave it out.
2. **A hover or tooltip on each lens** with the detail:
   - **Design:** each Deviations row with `resolved: no`, as
     `section: what (why, date)`.
   - **Test:** each Design check row, as `section: result`, with its `finding`.
     Add a warning line when `pipeline_current` is `false`: "The pipeline
     changed since it was tested".
   - **Change:** whether `pipeline_current` is still `true`. When `false`:
     "The proposal is stale: the pipeline changed since it was written".
3. **Diagnostics in the pipeline file** (the Problems panel):
   - one **Warning** per Design check row whose `result` is `mismatch`, at
     line 1, with the row's `section` and `finding`;
   - one **Information** when `test_report.pipeline_current` is `false` on a
     report that exists.
4. **Reverse links:** a CodeLens on line 1 of each hand-off file that opens its
   pipeline (`data.pipeline`), so the user can go both ways.

### Mapping states to labels

| `state` | Label | Notes |
|---|---|---|
| `missing` | "none" (or hide the lens) | No file |
| `ready` | "ready" | The header, inputs and status check out. **Not** the Readiness list: see below |
| `not_ready` | "not ready" | Show `reasons` in the hover. A common reason is an input that changed since the file was written (stale) |
| `malformed` | "malformed" | Show `error.message`, and `error.line` when set; the lens can open the file at that line |

**`ready` is not "usable".** `state: ready` means only that `hash --check`
passes. Before you label a design note as usable for building, also check its
Readiness list from `design-format.md`. The common case is an Open decisions
item marked `[blocking]`, which makes the note a draft in all but name.
Either read the note's Open decisions section for `[blocking]`, or
(preferred) label `ready` as "ready (header)" and leave the judgement to the
skills. Do not invent other rules.

### When the implementation is "in line" with the design

Show a single summary tick, "In line with the design", only when all of these
hold:

- `design.state` is `ready`;
- `test_report.state` is `ready`, `test_report.pipeline_current` is `true` and
  `test_report.verdict` is `pass`;
- no `test_report.design_check` row has `result: mismatch`.

Open Deviations (`design.open > 0`) are allowed: the design accepted them.
Show the count next to the tick.

## When to refresh

- **Triggers:** run `links` when a pipeline file opens, and again whenever
  that pipeline or any of its three sibling hand-off files is created,
  changed, renamed or deleted (a file-system watcher on
  `**/*.{yaml,yml,design.md,test-report.md,change.md}`).
- **Debounce:** about 300 ms. Cancel an older run for the same pipeline when a
  newer one starts.
- **Cache:** keep the last `data` per pipeline path, so the lens doesn't
  flicker while a run is in flight.
- **Which files:** only YAML files that look like Redpanda Connect pipelines,
  using the same test the extension already uses for its other features (or a
  top-level `input:`, `pipeline:` or `output:` key). Don't run it for every
  YAML file in the workspace.

## Rules

- **Read-only:** never write, rename or create a hand-off file from this
  feature. Changes go through the skills: rpcn-design writes notes,
  rpcn-author applies proposals, and rpcn-test writes reports.
- **Never reimplement the hash check or the table parsing.** If you need a
  field `links` doesn't give, ask for it to be added to rpcn-skills' `links`
  command (and its SCHEMA.md), rather than parsing Markdown in the extension.
- **No YAML annotations:** don't add comments or keys to the user's pipeline
  YAML to store the link. Redpanda Connect's lint rejects unknown top-level
  keys, and the naming convention is the contract.
- **Degrade quietly:** no `uv`, no installed skill, or an unexpected exit
  means no lenses, no errors in the editor, and one line in the extension's
  output channel.

## Tests

Add tests in the extension's existing test setup:

- **Mapping:** a fixed `links` JSON for each case, run through the code that
  turns `data` into lenses, hovers and diagnostics:
  - all files `ready` and in line;
  - a report with `pipeline_current: false`;
  - a `mismatch` row;
  - a `not_ready` note with reasons;
  - a `malformed` report with a line;
  - a `ready` proposal;
  - all three `missing`.
- **Process handling:** exit 0, exit 2 with an error, a non-JSON stdout, and a
  missing `uv`, using a fake command, not the real script.
- **Optional end-to-end test:** for a workspace with the skills installed, use
  a pipeline, a ready note with one open Deviations row, and a ready report
  whose Design check reads `2 ok, 1 deviation-recorded, 0 mismatch`. Expect
  three lenses and the "In line with the design" tick with "1 open
  deviation". The rpcn-skills test repository's `chain_change_departs`
  scenario produces exactly this folder.

## Done when

- **Pipeline file:** opening a pipeline that has a note, a report and a
  proposal shows the three lenses, their hovers, and the summary tick when the
  rules above hold.
- **Refresh:** editing the pipeline turns the report's lens to "changed since
  tested" without a reload.
- **Reverse links:** each hand-off file has a lens back to its pipeline.
- **Degrading:** with no `uv` or no installed skill, nothing breaks and
  nothing shows.
- **Tests:** the tests above pass in the extension's CI.
