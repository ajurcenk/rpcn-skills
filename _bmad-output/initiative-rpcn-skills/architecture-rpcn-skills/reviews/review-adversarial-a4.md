---
review: adversarial
target: architecture-rpcn-skills.md (the 2026-12-15 amendments to AD-6 and AD-12)
date: 2026-12-15
method: pairs of units one level down that each obey every AD to the letter, yet build incompatibly; each amendment checked against the code
---

# Adversarial review: AD-6 `<name>.change.md`, and AD-12 one writer per stamp

## Verdict

**Accept, with two High holes to close first.** Both amendments describe what the code already does: `release.py` writes only `plugin-version`, `gen_refs.py` writes only the refs stamps, `KNOWN_FORMATS` has `change: (1,)`, and `handoff-header.md` lists `change`. So neither amendment is wrong about the code.

The holes are in what the amendments leave out:

- AD-12 now lets the refs stamp move without a release. That breaks AD-12's own Prevents line.
- AD-12 does not fix the stamp's line shape, or say who writes the first stamp in a new skill.
- AD-6 does not bound which files Author may apply diffs to.
- AD-6 does not say what a change proposal must list as inputs, or what happens to a proposal that is replaced before anyone applies it.

The spine changed while this review was being written: line 153 gained "never edited in place: a new request replaces it whole", and lines 257–258 now name `components.json` and `PLUGIN_VERSION`. This review is against that newer text.

Severity: **H**: two stories build incompatible files, or users get a wrong answer. **M**: implementations diverge, or nothing catches the gap. **L**: wording or drift.

---

## H1. The refs stamp moves between releases, so `plugin-version` no longer identifies a build

**Evidence.**
- Spine:252 (Prevents: "skills reporting different versions under a partial install").
- Spine:257 ("so they move with each pin roll. The release never touches them").
- Spine:261 ("`npx skills` installs from `main`").
- Spine:455 ("What users install", still open).
- `skills/rpcn-test/SKILL.md:7-8` holds `plugin-version: "0.1.0"` and `rpcn-refs-version: "4.123.0"`. Commit `304b6a0` (pin roll, 2026-12-15) moved the refs stamp, and `git tag -l` is empty.

**Pair.**
- Unit A: a user installs `rpcn-design` on 2026-12-05 from `main`. It is stamped `0.1.0` with refs 4.120.0, and its `references/generated-*` were built at 4.120.0.
- Unit B: the same user installs `rpcn-author` on 2026-12-15. It is stamped `0.1.0` with refs 4.123.0.

Both obey AD-12 exactly. On a 4.121.0 binary, `binary` reports `newer_than_refs: true` in Design and `false` in Author. Both skills report `plugin_version: "0.1.0"`, and the design note says `produced_by: rpcn-design@0.1.0`. Nothing in a hand-off file or a bug report tells the two builds apart. The amendment makes this happen on every weekly pin roll, not just in rare cases.

**Close it (amend AD-12, and settle the open item at line 455).** Pick one:
- (a) A pin roll that changes `skills/` counts as a release and bumps the patch version (this is the "every merge that changes `skills/` is a release" option already in Deferred).
- (b) Define a build's identity as the pair. `produced_by` becomes `rpcn-<job>@<plugin version>+refs<pin>`, and Prevents is reworded so that a partial install may mix refs versions but always reports both.

Either way, the Prevents line and the Stamp rule must agree.

## H2. The stamp's line shape and its first writer are unstated; the spine's own example breaks both tools

**Evidence.**
- Spine:255 writes the stamp in flow style: `metadata: { plugin-version: …, rpcn-refs-version: … }`.
- `tools/release.py` `render_skill_md` needs a line that is exactly `metadata:` and an indented `plugin-version:` line under it ("The line must already be there").
- `tools/gen_refs.py:175-202` needs the same, and exits 2 with "no `plugin-version:` line to put the stamp after".
- `tools/validate_skills.py:315-333` (`check_stamps`) reads the parsed YAML dict, so it accepts flow style.

**Pair.**
- Unit A: the epic that adds `rpcn-tune` writes `metadata: { plugin-version: "0.1.0", rpcn-refs-version: "4.123.0" }`, exactly as spine:255 shows. The validator passes and CI is green.
- Unit B: the next weekly `pin_roll.py` run, or `release.py prepare`, exits 2 on that SKILL.md.

Two units that each follow the rule can't work together.

A second gap sits in the same place. Neither writer creates a missing `plugin-version` line. So whoever adds a skill has to type the current `plugin.json` version by hand. That makes a third writer of `plugin-version`, which "Each has one writer" rules out.

**Close it (amend AD-12 Stamp).**
- The stamps are block-style lines under `metadata:`, `plugin-version` first, each quoted.
- The epic that adds a skill writes both lines once, copying `plugin.json`'s version and the index `pin`. This is the only time anyone besides the two named writers touches them.
- The validator fails flow style, or `release.py` and `gen_refs.py` accept it. Choose one and write it down.
- Change the example at spine:255 to block style.

## M1. AD-6 says "Author applies them" without saying which files a proposed diff may target

**Evidence.**
- Spine:153 says only that Author applies the diffs.
- The real limit is in `skills/rpcn-author/references/apply-report.md:52-75`: the pipeline, the resources files listed in `inputs`, `<name>.<label>.blobl`, `.env.example`, and, for a proposal only, Deviations-row and `updated:` hunks against the design note. Every other target is skipped.

**Pair.**
- Unit A: a future `rpcn-tune` story writes a tune report whose Proposed changes include a diff against `<name>.deploy/values.yaml` (a replica count) and against `<name>.design.md`'s Throughput section. AD-6 does not forbid that.
- Unit B: an Author story that reads only the spine applies "proposed diffs in their report". It writes a file that AD-6's table gives to rpcn-deploy, and edits a design-note section that AD-7 forbids.

Today's `apply-report.md` would skip both diffs, so the two Author implementations would behave differently. The limit lives in one skill's reference file, not in the spine, so a Tune or Deploy story has nothing to design against.

**Close it (amend AD-6 Proposing changes).** Name the targets Author may apply: the files in the second row of the table, plus, from Author's own proposal only, the AD-7 Deviations rows and `updated`. A proposed diff against any other file is reported and never applied. Its owner applies it.

## M2. A change proposal omits a design note it was only read against, so it stays `ready` after the note changes

**Evidence.**
- `tools/shared/formats/change-format.md:38-40`: "A design note the change was only read against, with no diff against it, is not an input either."
- That contradicts the shared header, `handoff-header.md:129-131`: "Every file the work read counts as an input."
- It also contradicts AD-6's first Prevents bullet (spine:134, "a skill reading … a stale file").
- `change.md` §1 reads the note and keeps the change in line with it, and for "apply the design change" it builds the whole proposal from the note.

**Pair.**
- Unit A: a headless Author run on "bring `orders.yaml` in line with its design note" writes a `ready` proposal from the note as it was then. The note has no Deviations row, so `inputs` is only the pipeline.
- Unit B: `rpcn-design` rewrites the note (AD-7 allows it), and the DLQ changes from a topic to an HTTP sink.

`hash --check orders.change.md` still reports ready, and Author applies a DLQ the design no longer asks for. A test report made from the same note would list it as an input and go stale (`handoff-header.md:161`).

**Close it.** Add to AD-6 Readiness: *a hand-off lists every file it was made from, including a design note it was only read against*. Then drop `change-format.md:38-40`'s exception. That is a change to the readiness list, so check whether it needs `change@2`.

## M3. "A new request replaces it whole" throws away an unapplied proposal with no record

**Evidence.**
- Spine:153 ("a new request replaces it whole").
- `change-format.md:52-53` ("`superseded` is not used: rpcn-author writes a new proposal over its own old one").
- Spine:158 still offers `status: … superseded` to every artifact.

**Pair.**
- Unit A: headless run 1, "add a DLQ", writes a `ready` `orders.change.md` that nobody applies.
- Unit B: headless run 2, "drop test orders", obeys AD-6 and writes over it.

The user then says "apply `orders.change.md`" and gets only the second change. The DLQ request is gone, and neither the reply nor the status block mentions it. Each pipeline has one proposal slot, and nothing guards it.

**Close it.**
- Author replaces a proposal only when it is `draft`, already applied, or stale (`hash --check` not ready).
- Otherwise headless ends `blocked` with "an unapplied ready proposal exists", or the new proposal carries the old items forward.
- Either way, state in AD-6 that `superseded` is not used for `change`, or drop it from the frontmatter list for that artifact.

## L1. The Deferred entry at spine:454 is now partly answered and partly wrong

- The amendment settles "what the stamp edits": `release.py` writes the shared source, and `sync_shared` writes the copies (`release.py` `prepare`).
- `release.py:8-10` records the 2026-12-04 decision to run evals between `prepare` and `tag`.
- What remains open: `eval_record.skills_hash` (`tools/eval_record.py:97-103`) still hashes whole SKILL.md files, so every pin roll now changes the hash through the SKILL.md stamps too. Who runs evals for the weekly pin-roll PR is still undecided.

Narrow the entry to what is actually open.

## L2. Where `gen_refs` reads the pin, and what it writes, is described differently in other places

- Spine:257 says `gen_refs` writes the stamps "from the `pin` of the component index". In fact `gen_refs.py:230,240-241` takes the newest line of `tools/rpcn_versions.txt` and writes the index `pin` and `REFS_VERSION` from it in the same run. The validator compares against the index, and `gen_refs --check` (`ci.yml:49`) catches the case where the versions file has moved on and the index has not. Say "from the newest pin in `rpcn_versions.txt`, the same value it writes to the index's `pin`".
- AD-2, AD-11 and the diagram at spine:36 still describe `gen_refs` as writing only `tools/shared/generated/`. It now also writes `rpcn_check.py` and every SKILL.md.
- The Stack table at spine:392 still says the newest pin is 4.115.0. It is 4.123.0 (`tools/rpcn_versions.txt`).

## L3. The shared header's "One writer per file" section lacks the new sentence

`tools/shared/formats/handoff-header.md:9-15` names Test, Tune and Deploy as proposers and Author as the one who applies their diffs. It does not mention Author's own proposal, or that a proposal is never edited in place. `change-format.md:6-9` does say this, so nothing breaks. But the header is the copy every skill gets, and AD-2 makes `tools/shared/` the single source. Add one sentence there.

---

## Rules checked against the code (no finding)

- `release.py` writes `plugin-version` in `plugin.json`, in every SKILL.md and in `PLUGIN_VERSION` only, and the docstring says it never touches `rpcn-refs-version` or `REFS_VERSION`. This matches spine:256.
- `validate_skills.check_rpcn_check` checks `PLUGIN_VERSION` against `plugin.json` and `REFS_VERSION` against the index `pin`, in the canonical source only. The copies are covered by the `sync_shared --check` drift check (`ci.yml:27`). This matches spine:258.
- `rpcn_check.py:376` has `KNOWN_FORMATS` with `"change": (1,)`. `handoff-header.md:21` lists `change` among the `artifact` values. Both match spine:155.
- `rpcn-author/references/change-format.md` is byte-identical to `tools/shared/formats/change-format.md` and is synced through `shared.txt:9`.
