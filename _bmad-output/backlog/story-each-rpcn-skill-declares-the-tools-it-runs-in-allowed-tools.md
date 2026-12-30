---
id: 24
type: story
title: "Each rpcn skill declares the tools it runs in allowed-tools"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
---

# Each rpcn skill declares the tools it runs in allowed-tools

## Description

No rpcn skill has an `allowed-tools` field in its SKILL.md frontmatter. Each skill's tool limits are written only in three places: its SKILL.md text ("one `uv run …/rpcn_check.py` command per Bash call", "no WebFetch"), each eval scenario's `allowed_tools`, and the VS Code extension's own rules. So a plain Claude Code user is asked to approve every `rpcn_check` call, 10–20 in one rpcn-design run, and the few calls that really need a look get lost among them. In Claude Code, a tool listed in `allowed-tools` runs without a prompt while the skill is active. A tool that isn't listed falls back to the user's own permissions: the field is an allow list for running without prompts, not a deny list. This story gives each skill the list of tools it runs, and keeps the written limits for hosts that ignore the field.

Proposed lists:
- **rpcn-explain:** the offline `rpcn_check` calls, plus Read, Glob and Grep. It writes no file.
- **rpcn-design:** the same, plus Write and Edit of `*.design.md`.
- **rpcn-author:** the same, plus:
  - Write of `*.yaml`, `*.yml`, `*.blobl` and `.env.example`;
  - Edit of the design note.
- **rpcn-test:** the same, plus Write of `*.test-report.md`, `*_benthos_test.yaml` and `*.samples.json`.

Verify:
1. The validator passes on all four skills, size caps included.
2. One eval scenario per skill runs with its own `allowed_tools` cut to `Skill` and `Read`, and passes, which shows the skill's field alone lets its `rpcn_check` calls run.
3. A smoke run passes each skill's existing scenarios, and then an eval record passes.

## References

- book — https://learning.oreilly.com/library/view/agent-skills/0642572327590/ch03.html, Agent Skills (Lucas Soares), chapter 3, "Custom Tool Fences for Reliability"
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-4 and AD-9

## Notes

- Source: chapter 3 of the book above, checked against the rpcn skills on 2026-12-24.
- Open question: room under the size cap. The validator counts the whole SKILL.md, frontmatter included, at about 4,803 characters (`tools/validate_skills.py`, the size check; `allowed-tools` is already a known frontmatter key). rpcn-design is at the cap, so its new line needs the same room cut from its text.
- Open question: does the list cover `rpcn_check source`? It reaches the network, and the VS Code extension asks before it runs (its story 84). Recommended: list only the offline subcommands, so `source` still asks.
- Open question: the Bash pattern. The skills run the script by its absolute path (`uv run <skill dir>/scripts/rpcn_check.py <subcommand> …`), so the pattern must match that form in Claude Code's permission syntax. Verify 2 proves it.
- Open question: hosts that ignore the field. The written limits in each SKILL.md stay, and the eval scenarios keep their own `allowed_tools` (`../rpcn-test-skills/run_scenarios.py` passes them as `claude --allowedTools`).
- Open question: does AD-9 (skill shape) or AD-4 (the check-script interface) need a line naming the field? Ask Winston when this is refined.
- It changes all four skills' SKILL.md frontmatter, so its eval record runs every scenario, not a scoped one.
- Open question: a "What these skills touch" section in the README, giving, for each skill, the files it reads and writes, the one network call (`rpcn_check source`, to `raw.githubusercontent.com` only) and what it never does. It is the list the book's chapter 7 ("Safety Concerns") tells anyone installing a skill from someone else to check, and it sits naturally beside `allowed-tools`. In this story, or its own? Added 2026-12-24.
- Open question: a validator warning when a reference tells the model to read another reference, a second routing level that the book's chapter 7 ("Keep Disclosure Depth to One Level") advises against. Today: rpcn-test's `report-writing.md` routes to `test-report-format.md` and `handoff-header.md`; rpcn-design's `note-writing.md` routes to `design-format.md`. In this story only if it is small, else its own. Added 2026-12-24.
