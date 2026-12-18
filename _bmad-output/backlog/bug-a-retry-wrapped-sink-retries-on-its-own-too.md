---
id: 15
type: bug
title: "A retry-wrapped sink retries on its own too"
parent: none
covers: []
after: []
assignee: ""
refined: true
hitl: false
risk: medium
severity: P2
---

# A retry-wrapped sink retries on its own too

## Description

When a design note asks for "retry N times, then the DLQ", rpcn-design's retry pattern (`skills/rpcn-design/references/patterns.md` §3) wraps the sink in a `retry` output with `max_retries: <N>`, inside the `fallback`. rpcn-author builds that (`skills/rpcn-author/references/design-note.md`, Error handling). Neither file says that the wrapped sink may have its own retry field with a default above 0.

`http_client`'s `retries` defaults to 3 on 4.100.0 and 4.123.0 (`fields outputs http_client`). So each of the `retry` output's 1 + N attempts retries another 3 times: up to 16 tries before the DLQ for N = 3, against the note's 4.

## Reproduction

Environment: rpcn-skills at `435c664`, Redpanda Connect 4.123.0. Eval record 2026-12-18 (`evals/results/2026-12-18-f3f7b6d72ea9.failed-172142.json`, gitignored), scenario `rpcn-design__chain_dlq_retry`, run 1:
1. rpcn-design writes a note: "retry a failed post 3 times, then `orders.dlq`".
2. rpcn-author builds `retry` (`max_retries: 3`) around `http_client`, which keeps its default `retries: 3`, inside a `fallback` to `orders.dlq`.
3. rpcn-test's Design check reports a mismatch under Error handling: "one order can be attempted up to 16 times (15 retries) before the DLQ, not 3 retries".

**Actual:** 1 mismatch; the scenario fails 1/2.
**Expected:** 0 mismatches. The note's count is the only retry count.

Run 2 passed: Author doesn't build the nested form every time, so the failure is intermittent.

## Requirements

1. **The note names the inner field when the sink has one**
   **Given** a request for "retry N times" whose sink has its own retry field with a default above 0, per `fields` (such as `http_client`'s `retries`)
   **When** rpcn-design writes Error handling and Components
   **Then** the note says the sink's own field is `0`, so `max_retries: <N>` is the only count

2. **Author builds it so**
   **Given** a ready note whose Error handling retries a sink through a `retry` output
   **When** rpcn-author builds it
   **Then** the wrapped sink's own retry field is `0` whenever `fields` shows one with a default above 0

3. **The fact is binary-backed**
   **Given** both pins
   **When** the rpcn_check tests run
   **Then** a real-binary test proves `http_client`'s `retries` defaults to 3, and a `SOURCES.md` row cites it

Verify:
- `rpcn-design__chain_dlq_retry` passes 4/4 in a smoke run.
- The shared eval record passes.

## Constraints

- SKILL.md files stay unchanged: rpcn-design has 18 characters of room and rpcn-author 22. The directions live in references.
- Agent sessions run on the newest pin, and checks run on both pins.

## References

- evidence — `rpcn-test-skills/runs/20261218-170103/rpcn-design__chain_dlq_retry/run-1/post/order_send.test-report.md`, Design check
- skill — `skills/rpcn-design/references/patterns.md` §3, `skills/rpcn-author/references/design-note.md` (Error handling)

## Notes

- Decision (2026-12-18, user): opened and built now, before batch B is pushed. Its record is shared with batch B (stories 9.2 and 9.3).
