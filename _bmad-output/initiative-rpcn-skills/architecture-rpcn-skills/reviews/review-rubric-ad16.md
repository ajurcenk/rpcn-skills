---
reviewer: rubric-walker
target: architecture-rpcn-skills.md, AD-16 "Component questions" and its amendments to AD-2, AD-4, AD-10, AD-11, AD-15 (uncommitted update, 2026-12-05)
inputs: git diff of the spine, .memlog.md (2026-12-05 entries), SOURCES.md (caches rows), tools/shared/ tree, skills/rpcn-design and rpcn-author shared.txt, tools/rpcn_versions.txt, initiative Requirements
date: 2026-12-05
---

# Rubric review: AD-16 Component questions, and its amendments

## Verdict

**Revise before the rpcn-explain epic is sliced.** AD-16 fixes a real divergence point: the evidence the memlog records shows a component question answered from model memory, and a wrong answer (`ristretto`). The precedence order, the labels and the "never unasked" rule for outside systems are the right shape. But the `source` subcommand as specified cannot do what AD-16's step 3 asks of it. The runtime exception in AD-15 says "one file" while AD-16 says "follow the code path". Version mapping, network behaviour and CI testing of `source` are not decided. rpcn-explain's place under AD-8 and AD-13 is not stated. The spine names `tools/shared/facts/` while the working tree already uses `tools/shared/caches/`.

Severity: **Critical** means the epic cannot build the rule as written. **High** means two stories will read the AD differently, or it contradicts another AD. **Medium** means a rule can't be enforced, or a dimension is neither decided, deferred nor open. **Low** means wording or traceability.

---

## 1. Does it fix the real divergence points for the level below?

Yes for the main one. Without AD-16, a bare component question triggers nothing, and any sibling that answers one does so from its own references or from memory. AD-16 settles which skill answers, from which sources, in what order, and how each claim is labelled. The "Not for" sibling edits fall under AD-9's allowed cross-epic edit.

It misses the points listed in sections 2 and 5: how `source` reaches the second file of a code path, which tag a non-release build maps to, what happens on rate limits, how `source` is tested, and what rpcn-explain's headless ending looks like.

## 2. Are the touched Rules enforceable, and do they prevent their divergence?

### C1. `source <category> <component>` can't follow a code path, and "one file" contradicts "followed along the code path" (AD-4 `source`; AD-15 exception; AD-16 source 3). Critical.

- AD-16 source 3 says: "one file through `rpcn_check source`, followed along the code path that settles the question (as `dedupe` → the cache's `add`)". The example takes at least two files: `processor_dedupe.go`, then the cache's file (`kafka/cache_redpanda.go`). Many code paths also go through files that are not a component's own file (shared helpers, `internal/component/...`, batch policy code).
- AD-4's `source` only takes `<category> <component>` and looks the path up in the index. It cannot fetch a helper file, so any path that leaves a component file is unreachable.
- AD-15's exception says "one source file at the user's tag". Read literally, that allows one fetch per answer, which isn't enough for the AD's own example. Read loosely ("one file per call"), nothing bounds how many calls an answer makes.
- The epic will pick one reading: (a) one component file per answer; (b) many component files; (c) the skill adds arbitrary paths (for example by guessing a path, or through a web fetch). Reading (c) is the divergence AD-15 exists to prevent.
- **Fix:** decide one of these and write it into AD-4 and AD-15:
  - "`source <category> <component>` fetches a component's file; `source --path <repo> <path>` fetches any file under the index's known roots in the same repo at the same tag. An answer makes at most N `source` calls (say 5). The skill never fetches source any other way." Change AD-15's exception to "source files at the user's tag through `rpcn_check source` only (at most N per answer)".
  - Or narrow AD-16 source 3 to "the component files of the components the question names", and say that a question needing a helper file gets `not known` plus a promotion candidate.

### H1. The version-to-tag mapping isn't decided for builds that aren't plain releases, or for versions outside the index (AD-4 `source`; AD-11 index). High.

- `source` "takes the connect tag from the binary's version". AD-4's binary lookup strips a leading `v` from the `Version:` line. Users can run a dev build, a release candidate (`4.121.0-rc1`), a cgo, cloud or fips flavour (AD-5 only tests the plain build), a build from a commit (version string that is a hash or `0.0.0-...`), or a `redpanda-connect` from a distro package. Nothing says whether `v<version>` is tried as is, mapped to the nearest release, or refused.
- The index maps paths at the newest pin (4.120.0). The memlog's last constraint says a path moved since the user's tag "falls back to not known", but that rule is in the memlog only, not the spine. Two more cases aren't covered: a user binary newer than the newest pin (a new component isn't in the index), and an old binary that has a component the newest pin removed.
- Without a rule, the epic's `source` implementation and its SKILL.md can each improvise: fetch `main`, fetch the newest pin, or give up. Fetching a different tag than the user's binary silently breaks AD-16's "source at the user's version" label.
- **Fix:** add to AD-4 `source`: "The tag is `v<version>` only when `<version>` matches `^\d+\.\d+\.\d+$`; any other version is exit 2 with an error naming the version, and the answer labels source claims `not known`. A path the index maps but the tag doesn't have (HTTP 404) is exit 2 too. A component missing from the index is exit 2. `source` never falls back to another tag or branch." Move the memlog's "moved path falls back to not known" into the rule.

### H2. `source` fetches more than "one file", and network behaviour isn't specified (AD-4 `source`). High.

- For a benthos component, `source` must first fetch connect's `go.mod` at the tag to learn the benthos version, then the file. That is two HTTPS requests, against AD-4's "fetches that one file".
- Host, authentication, timeout and rate limits are not decided. `api.github.com` allows 60 unauthenticated requests an hour per IP. `raw.githubusercontent.com` is not rate-limited the same way, but throttles and is blocked in some corporate networks. Whether `GITHUB_TOKEN` is read, and whether a 403/429 is exit 2 with a distinct message, will differ between implementations.
- Caching isn't decided. A session asking three cache questions refetches `go.mod` three times, and there's no rule on whether a cache directory is allowed. A cache would also write a file, which touches AD-16's "writes no file" (see M2).
- **Fix:** add to AD-4: "`source` uses `https://raw.githubusercontent.com/redpanda-data/<repo>/<tag>/<path>` only, with a 10 s timeout per request and a size cap of X KiB. It reads `go.mod` first for a benthos file; `data` gains `benthos_version`. It sends `GITHUB_TOKEN` when set and never requires it. HTTP 403/429 and timeouts are exit 2 with the status in the message. No on-disk cache in version 1" (or name the cache folder, outside the user's project, and its key `<repo>/<tag>/<path>`). Record whichever you choose; if undecided, add it to Deferred as an open question for the rpcn-explain epic.

### H3. Testing `source` in CI isn't decided, and AD-14's unit tests would hit the network (AD-14; AD-4). High.

- AD-14 runs "the `rpcn_check` unit tests on every AD-5 version". `source` is the first subcommand that talks to the network. A test that fetches from GitHub on every PR is flaky and rate-limited on shared runners. A test that doesn't fetch never checks the go.mod parse, the URL build or the 404 path.
- Nothing says how `source-index.json` itself is checked: that every component in `generated/components.json` has an entry, and that every mapped path exists at the newest pin. A wrong index silently turns answers into `not known` or the wrong file.
- AD-3 says shipped scripts use the standard library only, so the test seam must be standard library too (for example an injected opener, or `RPCN_SOURCE_BASE_URL` pointing at a local `http.server` that serves a fixture tree).
- **Fix:** add to AD-14: "`rpcn_check source` unit tests run offline against a fixture tree served from `tests/fixtures/source/` through `RPCN_SOURCE_BASE_URL` (or a monkeypatched opener); no PR test reaches GitHub. The weekly pin-roll job (which already has network) checks that each index path exists at the new pin's tag and that the index covers every component in `components.json`." Say whether `RPCN_SOURCE_BASE_URL` is test-only (`EVAL_`/test prefix) so a user can't redirect it by accident.

### M1. Precedence lets a pinned curated fact outrank source at the user's own version (AD-16 sources; AD-15 proof). Medium.

- The order is binary, then curated fact, then source. A curated fact is proven at 4.100.0 and 4.120.0. A user on 4.108.0 may run code that differs from both pins (a change that landed and was reverted, or a change between the floor and the newest pin, which the "same at both pins" proof doesn't see). Source at the user's tag is more specific to the user, yet loses.
- The "On a conflict ... the answer says so" rule helps, but the skill has no reason to fetch source when a curated fact already answers, so the conflict is never seen.
- **Fix:** either state that curated facts are trusted for every version between the pins (and make the source-reading proof claim exactly that: "same at both pins" plus "no change to the file between them", checked by `git log <old>..<new> -- <path>`), or put source at the user's tag above a curated fact when the user's version is outside the fact's Pin range.

### M2. "Writes no file" conflicts with a bounded `run` on "a config of its own" (AD-16 the skill and source 1; AD-4 `run`). Medium.

- AD-4's `run` takes a file. AD-16 lets rpcn-explain run "a config of its own whose input is `generate` or a file". That config has to be written somewhere. "It writes no file" read literally forbids the run; read loosely, the skill might write the config into the user's project next to their pipeline, where AD-6 owns every name.
- **Fix:** "It writes no file in the user's project. A probe config for `run` goes in a fresh temp directory (`tempfile.mkdtemp`), which it removes after the run." Or let `rpcn_check run` accept a config on stdin, with AD-4's ban on `-` narrowed to the binary's arguments.

### M3. The source-reading proof tier can't be checked, and goes stale silently (AD-15 proof). Medium.

- "Says the code path is the same at both" is a free-text claim. Epic 4's validator checks only that Pin, Licence and Proof are present, so a source-reading row passes with any Proof text.
- Release sync "lists the `SOURCES.md` rows whose pin is now older, and the behaviour tests re-run on the new pin". A source-reading row has no test to re-run, so on a pin roll it is listed and nothing else happens. Under AD-14's weekly roll, these rows drift out of date with no gate.
- "The binary is the arbiter of facts wherever it can show them" now has two arbiters again (binary and a maintainer's reading), which the AD-15 rubric review flagged before. That is acceptable only if the tier is visibly marked and re-checked.
- **Fix:** require each source-reading row's Proof to start with `source reading:` and list `repo path` pairs. Let the pin-roll job re-hash or diff each listed file between the old and new tag, and fail the PR (or open a re-proof task) when one changed. Have the validator check the prefix and that the skill text near the fact carries a fixed marker (for example "read from source").

## 3. Can anything under Deferred let two units diverge?

The one new Deferred item, "How `rpcn-explain` gaps reach maintainers (open)", has one writer (rpcn-explain) and no consumer yet, so it can't cause divergence. It is correctly open. Nothing else was added to Deferred, which is the problem in section 5: several dimensions are neither decided nor deferred.

## 4. Does AD-16 contradict or quietly weaken another AD?

- **AD-1 (self-contained):** "Curated facts: `references/` copied from `tools/shared/facts/` and the failure modes". To answer any component question, rpcn-explain must carry every facts file and every failure-modes file in its own `shared.txt`. Nothing says so, so it could ship with a subset and answer `not known` where design would answer. **Low/Medium. Fix:** "rpcn-explain's `shared.txt` lists every file under `tools/shared/facts/` and `tools/shared/failure-modes/`; the validator checks it." It also needs `source-index.json` copied as `references/generated-source-index.json` (AD-9 flattening), which isn't stated.
- **AD-2 (shared files):** the spine names `tools/shared/facts/<topic>.md`. The working tree already has `tools/shared/caches/caches.md`, and both `shared.txt` files map `caches/caches.md`, and `SOURCES.md` rows 31 and 32 cite `tools/shared/caches/caches.md`. `tools/shared/failure-modes/` also exists but isn't in AD-2's list (AD-11 names only the copy, `references/failure-modes.md`). **Medium. Fix:** move `caches/caches.md` to `facts/caches.md` (and update both `shared.txt` files and the `SOURCES.md` rows) in the same change, or name the folder `caches/` in the spine. Add `failure-modes/` to AD-2's list while there.
- **AD-3 (standard library only):** `source` uses `urllib` with a size cap, so it fits. TLS on some systems (older macOS Python builds without certificates) fails with a standard-library-only client; that becomes an exit 2 and should be named in the error. Low.
- **AD-4:** see C1 and H2. The data shape (`{"repo", "tag", "path", "url", "text"}`) must also go into `SCHEMA.md`; AD-4 already says that shapes are fixed there, so the epic has to add it. Fine.
- **AD-6 (one writer):** rpcn-explain writes nothing and reads a named pipeline read-only, so there is no clash, apart from M2's probe config.
- **AD-8 (headless):** see section 5, H4.
- **AD-9 (shape and budget):** the "Next" last step still applies; rpcn-explain should name a sibling per situation, which AD-16's "names the sibling in its reply" covers. The memlog says rpcn-test's description has 7 characters left, so adding "Not for ... use rpcn-explain" needs a trim. That's a constraint for the epic, recorded only in the memlog. **Low. Fix:** put it in AD-16's Binds or a one-line note: "the epic trims rpcn-test's description to fit its new Not-for line within 1024".
- **AD-10:** amended cleanly. `explain` should also be checked against `retired.toml`, which the validator already does. Fine.
- **AD-13 (evals):** see section 5, H5.
- **AD-14 (CI):** see H3.
- **AD-15:** the exception is narrow and named. The "one source file" wording contradicts AD-16 (C1). The precedence issue is M1, the proof tier M3.

## 5. Is every dimension decided, deferred or open?

### H4. rpcn-explain's headless ending isn't decided (AD-8). High.

- AD-8 binds all skills. Its block requires `artifacts` and `checks: {lint, tests}`, and defines `blocked` as "a required check fails, or a required input is missing or not ready".
- For an answer skill, it's unclear whether a question that comes out `not known`, no network, or no binary is `complete` or `blocked`; whether `checks.lint` is `skipped` or reflects a lint on the user's named pipeline; and where the answer goes, since the block has no answer field and scenarios parse only the block.
- **Fix:** add to AD-16: "Headless, rpcn-explain ends with the AD-8 block: `artifacts: []`; `checks` are `skipped` unless it linted a named pipeline; `blocked` only when the binary is missing or below the floor; each `not known` claim and each unchecked item becomes an `open_questions` entry. The answer text comes before the block."

### H5. How "answer checks" are graded isn't decided (AD-13). High.

- AD-13 scenarios assert files on disk and the AD-8 block (`expect.toml`). rpcn-explain writes no file, so a scenario has nothing to check except the block. The answer check in AD-16 ("says `redpanda` lets every repeat through and doesn't recommend `ristretto`") is a check on prose, and AD-13 has no grader for prose: no LLM judge, no regex grader, no expected-label check.
- The benchmark arms (R20) are scored with `rpcn_check` on produced files, so rpcn-explain can't take part as written, and the evidence that motivated AD-16 (the bare arm recommends `ristretto`) can't be measured.
- **Fix:** add to AD-13 (or AD-16 Evals): "`expect.toml` may carry `[answer]` with `must_match` and `must_not_match` regexes, applied to the final assistant text before the block, and `labels_required = true`, which checks that each claim line carries one of the AD-16 labels." Say whether rpcn-explain scenarios are `compare = true`, and if so how the other arms are scored (the same regexes).

### M4. No R binds AD-16 (traceability). Low.

- The traceability row says "Component questions (no R yet)". The spine's `binds:` list is unchanged, and the initiative has R21 and R22 but no R for this. Without a requirement, the epic has no "met when" test, and the PO can't slice against it.
- **Fix:** add an initiative requirement (R23) with a "met when" (for example the dedupe/redpanda question answered correctly with labels on both pins, and the near-miss design, author and test prompts staying with their skills), then bind it in AD-16 and in `binds:`.

### Coverage checklist

| Dimension | State in the spine | Finding |
|---|---|---|
| Headless/status block for rpcn-explain | not stated | H4 |
| Caching of fetched files | not stated | H2 |
| Rate limits, GitHub availability, auth | not stated ("no network" only) | H2 |
| Tag for a non-release build, or version outside the index | not stated (memlog only for moved paths) | H1 |
| Testing `source` in CI without network | not stated | H3 |
| Fetching more than a component file | contradicted | C1 |
| Grading answer checks | not stated | H5 |
| Where a probe config goes | contradicted | M2 |
| Re-proof of source-reading rows on pin roll | not stated | M3 |
| facts/ folder name vs working tree | contradicted | AD-2 note |
| How gaps reach maintainers | open (Deferred) | fine |
| Licence of fetched RCL source | decided (own words, identifiers only) | fine; checkable only by eval |
| Docs MCP optional | decided | fine |
