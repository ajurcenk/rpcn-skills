---
max_turns: 2
allowed_tools: [Skill]
tags: [trigger, negative]
---

Write me a Redpanda Connect pipeline YAML that reads from the Redpanda topic `orders` and drops repeated `order_id` values with a `dedupe` on a `memory` cache.
