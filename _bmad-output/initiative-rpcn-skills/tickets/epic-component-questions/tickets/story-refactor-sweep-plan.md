---
title: 'Refactor sweep (epic 9)'
type: 'refactor'
ticket: '9'
created: '2026-12-22'
status: 'built'
baseline_revision: '8a5ebfbc9b895607200ba958407e0457922b7116'
route: 'oneshot'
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

**Problem:** Epic 9's plans and reviews left a few small loose ends. Nothing was deferred to `deferred-work.md`.

**Approach:** Clean them up, with no change under `skills/`, so no eval record is needed (user, 2026-12-22: free items only):
1. Check that `evals/README.md`'s case counts match the folders.
2. Document the safe manual cleanup of old `evals/results/.resume/` folders.
3. (Dropped after review: narrowing the denied-tombstone check lost more real denials than it saved.)
4. Note gen_refs' two known build-tag limits in its docstring.
5. Check that the spine's AD-15 docs line is consistent with AD-16.

</frozen-after-approval>

## Implementation Notes

- Oneshot route.
- **Item 1:** no change. Classifying every miss case by its grader gives these counts, which match the README's rows exactly:

  | Skill | Out-of-repo negatives | Sibling negatives |
  |---|---|---|
  | rpcn-test | 5 | 5 |
  | rpcn-author | 3 | 5 |
  | rpcn-design | 1 | 6 |
  | rpcn-explain | 0 | 4 |

  The earlier "5 versus 7" note counted rpcn-test's out-of-repo negatives as sibling ones.
- **Item 2:** a `--prune-resume` flag would be new behaviour, which the sweep's rule sends to a new story. So instead, `evals/README.md` says which `.resume/` folders are safe to delete by hand.
- **Item 5:** no change. AD-15's docs row (l.338) is the maintainer-provenance table (where curated facts come from), not a runtime source. It doesn't conflict with AD-16's "not used in v1" for rpcn-explain. The reworded-case measurement is in epic 9's Notes, and the spine has no code-search item to update.

## Review Triage Log

**Pass 1 (quick lens), 2026-12-22:** 8 findings: medium 3, low 4, confirming 1. All are resolved; nothing deferred.

- medium, resolved by reverting item 3. The narrowed denied-tombstone check failed correct replies where another call's denial comes after `delete`. It also stopped catching common real denials: "Deletes don't produce…", "No tombstone is written for a `delete`", and a pronoun follow-up. The original, broader check stays. Its one rare false fail ("a `set` record is not a tombstone") is the cheaper risk.
- low, resolved by the same revert: the rewritten test fixture is restored.
- medium, patched: README's "any older one at any time" was wrong, because a hash comes back when `skills/` is reverted. It now says `--resume` and `--retry` read only the current hash's folder (its `retry-<stamp>/` copies included), and that a deleted old folder can't be retried again.
- low, patched: README's "short hash" now says it's the first 12 characters of the printed `skills_hash`.
- medium, patched: the gen_refs docstring claimed the `_js.go` limit fails loudly. In fact such a variant is indexed, and the first path in sorted order wins, with no error. Corrected.
- low, patched: the "only with `!` right before it" wording is now "a `!` before a parenthesis negates nothing".
- confirming: item 1's counts match the folders.
- confirming: no change under `skills/`.
