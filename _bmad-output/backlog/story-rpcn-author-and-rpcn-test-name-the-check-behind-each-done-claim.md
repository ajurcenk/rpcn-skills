---
id: 27
type: story
title: "rpcn-author and rpcn-test name the check behind each done claim"
parent: none
covers: []
after: []
assignee: ""
refined: false
hitl: false
risk: medium
---

# rpcn-author and rpcn-test name the check behind each done claim

## Description

rpcn-author and rpcn-test already end with a status block (`checks.lint`, `checks.tests`), and rpcn-test writes `Not run: …` for a check it skipped. Neither skill has one rule tying a "works", "fixed" or "ready" claim to the check that backs it. So a reply can put "lints clean" beside a claim about what the pipeline does, which lint can't show. This story writes that rule once for both skills. Every such claim names the `rpcn_check` result from this run that backs it, and says what that check doesn't cover. For rpcn-author: lint clean on the binary's version, and behaviour not tested, so run rpcn-test. For rpcn-test: a failure counts as fixed only when the check that failed now passes, not because its change was applied. The rule is in the spirit of Superpowers' `verification-before-completion` skill, sized to these two skills.

Verify: scenarios assert both sides.
- An rpcn-author reply doesn't claim the pipeline's behaviour from lint alone.
- An rpcn-test fix-check run reports a failure as fixed only after the same check passes.

Then a smoke run passes the existing scenarios that exercise these replies (`rpcn-author__apply_report`, `rpcn-author__change_apply`, `rpcn-test__fix_own_tests`, the chain scenarios), and an eval record passes, with the validator's size caps holding.

## References

- book — https://learning.oreilly.com/library/view/agent-skills/0642572327590/ch07.html, Agent Skills (Lucas Soares), chapter 7, "Before the Agent Says 'Fixed'"
- architecture — `_bmad-output/initiative-rpcn-skills/architecture-rpcn-skills/architecture-rpcn-skills.md`, AD-8

## Notes

- Source: chapter 7 of the book above, checked against rpcn-author and rpcn-test on 2026-12-24.
- Open question: where the rule lives. It could be a shared reference copied into both skills (AD-2), or a line in each skill's own references. Both SKILL.md files are near the size cap, so the rule goes in references.
- Open question: does the status block carry it? For example, a `checks` value of `"pass"` only for a check run after the last edit. That would change AD-8's block, so it needs Winston.
- Open question: keep it proportionate. A change that touches no pipeline, such as rpcn-test rewriting only its own test cases, may need a lighter claim. Settle which replies the rule covers when this is refined.
- It changes rpcn-author and rpcn-test, and a shared reference would change every skill that carries it, so the eval record's scope follows.
