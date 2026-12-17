---
max_turns: 2
allowed_tools: [Skill]
tags: [trigger, negative]
---

Design a Redpanda Connect pipeline that reads orders from the Redpanda topic `orders`, drops repeated order IDs and writes the rest to `orders_clean`.
