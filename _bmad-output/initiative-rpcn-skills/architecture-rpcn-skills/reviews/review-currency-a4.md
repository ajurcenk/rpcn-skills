# Currency review: AD-6 and AD-12 amendment (2026-12-15)

- **Lens:** every committed decision is confirmed against the project or the web, not asserted from training data.
- **Scope:** the two amended rules only (the `git diff` of `architecture-rpcn-skills.md`): AD-6's `<name>.change.md` row, the Proposing-changes sentence and the frontmatter `artifact` list (spine lines 147, 153, 155), and AD-12's Stamp rule (lines 255-258). The `updated:` bump on line 10 was also checked.
- **Outside technology:** none. The amendment names only in-repo tools and files. The unchanged lines next to it (`rpk connect test`, `npx skills`) are out of scope. No web check was needed.

## Verdict

**Pass, with two precision fixes.** Every claim in the amendment matches what the code does today. Nothing comes from training data, and nothing names an outside library or version that could go stale. Two wording points could mislead a later reader. Neither is a fact that is out of date.

## Claim-by-claim reality check

| # | Spine claim | Evidence | Result |
|---|---|---|---|
| 1 | `<name>.change.md`, `change@1`, written only by rpcn-author (l.147) | `skills/rpcn-author/references/change-format.md:1-14` ("rpcn-author is its only writer", `format: change@1`); `tools/shared/rpcn_check/rpcn_check.py:376` `KNOWN_FORMATS = {..., "change": (1,)}`; `skills/rpcn-author/shared.txt` copies `formats/change-format.md` | Confirmed |
| 2 | Author applies the proposal the same way it applies a report, and never edits the proposal (l.153) | `change-format.md:7-9` ("applies a ready proposal later, the same way it applies a test report, and never edits the proposal"); `skills/rpcn-author/SKILL.md:37,108` (Step 7, `apply-report.md`) | Confirmed, with the wording tension in F2 |
| 3 | Frontmatter `artifact` list includes `change` (l.155) | `tools/shared/formats/handoff-header.md` Header fields table lists `change` in the same order; `change-format.md:11-14` | Confirmed, same order in both |
| 4 | Every SKILL.md carries `metadata: { plugin-version, rpcn-refs-version }` (l.255) | `skills/rpcn-{author,design,test}/SKILL.md:6-8` all have `plugin-version: "0.1.0"`, `rpcn-refs-version: "4.123.0"` | Confirmed |
| 5 | `rpcn_check` carries `PLUGIN_VERSION` and `REFS_VERSION` (l.255) | `tools/shared/rpcn_check/rpcn_check.py:29-30` (`"0.1.0"`, `"4.123.0"`); the skills' copies at `skills/*/scripts/rpcn_check.py:29-30` match | Confirmed |
| 6 | The release commit writes `plugin-version` in plugin.json, every SKILL.md and `PLUGIN_VERSION` (l.256) | `tools/release.py:10-19` lists exactly those three targets and then runs `sync_shared.py`; `.claude-plugin/plugin.json` `"version": "0.1.0"` | Confirmed |
| 7 | gen_refs writes `rpcn-refs-version` and `REFS_VERSION`, and the release never touches them (l.257) | `tools/gen_refs.py:22-29` ("gen_refs owns this stamp; the release tool stamps only `plugin-version`"); `tools/release.py:37-39` ("`rpcn-refs-version` and `REFS_VERSION` belong to tools/gen_refs.py and are never touched") | Confirmed |
| 8 | Both move with each pin roll (l.257) | `tools/pin_roll.py:19,220,420` runs gen_refs ("the index, `REFS_VERSION`, the SKILL.md `rpcn-refs-version` stamps") | Confirmed |
| 9 | The validator fails a `plugin-version` that differs from plugin.json, and an `rpcn-refs-version` or `REFS_VERSION` that differs from the index's pin (l.258) | `tools/validate_skills.py:41-46` (stamps rule), `:64-68` (`repo` list), `check_stamps` and `check_rpcn_check` (~l.313-364), comparing against `COMPONENTS` = `tools/shared/generated/components.json` (`:134`) `pin` | Confirmed. The validator also fails `PLUGIN_VERSION` against plugin.json, which the rule leaves out (F3) |
| 10 | `updated: '2026-12-15'` (l.10) | Today's date | Confirmed |

## Findings

### F1 (medium): "the index's pin" is ambiguous in this spine

AD-12 (lines 257-258) names its source of truth as "the index's pin". The spine never says which file that is. The only nearby file it calls an index is the **source index** `generated/source-index.json` (line 238, and lines 98, 368, 457), which covers *every* AD-5 pin, not one. The file the code actually means is the **component index** `tools/shared/generated/components.json` and its `pin` key (`tools/validate_skills.py:134`, `tools/gen_refs.py:14-21`). gen_refs takes that pin from the last line of `tools/rpcn_versions.txt` (`tools/gen_refs.py:8-9`).

A reader working from the spine alone could check the stamp against the wrong file, or wonder which of the source index's pins counts.

**Fix:** write "the `pin` of `tools/shared/generated/components.json` (the newest line of `tools/rpcn_versions.txt`)", or define "the component index" once in AD-11 line 238.

### F2 (low): "never edited once written" against "writes a new proposal over its own old one"

Spine line 153 says Author's change proposal "is never edited once written". `change-format.md` (Status section, `superseded` bullet) says: "rpcn-author writes a new proposal over its own old one." Both can be true: replacing the whole file is not editing it, and the new file gets new `inputs` hashes. But a reader could take the spine to forbid the overwrite, or take the overwrite to break the rule.

**Fix:** "is never edited once written; a new request replaces it whole".

### F3 (low): the validator sentence leaves out `PLUGIN_VERSION`

Line 258 lists what the validator fails: `plugin-version` against plugin.json, and `rpcn-refs-version` and `REFS_VERSION` against the pin. The code also fails `PLUGIN_VERSION` against plugin.json (`tools/validate_skills.py:64-68`, and `check_rpcn_check`, which loops over `("PLUGIN_VERSION", ...)` and `("REFS_VERSION", ...)`). The spine undersells the check rather than overstating it, but the three-writer and three-check structure reads as complete when it is not.

**Fix:** "fails a `plugin-version` or `PLUGIN_VERSION` that differs from plugin.json, ...".

### F4 (info, adjacent and not part of the amendment): rpcn-author does not ship `handoff-header.md`

The new AD-6 row makes rpcn-author a writer of a Markdown hand-off with a header. `change-format.md:9` says "Its header follows `handoff-header.md`". `skills/rpcn-author/shared.txt` does not copy `formats/handoff-header.md`, and `skills/rpcn-author/references/` has no such file (rpcn-design and rpcn-test do carry it). `design-format.md` and `test-report-format.md` in rpcn-author already cite it the same way, so this gap is older than the amendment. It now matters more, because rpcn-author writes its own header. No spine change is needed. It is worth a backlog check.

### Not a finding

The skills' `rpcn_check.py` copies are not checked by the stamps rule. `tools/sync_shared.py --check` catches drift in them, and both release.py and gen_refs.py re-sync after they write. So the statement that `rpcn_check` carries both values holds for the copies too.
