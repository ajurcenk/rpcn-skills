- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-validation-foundation/tickets/story-tracer-rpcn-test-installs-both-ways-and-reports-the-binary-plan.md`
  summary: Check whether `rpk connect --version` auto-downloads Redpanda Connect when the plugin is missing, which would make rpcn_check's read-only probe time out or install a plugin as a side effect.
  evidence: Unverified (maybe-false, medium if true). The unit tests use a fake rpk that always fails. Settle it by running `rpk connect --version` on a machine where `rpk connect uninstall` has been run; if it downloads, skip the rpk probe when the plugin is absent (for example by checking rpk's plugin directory first).
  resolved: 2026-11-03, story 1.12. With no Connect plugin, rpk v26.2.2 prints its help text and exits 0, with no download. rpcn_check exits 2 with the install hint, which a unit test pins.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-validation-foundation/tickets/story-tracer-rpcn-test-installs-both-ways-and-reports-the-binary-plan.md`
  summary: Verify the Claude Code marketplace install (`claude plugin marketplace add ajurcenk/rpcn-skills`, then `claude plugin install rpcn-skills@rpcn-skills`) offers rpcn-test and that it triggers on "check my Redpanda Connect binary".
  evidence: Skipped by the user on 2026-10-23. Already shown: `claude plugin validate` passes, a `--plugin-dir` run triggered the skill, and `npx skills add ajurcenk/rpcn-skills --list` from GitHub lists only rpcn-test. Must pass before epic 1 closes, because epic 1's R1 covers both channels.
  resolved: 2026-11-03 — closed as out of scope, not run. The user dropped the marketplace channel; R13 and epic 1's R1 now require only `npx skills`.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-validation-foundation/tickets/story-trigger-evals-and-the-accuracy-gate-for-rpcn-test-plan.md`
  summary: AD-11's deprecated-component scan (epic 4) must not flag the plain phrase "Kafka Connect" in the trigger negative `evals/rpcn-test__miss_kafka_connect/prompt.md`, or that case must be exempt.
  evidence: AD-11 names `kafka` as a deprecated example and scans eval prompts. The negative case is required by story 1.7's frozen intent.
  resolved: 2026-12-07 — closed by story 4.2: `uv run tools/validate_skills.py` passes on the real `evals/rpcn-test__miss_kafka_connect` and `evals/rpcn-author__miss_kafka_connect` prompts, and `tools/tests/test_validate_skills.py` (`test_prose_passes`) keeps the plain phrase "Kafka Connect" in a prompt passing. Recorded by story 4.9.
- source_plan: `_bmad-output/backlog/bug-rpcn-test-report-never-ready-for-a-pipeline-in-a-subfolder-plan.md`
  summary: Make the subfolder scenarios fail on the old rpcn-test, by checking that no Bash call uses `cd` and that the report's `inputs[].file` has no directory part.
  evidence: The scenario passed against the old skill (`rpcn-test-skills/runs/20261103-151201`) because the agent ran `cd pipes`. The defect depends on whether the agent cds, and the runner has no check type for either condition. That needs a runner change plus tests in rpcn-test-skills.

- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-tracer-rpcn-author-writes-a-pipeline-that-lints-clean-plan.md`
  summary: No scenario covers rpcn-author's "unknown component" matrix row (`fields` exits 1 with close matches, so the agent picks a reported one or records an open question).
  evidence: The story 2.4 matrix audit found the row untested. A made-up component is hard to assert reliably (which match it picks, or the open_questions content), so the user chose to defer it (2026-11-06).
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-tracer-rpcn-author-writes-a-pipeline-that-lints-clean-plan.md`
  summary: No scenario covers rpcn-author's "lint won't clean after 3 revisions" matrix row (headless ends blocked, with the first error as the reason).
  evidence: The story 2.4 matrix audit found the row untested. A lint failure the agent can't fix is hard to force deterministically. Story 2.11 (diagnosis) is the natural home for it. The user chose to defer it (2026-11-06).
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-tracer-rpcn-author-writes-a-pipeline-that-lints-clean-plan.md`
  summary: The AD-11 deprecated-scan exemption for "Kafka Connect" must also cover `evals/rpcn-author__miss_kafka_connect/prompt.md`, not only the rpcn-test negative.
  evidence: The existing deferred AD-11 entry names only `evals/rpcn-test__miss_kafka_connect/prompt.md`. Story 2.4 added a second prompt with the same phrase ("Write a Kafka Connect connector config …").
  resolved: 2026-12-07 — closed by story 4.2: `uv run tools/validate_skills.py` passes on the real `evals/rpcn-test__miss_kafka_connect` and `evals/rpcn-author__miss_kafka_connect` prompts, and `tools/tests/test_validate_skills.py` (`test_prose_passes`) keeps the plain phrase "Kafka Connect" in a prompt passing. Recorded by story 4.9.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-author-applies-a-test-report-s-proposed-changes-plan.md`
  summary: No scenario covers rpcn-author's "verdict pass, Proposed changes None." matrix row (nothing to apply, files unchanged, complete).
  evidence: The story 2.5 matrix audit found the row untested. The user chose to cover only the draft report and the Test-owned diff, to keep the eval cost down (2026-11-09).
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-author-applies-a-test-report-s-proposed-changes-plan.md`
  summary: No scenario covers rpcn-author's "hunk doesn't match" matrix row (the item isn't applied and goes in open_questions, the others are applied, complete).
  evidence: The story 2.5 matrix audit found the row untested. The runner has no "file does not contain" check or open_questions content check to assert it, so the user chose to defer it (2026-11-09).
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-author-applies-a-test-report-s-proposed-changes-plan.md`
  summary: No scenario covers rpcn-author's "lint still fails after applying a report" matrix row (Step 6's 3 revisions, then blocked).
  evidence: The story 2.5 matrix audit found the row untested. It is the same Step 6 path as story 2.4's deferred "lint won't clean" row, and is as hard to force. The user chose to defer it (2026-11-09).
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-author-builds-from-a-design-note-and-records-deviations-plan.md`
  summary: Scenario for a ready design note that names a component the binary doesn't list (Author must stop `blocked`, unlisted component).
  evidence: Story 2.6 matrix audit (2026-11-09). The user chose to defer it, because a deterministic fixture needs a component that is absent on every tested binary, and the block rule predates this story.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-author-builds-from-a-design-note-and-records-deviations-plan.md`
  summary: The 2.6 scenarios don't check the design-note rows' status and reply parts: the edited note in `artifacts` (deviation), the not-ready line in `open_questions` and the reply (not_ready, draft), or that the deviation pipeline really dropped `orders.dlq`.
  evidence: Story 2.6 quick review (2026-11-09). The runner's `[status]` check uses exact equality, and it has no "does not contain" or `open_questions` content check. That limitation predates this story (see the 2.5 hunk-mismatch deferral). It needs a new runner capability.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-bloblang-mappings-come-with-samples-and-test-runs-them-plan.md`
  summary: No scenario asserts that rpcn-author keeps a mapping of 3 lines or fewer inline (no `.blobl` written).
  evidence: Story 2.7 matrix audit (2026-11-10). The runner has no "file does not exist" check. The existing write scenarios pass but don't assert it. The user chose to defer it.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-bloblang-mappings-come-with-samples-and-test-runs-them-plan.md`
  summary: No scenario covers rpcn-test with a `.blobl` that doesn't parse (one `fail` row with the parse error, verdict `fail`, not `blocked`).
  evidence: Story 2.7 matrix audit (2026-11-10). Only `rpcn_check` unit tests cover the exit-1 parse error. The user chose to defer the skill-level scenario to keep the eval cost down.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-bloblang-mappings-come-with-samples-and-test-runs-them-plan.md`
  summary: `rpcn-test__samples_written` proves the written samples file is valid only through the skill's own status block and substring checks. Add a runner check that validates a samples file left behind, for example by running `rpcn_check blobl --samples`.
  evidence: Story 2.7 quick review (2026-11-10). The runner has no samples-file check. That limitation predates this story, like the 2.6 status/reply assertion deferral. Adding one needs a new `expect.toml` key.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-bloblang-mappings-come-with-samples-and-test-runs-them-plan.md`
  summary: rpcn-author's `.blobl` rule doesn't say what wins when the user asks for one mapping processor that also needs `now()` or `uuid_v4()`. Today Author keeps the whole mapping inline, so it gets no samples.
  evidence: Story 2.7 second full eval (2026-11-10). `write_blobl` run 1 kept a 5-line mapping with `now()` inline because the prompt asked for "one mapping processor". The scenario prompt was changed. The rule itself needs a decision (split anyway, or keep inline and say so).
- source_plan: none
  summary: Speed up `run_evals.py`. Run `run_scenarios.py` scenarios in parallel (about 4 workers; each run already has its own folder), and run the trigger gate alongside the scenarios. A full eval would drop from about 55 to 15-20 minutes at the same cost and the same 3-run bar.
  evidence: Story 2.7 (2026-11-10). Three full evals at about 50 minutes each. The suite grew from 5 scenarios (2.2) to 20 (2.7) and runs strictly one session at a time. Re-running only failed scenarios would need an AD-13/AD-14 change and is not part of this item.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-test-dry-runs-a-pipeline-with-bounded-input-plan.md`
  summary: No scenario covers rpcn-test's dry run when the pipeline hangs (Dry run `failed`, "timed out", with the outputs so far, not `blocked`).
  evidence: Story 2.8 matrix audit (2026-11-11). Only the `rpcn_check` unit tests cover `run`'s timeout exit 2. A fixture that hangs deterministically on both binaries without an outside service is hard to build. The user chose to defer it.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-test-writes-and-runs-rpk-connect-test-cases-plan.md`
  summary: Add an rpcn-test scenario for unit tests with unclear intent (`Not run: intent unclear.`, a question in `open_questions`, no `_benthos_test.yaml` written).
  evidence: Story 2.9 matrix audit (2026-11-11). Only `unit-tests.md` §1 states the row; no scenario checks it. The runner has no check that a file is absent. The user chose to defer it to keep the eval cost down.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-test-writes-and-runs-rpk-connect-test-cases-plan.md`
  summary: Add an rpcn-test scenario where the unit-test target fails to start (`Failed to execute test target`), reported as one `fail` row with every case counted as failed, not `blocked`.
  evidence: Story 2.9 matrix audit (2026-11-11). Only `rpcn_check`'s parser unit tests cover the init failure. The user chose to defer the skill-level scenario.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-test-checks-the-pipeline-against-the-design-note-plan.md`
  summary: Add an rpcn-test scenario for a design note that isn't ready (a `[blocking]` open decision): `Not run: design note not ready (<reason>).`, a line in `open_questions`, and the note left out of `inputs`.
  evidence: Story 2.10 matrix audit (2026-11-12). Only `design-check.md` §1 states the row. It reuses the `hash --check` and readiness-list branch that rpcn-author's `design_not_ready` covers. The user chose to defer it.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-benchmark-author-and-test-against-the-other-skill-sets-plan.md`
  summary: The judge's redaction leaves `[tool]` placeholders that only `ours` replies show, and the judge marked `ours` down partly for them.
  evidence: Unverified, medium. 2.12 smoke run `T/runs/20261113-115848`: the judge ranked ours last on compare_diagnose and compare_lint, and its notes mention the placeholders. To settle it, rejudge with neutral substitutions (such as "the checker") and compare the ranks.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-benchmark-author-and-test-against-the-other-skill-sets-plan.md`
  summary: On compare_write the judge returned the same malformed JSON twice (a stray `}` closing `notes` early), so cost alone decided the winner.
  evidence: Unverified, medium. 2.12 smoke run `T/runs/20261113-115848`. The retry tests pin this exact reply as their invalid case. To settle it, decide whether `parse_judge` may repair it, or have the retry ask for valid JSON again, then rejudge.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-rpcn-test-replies-say-only-what-the-user-needs-at-lower-cost-plan.md`
  summary: rpcn-test still sometimes lists its `references/` folder despite the SKILL.md rule. Only `lint_broken` and `dry_run_pass` check it (`bash_lacks`).
  evidence: The 2.16 smoke run `T/runs/20261120-154109` shows `samples_bug` running one `ls …/rpcn-test/references/`. To settle it, add `bash_lacks = ["rpcn-test/references"]` to every rpcn-test scenario and watch 18's 3-run record for failures. If it fails, find which reference the listing was looking for and name it in SKILL.md.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-rpcn-test-replies-say-only-what-the-user-needs-at-lower-cost-plan.md`
  summary: The `dry_run_error` turn saving is thin: 27.5 against 28 on runs that write unit tests, and one run equals 28.
  evidence: 2.16 smoke run `T/runs/20261120-153819`. Story 18's 3-run eval will show whether it holds.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-re-benchmark-author-and-test-after-the-improvements-plan.md`
  summary: In `compare_diagnose`, the blind judge ranks `ours` last without writing a note on it, in both 2.12 and 2.18, so that loss has no judge evidence.
  evidence: Unverified, medium. `T/runs/20261120-171018/results.json`: the judge's `notes` cover three of the four labels. To settle it, rejudge and look at the raw reply and the prompt for `ours`' label, for example whether its reply is cut short or redacted to near-empty.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-author-and-test/tickets/story-refactor-sweep-plan.md`
  summary: Resolution record for epic 2's deferred items, written at epic closure (2026-11-20). The earlier entries are left as written.
  evidence: |
    Closed without code: #3 (in epic-release-sync's Notes), #17 and #18 (fixed by 2.14), #20 (confirmed by 2.18).
    Done in story 2.13: #8, #9, #11, #19.
    Moved to the backlog (`_bmad-output/backlog/`): story 2 (#1, 2, 4, 5, 6, 7, 10, 13, 14, 15, 16), story 3 (#12), story 4 (#21), and story 5 (2.15's catch-in-processors scoring gap).
    Numbering is the epic-author-and-test entries in file order, as in the 2.13 plan.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-design/tickets/story-design-asks-what-only-the-user-can-decide-plan.md`
  summary: Cover an interactive Design run where the user answers round 1 ("go ahead", or skipping an ask) with a real second turn, which needs multi-turn sessions (`--resume`) in T's scenario runner.
  evidence: Story 3.3's "go ahead" and "ordering/key left open" rows are checked only with the answer carried in the first prompt; `claude -p` ends at the first reply and `[[step]]` sessions share no conversation.
- source_plan: `_bmad-output/initiative-rpcn-skills/tickets/epic-design/tickets/story-headless-design-writes-a-draft-note-with-its-open-decisions-plan.md`
  summary: rpcn-design sometimes says the DLQ copy carries `fallback_error` when the request didn't ask to keep the error, and rpcn-author has no rule to write that metadata to the DLQ record. Then rpcn-test's Design check reports a mismatch, and `rpcn-design__chain_tracer` fails.
  evidence: `T/runs/20261121-205428` chain_tracer failed on `deviation-recorded, 0 mismatch`: the Error handling row was a mismatch (no `metadata.include_patterns` on the DLQ `redpanda` output). It is 1 failure in about 10 tracer runs, and re-runs passed 2/2 (`T/runs/20261121-210958`). The note text is the same as in passing runs, and `patterns.md` pattern 1 says to name `fallback_error` only when the request wants the error kept. This dates from story 3.2.
