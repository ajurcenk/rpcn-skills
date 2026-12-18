---
title: "The pin-roll job checks the source index's coverage"
type: 'feature'
ticket: '3'
created: '2026-12-18'
status: 'built'
baseline_revision: '3d1d29a95fa6d6c8bbd73bba2a85c4e4d76e629e'
route: 'oneshot'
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

**Problem:** After story 9.2, a pin roll whose new tag has a listed component with no registering file fails deep inside `gen_refs`, with a long one-line error. The roll checklist doesn't mention the source index, and the dry run's "planned" list leaves it out (epic 9 R3; AD-11, AD-14).

**Approach:** `pin_roll` reports a source-index coverage gap as its own failure, naming each component. The dry run lists `source-index.json`, and the checklist gains an item for it. Offline tests cover all three.

**Decisions (2026-12-18, user):**
- A coverage gap fails the roll with a new state, `source-gap` (exit 1). The result names every missing component and points to gen_refs's registration rules. No branch or PR is opened, and the tree is restored, as for any failed roll.
- There is no separate check for a path missing at the new tag, because gen_refs rebuilds every pin from its own tarball. A test proves the build never keeps an entry from the old index.

</frozen-after-approval>

## Implementation Notes

- Oneshot route: about 60 lines in `tools/pin_roll.py` and its tests. gen_refs (story 9.2) already finds the gap and raises it as a `GenError` naming every component.
- "An entry's path is missing at the new tag" can't happen in a fresh roll. gen_refs rebuilds the index for every pin from that pin's own tarball, so every path it writes exists at that tag. The real risk is a stale index carried across a roll, and the rebuild rules that out.

## Review Triage Log

**Pass 1 (quick lens), 2026-12-18:** 8 findings: medium 1, low 7. All 8 are patched; none was deferred or rejected.

- medium, patched: a gap on more than one pin named only the first. `build_source_pins` now collects every pin's gap before raising, and `source_gaps` is a list of `{pin, missing}`. Test `test_gaps_on_every_pin_are_named_at_once`.
- low, patched: gen_refs's docstring now documents `source_gaps`.
- low, patched: pin_roll's Exit 1 paragraph says "a pin lists", rewrapped.
- low, patched: pin_roll's steps 4 and 6 name the source index, the `source-gap` state and the spot-check item.
- low, patched: the gap message points to `file_registrations` in rpcn_check.py and to the build-tag skip in gen_refs.py.
- low, patched: the checklist item is reworded as a spot check. The job already enforces coverage.
- low, patched: the duplicate test is folded into `test_gen_refs_exits_2`, which now checks that `source_gaps` is None.
- low, patched: added `test_a_roll_drops_the_old_pins_entries`, which carries a stale entry across a changed versions file.
