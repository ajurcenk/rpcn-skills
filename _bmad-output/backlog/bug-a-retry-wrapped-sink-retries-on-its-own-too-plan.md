---
title: 'A retry-wrapped sink retries on its own too'
type: 'bugfix'
ticket: '15'
created: '2026-12-18'
status: 'built'
baseline_revision: '435c664a925de64d0a461fa0250f8fbf93caf5e2'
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

**Problem:** The retry pattern wraps a sink in a `retry` output (`max_retries: <N>`), but the sink keeps its own retry default. `http_client`'s `retries` is 3 on both pins, so a note asking for "retry 3 times" can get up to 16 tries before the DLQ. rpcn-test's Design check reports it as a mismatch, and `rpcn-design__chain_dlq_retry` failed 1/2 in the 2026-12-18 record.

**Approach:**
- rpcn-design's pattern 3 says that when `fields` shows the wrapped sink has its own retry field with a default above 0, the note sets that field to `0`, so `max_retries` is the only count.
- rpcn-author's Error handling builds the same rule.
- A real-binary test proves the `http_client` default on both pins, with a `SOURCES.md` row.
- SKILL.md files stay unchanged.

</frozen-after-approval>

## Implementation Notes

- Oneshot route: about 40 lines across two references, one test and one `SOURCES.md` row.
- Measured on both pins with a local server that always answers 500: `retry` with `max_retries: 1` around `http_client` makes 8 posts with the default `retries` and 2 with `retries: 0`.

## Review Triage Log

**Pass 1 (quick lens), 2026-12-18:** 5 findings: medium 3, low 2. All 5 are patched; none is deferred or rejected.

- medium, patched: the new bullet stated behaviour beyond pattern 3's Basis, and contradicted the header's "state no behaviour beyond an entry's Basis" example. The Basis now cites the new row, and the header's example is dropped.
- medium, patched: the row claimed the attempts multiply, but the test proved only the default. The test is now `test_pattern_retry_counts_a_sinks_own_retries`, which counts the posts: 8 with the default, 2 with `retries: 0`, on both pins.
- medium, patched: the rule was a fifth, ad-hoc key, and neither Note nor Components carried it (criterion 1). It now lives in Note (Error handling) and in the Components row, with an example.
- medium, patched: Author's "whenever" overrode a note that sets the field on purpose. The rule now applies only when the note leaves the field unset; a value the note gives is built as it is.
- low, patched: the SOURCES Notes column now uses the table's standard "A behaviour fact in our own words; no text copied".
