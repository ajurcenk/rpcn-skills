# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Unit tests for tools/validate_skills.py, run against temporary repo trees.

Run: uv run tools/tests/test_validate_skills.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "validate_skills.py"
REPO_ROOT = SCRIPT.parent.parent

CLASH_LIST = """\
# test clash list
redpanda-connect
rpcn:search
component_search
connect
"""

RETIRED = """\
[[retired]]
name = "rpcn-old"
replaced_by = "rpcn-test"
version = "0.1.0"
"""

# A small index in the shape tools/gen_refs.py writes (story 4.1).
COMPONENTS = {
    "schema": 1,
    "generated_by": "tools/gen_refs.py",
    "pin": "4.120.0",
    "floor": "4.100.0",
    "components": {
        "inputs": {"kafka": "deprecated", "kafka_franz": "deprecated",
                   "pg_stream": "deprecated", "kafka_franz_extra": "stable",
                   "redpanda": "stable", "generate": "stable", "jira": "stable"},
        "outputs": {"kafka": "deprecated", "sql": "deprecated", "redpanda": "stable"},
        # Split by category, as in the real index (ticket 10): `sql` is a
        # stable cache, `jira` a stable input.
        "processors": {"sql": "deprecated", "mapping": "stable", "jira": "deprecated"},
        "caches": {"sql": "stable"}, "rate-limits": {}, "buffers": {}, "metrics": {},
        "tracers": {}, "scanners": {},
        "bloblang-functions": {"meta": "deprecated", "count": "deprecated"},
        "bloblang-methods": {"parse_timestamp": "deprecated"},
    },
    "removed_since_floor": {
        "inputs": ["old_gone"], "outputs": ["old_out"], "processors": [],
        "bloblang-functions": ["gone_fn"],
    },
}

PLUGIN_JSON = {"name": "rpcn-skills", "version": "0.1.0"}
RPCN_CHECK_STUB = (
    'PLUGIN_VERSION = "0.1.0"\n'
    'REFS_VERSION: str | None = "4.120.0"  # the newest pin, written by tools/gen_refs.py\n'
    'MIN_VERSION_STR = "4.100.0"\n'
)
METADATA = 'metadata:\n  plugin-version: "0.1.0"\n  rpcn-refs-version: "4.120.0"\n'

DESCRIPTION = (
    'Checks pipelines. Use when the user says "lint my pipeline" or "test it". '
    "Not for writing pipelines."
)

FAILURE_MODES = """\
# Failure modes

Known pitfalls this skill watches for.

## A pitfall

- **Symptom:** a value comes out wrong.
- **Cause:** the component reads the old message.
- **Fix:** read the new one.
- **Source:** https://github.com/redpanda-data/connect/issues/2293
- **Fixed in:** open
"""

# Every skill's failure-modes.md is copied from tools/shared/failure-modes/ (AD-11).
SHARED_TXT = "failure-modes/test.md references/failure-modes.md\n"

BODY = """\
# {name}

## Step 1: Lint

Read `references/guide.md`, then run:

```bash
uv run ${{CLAUDE_SKILL_DIR}}/scripts/tool.py lint
```

## Next

- Errors found: re-run {name}; see `references/failure-modes.md`.
"""


def run_validate(root: Path) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root)],
        capture_output=True, text=True, timeout=60,
    )
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"stdout is not JSON: {proc.stdout!r} {proc.stderr!r}") from exc
    return proc.returncode, out


def yaml_quote(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


class TreeCase(unittest.TestCase):
    """A temporary repo with a clash list, retired.toml and one valid skill."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "tools").mkdir()
        (self.root / "tools" / "clash-list.txt").write_text(CLASH_LIST)
        (self.root / "retired.toml").write_text(RETIRED)
        (self.root / "tools" / "shared" / "generated").mkdir(parents=True)
        self.components_path.write_text(json.dumps(COMPONENTS))
        (self.root / ".claude-plugin").mkdir()
        self.plugin_json.write_text(json.dumps(PLUGIN_JSON))
        (self.root / "tools" / "shared" / "rpcn_check").mkdir()
        self.rpcn_check.write_text(RPCN_CHECK_STUB)
        (self.root / "skills").mkdir()
        self.skill = self.make_skill("rpcn-test")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    @property
    def components_path(self) -> Path:
        return self.root / "tools" / "shared" / "generated" / "components.json"

    @property
    def plugin_json(self) -> Path:
        return self.root / ".claude-plugin" / "plugin.json"

    @property
    def rpcn_check(self) -> Path:
        return self.root / "tools" / "shared" / "rpcn_check" / "rpcn_check.py"

    def make_skill(
        self, folder: str, *, name: str | None = None, description: str = DESCRIPTION,
        body: str | None = None, extra_frontmatter: str = "",
    ) -> Path:
        skill = self.root / "skills" / folder
        (skill / "references").mkdir(parents=True)
        (skill / "scripts").mkdir()
        (skill / "references" / "guide.md").write_text("# guide\n")
        (skill / "references" / "failure-modes.md").write_text(FAILURE_MODES)
        (skill / "shared.txt").write_text(SHARED_TXT)
        (skill / "scripts" / "tool.py").write_text("print('hi')\n")
        self.write_skill_md(
            skill, name=folder if name is None else name, description=description,
            body=body, extra_frontmatter=extra_frontmatter,
        )
        return skill

    def write_skill_md(
        self, skill: Path, *, name: str, description: str = DESCRIPTION,
        body: str | None = None, extra_frontmatter: str = "", metadata: str = METADATA,
    ) -> None:
        text = (
            "---\n"
            f"name: {name}\n"
            f"description: {yaml_quote(description)}\n"
            "license: Apache-2.0\n"
            f"{metadata}"
            f"{extra_frontmatter}"
            "---\n\n"
            + (BODY.format(name=name) if body is None else body)
        )
        (skill / "SKILL.md").write_text(text)

    def validate(self) -> tuple[int, dict]:
        return run_validate(self.root)

    def report(self, out: dict, skill: str) -> dict:
        for entry in out["skills"]:
            if entry["skill"] == skill:
                return entry
        raise AssertionError(f"no report for {skill!r}: {out}")

    def assert_rule_error(self, skill: str, rule: str, *, fragment: str | None = None) -> dict:
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        self.assertFalse(out["ok"])
        rep = self.report(out, skill)
        hits = [e for e in rep["errors"] if e["rule"] == rule]
        self.assertTrue(hits, f"no {rule!r} error for {skill}: {rep}")
        if fragment is not None:
            self.assertTrue(
                any(fragment in e["message"] for e in hits),
                f"no {rule!r} message containing {fragment!r}: {hits}",
            )
        return rep


class CleanTree(TreeCase):
    def test_valid_skill_passes_with_no_warnings(self) -> None:
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertEqual(
            out, {"ok": True, "skills": [{"skill": "rpcn-test", "errors": [], "warnings": []}],
                  "evals": [], "repo": [], "errors": []},
        )

    def test_shared_txt_is_neither_error_nor_warning(self) -> None:
        (self.skill / "shared.txt").write_text("rpcn_check/rpcn_check.py scripts/tool.py\n" + SHARED_TXT)
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        rep = self.report(out, "rpcn-test")
        self.assertEqual((rep["errors"], rep["warnings"]), ([], []))


class NameRule(TreeCase):
    def test_frontmatter_name_differs_from_folder(self) -> None:
        self.write_skill_md(self.skill, name="rpcn-other")
        self.assert_rule_error("rpcn-test", "name", fragment="does not match folder")

    def test_missing_prefix(self) -> None:
        self.make_skill("tester")
        self.assert_rule_error("tester", "name", fragment="does not start with")

    def test_upper_case(self) -> None:
        self.make_skill("rpcn-Tester")
        self.assert_rule_error("rpcn-Tester", "name", fragment="upper-case")

    def test_longer_than_64(self) -> None:
        long = "rpcn-" + "a" * 60
        self.make_skill(long)
        self.assert_rule_error(long, "name", fragment="over 64")

    def test_bad_characters(self) -> None:
        self.make_skill("rpcn-te--st")
        self.assert_rule_error("rpcn-te--st", "name")


class ClashRule(TreeCase):
    def test_full_name_matches_command(self) -> None:
        self.make_skill("rpcn-search")
        self.assert_rule_error("rpcn-search", "clash", fragment="rpcn-search")

    def test_part_after_prefix_matches(self) -> None:
        self.make_skill("rpcn-connect")
        self.assert_rule_error("rpcn-connect", "clash", fragment="'connect'")

    def test_underscore_normalized(self) -> None:
        self.make_skill("rpcn-component-search")
        self.assert_rule_error("rpcn-component-search", "clash")


class RetiredRule(TreeCase):
    def test_retired_name(self) -> None:
        self.make_skill("rpcn-old")
        self.assert_rule_error("rpcn-old", "retired")


class FrontmatterRule(TreeCase):
    def test_missing_name(self) -> None:
        (self.skill / "SKILL.md").write_text(
            f"---\ndescription: {yaml_quote(DESCRIPTION)}\n---\n\n" + BODY.format(name="rpcn-test")
        )
        self.assert_rule_error("rpcn-test", "frontmatter", fragment="'name'")

    def test_missing_description(self) -> None:
        (self.skill / "SKILL.md").write_text(
            "---\nname: rpcn-test\n---\n\n" + BODY.format(name="rpcn-test")
        )
        self.assert_rule_error("rpcn-test", "frontmatter", fragment="'description'")

    def test_key_outside_spec(self) -> None:
        self.write_skill_md(self.skill, name="rpcn-test", extra_frontmatter="author: me\n")
        self.assert_rule_error("rpcn-test", "frontmatter", fragment="author")

    def test_spec_keys_allowed(self) -> None:
        self.write_skill_md(
            self.skill, name="rpcn-test",
            extra_frontmatter='compatibility: "uv"\nallowed-tools: Bash\n',
        )
        code, out = self.validate()
        self.assertEqual(code, 0, out)

    def test_yaml_does_not_parse(self) -> None:
        (self.skill / "SKILL.md").write_text(
            "---\nname: rpcn-test\ndescription: 'unterminated\n  : [\n---\n\n"
            + BODY.format(name="rpcn-test")
        )
        self.assert_rule_error("rpcn-test", "frontmatter", fragment="not valid YAML")

    def test_frontmatter_never_closed(self) -> None:
        (self.skill / "SKILL.md").write_text(
            f"---\nname: rpcn-test\ndescription: {yaml_quote(DESCRIPTION)}\n\n"
            + BODY.format(name="rpcn-test")
        )
        self.assert_rule_error("rpcn-test", "frontmatter", fragment="never closed")

    def test_no_frontmatter(self) -> None:
        (self.skill / "SKILL.md").write_text(BODY.format(name="rpcn-test"))
        self.assert_rule_error("rpcn-test", "frontmatter")


class DescriptionRule(TreeCase):
    def test_too_long(self) -> None:
        self.write_skill_md(self.skill, name="rpcn-test", description=DESCRIPTION + " x" * 520)
        self.assert_rule_error("rpcn-test", "description", fragment="over 1024")

    def test_no_use_when_phrase(self) -> None:
        self.write_skill_md(self.skill, name="rpcn-test", description="Checks pipelines.")
        self.assert_rule_error("rpcn-test", "description", fragment="Use when the user says")

    def test_use_when_without_quoted_phrase(self) -> None:
        self.write_skill_md(
            self.skill, name="rpcn-test",
            description="Checks pipelines. Use when the user says lint my pipeline.",
        )
        self.assert_rule_error("rpcn-test", "description", fragment="Use when the user says")

    def test_use_names_missing_sibling(self) -> None:
        self.write_skill_md(
            self.skill, name="rpcn-test",
            description=DESCRIPTION + " Not for designing — use rpcn-design.",
        )
        self.assert_rule_error("rpcn-test", "description", fragment="rpcn-design")

    def test_use_names_existing_sibling(self) -> None:
        self.make_skill("rpcn-design")
        self.write_skill_md(
            self.skill, name="rpcn-test",
            description=DESCRIPTION + " Not for designing — use rpcn-design.",
        )
        code, out = self.validate()
        self.assertEqual(code, 0, out)


class SizeRule(TreeCase):
    def test_over_budget_is_warning_only(self) -> None:
        body = BODY.format(name="rpcn-test") + "\nfiller " * 800
        self.write_skill_md(self.skill, name="rpcn-test", body=body)
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        rep = self.report(out, "rpcn-test")
        self.assertEqual(rep["errors"], [])
        self.assertEqual([w["rule"] for w in rep["warnings"]], ["size"])


class FileRefsRule(TreeCase):
    def test_missing_reference(self) -> None:
        (self.skill / "references" / "guide.md").unlink()
        self.assert_rule_error("rpcn-test", "file-refs", fragment="references/guide.md")

    def test_missing_script(self) -> None:
        (self.skill / "scripts" / "tool.py").unlink()
        self.assert_rule_error("rpcn-test", "file-refs", fragment="scripts/tool.py")

    def test_nested_reference_named(self) -> None:
        nested = self.skill / "references" / "a"
        nested.mkdir()
        (nested / "b.md").write_text("x\n")
        body = BODY.format(name="rpcn-test") + "\nAlso read `references/a/b.md`.\n"
        self.write_skill_md(self.skill, name="rpcn-test", body=body)
        self.assert_rule_error("rpcn-test", "file-refs", fragment="one level deep")

    def test_nested_reference_folder_unnamed(self) -> None:
        nested = self.skill / "references" / "a"
        nested.mkdir()
        (nested / "b.md").write_text("x\n")
        self.assert_rule_error("rpcn-test", "file-refs", fragment="nested")

    def test_orphan_reference_is_warning_only(self) -> None:
        (self.skill / "references" / "orphan.md").write_text("x\n")
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        rep = self.report(out, "rpcn-test")
        self.assertEqual(rep["errors"], [])
        self.assertEqual(
            rep["warnings"],
            [{"rule": "file-refs", "message": "references/orphan.md is never named in SKILL.md"}],
        )

    def test_patterns_and_sentence_ends_are_ignored(self) -> None:
        body = BODY.format(name="rpcn-test") + (
            "\nGenerated ones are `references/generated-<kind>.json`. "
            "See references/guide.md.\n"
        )
        self.write_skill_md(self.skill, name="rpcn-test", body=body)
        code, out = self.validate()
        self.assertEqual(code, 0, out)


    def test_url_with_scripts_segment_is_ignored(self) -> None:
        body = BODY.format(name="rpcn-test") + (
            "\nSee https://github.com/x/blob/main/scripts/foo.sh.\n"
        )
        self.write_skill_md(self.skill, name="rpcn-test", body=body)
        code, out = self.validate()
        self.assertEqual(code, 0, out)

    def test_longer_path_with_scripts_segment_is_ignored(self) -> None:
        body = BODY.format(name="rpcn-test") + (
            "\nIts source is `tools/shared/rpcn_check/scripts/x.py`.\n"
        )
        self.write_skill_md(self.skill, name="rpcn-test", body=body)
        code, out = self.validate()
        self.assertEqual(code, 0, out)

    def test_link_fragment_is_dropped(self) -> None:
        (self.skill / "references" / "codes.md").write_text("x\n")
        body = BODY.format(name="rpcn-test") + "\nSee [x](references/codes.md#codes).\n"
        self.write_skill_md(self.skill, name="rpcn-test", body=body)
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        rep = self.report(out, "rpcn-test")
        self.assertEqual((rep["errors"], rep["warnings"]), ([], []))


class NextRule(TreeCase):
    def test_no_next_heading(self) -> None:
        body = BODY.format(name="rpcn-test").replace("## Next", "## Then")
        self.write_skill_md(self.skill, name="rpcn-test", body=body)
        self.assert_rule_error("rpcn-test", "next", fragment="no '## Next'")

    def test_step_after_next(self) -> None:
        body = BODY.format(name="rpcn-test") + "\n## Step 2: More\n\nText.\n"
        self.write_skill_md(self.skill, name="rpcn-test", body=body)
        self.assert_rule_error("rpcn-test", "next", fragment="Step 2")

    def test_other_section_after_next_is_fine(self) -> None:
        body = BODY.format(name="rpcn-test") + (
            "\n## Status block (headless only)\n\n```md\n## Step 9: in a fence\n```\n"
        )
        self.write_skill_md(self.skill, name="rpcn-test", body=body)
        code, out = self.validate()
        self.assertEqual(code, 0, out)

    def test_next_only_inside_fence_does_not_count(self) -> None:
        body = BODY.format(name="rpcn-test").replace("## Next", "```\n## Next\n```")
        self.write_skill_md(self.skill, name="rpcn-test", body=body)
        self.assert_rule_error("rpcn-test", "next")


class StrayFilesRule(TreeCase):
    def test_pycache(self) -> None:
        cache = self.skill / "scripts" / "__pycache__"
        cache.mkdir()
        (cache / "tool.cpython-311.pyc").write_bytes(b"\0")
        rep = self.assert_rule_error("rpcn-test", "stray-files", fragment="__pycache__/")
        self.assertEqual(len([e for e in rep["errors"] if e["rule"] == "stray-files"]), 1)

    def test_pyc(self) -> None:
        (self.skill / "scripts" / "tool.pyc").write_bytes(b"\0")
        self.assert_rule_error("rpcn-test", "stray-files", fragment="tool.pyc")

    def test_ds_store(self) -> None:
        (self.skill / ".DS_Store").write_bytes(b"\0")
        self.assert_rule_error("rpcn-test", "stray-files", fragment=".DS_Store")


class Setup(TreeCase):
    def assert_setup_error(self, fragment: str) -> None:
        code, out = self.validate()
        self.assertEqual(code, 2, out)
        self.assertFalse(out["ok"])
        self.assertTrue(any(fragment in e for e in out["errors"]), out)

    def test_clash_list_missing(self) -> None:
        (self.root / "tools" / "clash-list.txt").unlink()
        self.assert_setup_error("clash-list.txt is missing")

    def test_clash_list_malformed(self) -> None:
        (self.root / "tools" / "clash-list.txt").write_text("connect\ntwo names\n")
        self.assert_setup_error("clash-list.txt:2")

    def test_clash_list_empty(self) -> None:
        (self.root / "tools" / "clash-list.txt").write_text("# nothing\n")
        self.assert_setup_error("lists no names")

    def test_retired_missing(self) -> None:
        (self.root / "retired.toml").unlink()
        self.assert_setup_error("retired.toml is missing")

    def test_retired_not_toml(self) -> None:
        (self.root / "retired.toml").write_text("[[retired]\nname = \n")
        self.assert_setup_error("not valid TOML")

    def test_retired_entry_without_name(self) -> None:
        (self.root / "retired.toml").write_text('[[retired]]\nreplaced_by = "rpcn-x"\n')
        self.assert_setup_error("no string 'name'")

    def test_retired_empty_file_is_fine(self) -> None:
        (self.root / "retired.toml").write_text("# none yet\n")
        code, out = self.validate()
        self.assertEqual(code, 0, out)

    def test_component_index_missing(self) -> None:
        self.components_path.unlink()
        self.assert_setup_error("components.json is missing")

    def test_component_index_not_json(self) -> None:
        self.components_path.write_text("{not json")
        self.assert_setup_error("not valid JSON")

    def test_component_index_wrong_shape(self) -> None:
        self.components_path.write_text(json.dumps({"components": [], "floor": "4.100.0",
                                                    "removed_since_floor": {}}))
        self.assert_setup_error("'components' must be an object")

    def test_skills_folder_absent(self) -> None:
        import shutil
        shutil.rmtree(self.root / "skills")
        self.assert_setup_error("no skills folder")


class Deprecated(TreeCase):
    """The `deprecated` rule (epic 4 R2, AD-11): components used as components."""

    def write_ref(self, text: str) -> None:
        (self.skill / "references" / "guide.md").write_text(text)

    def write_prompt(self, case: str, text: str) -> Path:
        path = self.root / "evals" / case / "prompt.md"
        path.parent.mkdir(parents=True)
        path.write_text("---\nmax_turns: 2\n---\n\n" + text)
        return path

    def assert_passes(self) -> None:
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertEqual(out["evals"], [])
        self.assertEqual(self.report(out, "rpcn-test")["errors"], [])

    def test_code_span_in_reference(self) -> None:
        self.write_ref("# guide\n\nRead from `kafka` here.\n")
        rep = self.assert_rule_error(
            "rpcn-test", "deprecated", fragment="references/guide.md:3 uses `kafka`",
        )
        msg = next(e["message"] for e in rep["errors"] if e["rule"] == "deprecated")
        self.assertIn("deprecated (inputs, outputs)", msg)

    def test_fenced_yaml_key(self) -> None:
        self.write_ref("# guide\n\n```yaml\ninput:\n  kafka:\n    topics: [a]\n```\n")
        self.assert_rule_error("rpcn-test", "deprecated", fragment="references/guide.md:5 uses `kafka`")

    def test_fenced_list_item_key(self) -> None:
        self.write_ref("# guide\n\n```yaml\ninputs:\n  - kafka_franz:\n      topics: [a]\n```\n")
        self.assert_rule_error(
            "rpcn-test", "deprecated", fragment="references/guide.md:5 uses `kafka_franz`",
        )

    def test_key_style_span_in_skill_md(self) -> None:
        body = BODY.format(name="rpcn-test").replace("## Next", "Not `pg_stream:`.\n\n## Next")
        self.write_skill_md(self.skill, name="rpcn-test", body=body)
        self.assert_rule_error("rpcn-test", "deprecated", fragment="SKILL.md:")
        self.assert_rule_error("rpcn-test", "deprecated", fragment="`pg_stream`")

    def test_removed_component(self) -> None:
        self.write_ref("# guide\n\nUse `old_gone`.\n")
        self.assert_rule_error(
            "rpcn-test", "deprecated", fragment="removed since 4.100.0 (inputs)",
        )

    def test_prose_passes(self) -> None:
        self.write_ref("# guide\n\nWrite a Kafka Connect config; kafka is fine in a sentence.\n")
        self.write_prompt("rpcn-test__miss_kafka_connect",
                          "Write a Kafka Connect connector config for the JDBC sink.\n")
        self.write_prompt("rpcn-author__miss_kafka_connect",
                          "Set up Kafka Connect to read the orders topic.\n")
        self.assert_passes()

    def test_not_a_component_passes(self) -> None:
        self.write_ref(
            "# guide\n\n`meta error = error()`, `batching.count: <N>`, `kafka_franz_extra`,\n"
            "`redpanda`, `gone_fn` and `parse_timestamp`.\n\n"
            "```yaml\nmeta:\n  count: 3\nkafka_franz_extra:\n  x: 1\n```\n"
        )
        self.assert_passes()

    def test_eval_prompt(self) -> None:
        self.write_prompt("rpcn-test__trigger_x", "Lint my pipeline that reads `kafka`.\n")
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        self.assertFalse(out["ok"])
        self.assertEqual(self.report(out, "rpcn-test")["errors"], [])
        self.assertEqual(len(out["evals"]), 1, out)
        hit = out["evals"][0]
        self.assertEqual(hit["rule"], "deprecated")
        self.assertIn("evals/rpcn-test__trigger_x/prompt.md:5 uses `kafka`", hit["message"])

    def test_nested_fences(self) -> None:
        # A 4-backtick block holds ```json and ```diff blocks. A reader that
        # ignores fence length closes the outer fence at line 4, so it misses
        # the `kafka:` key on line 5 and flags the span on line 6, which is
        # code. The span after the block on line 13 is prose.
        self.write_ref(
            "# guide\n\n"
            "````markdown\n"   # 3
            "```json\n"        # 4
            "kafka:\n"         # 5
            "say `kafka`\n"    # 6
            "```\n"            # 7
            "```diff\n"        # 8
            "+x\n"             # 9
            "```\n"            # 10
            "````\n"           # 11
            "\n"               # 12
            "Then `kafka`.\n"  # 13
        )
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        msgs = [e["message"] for e in self.report(out, "rpcn-test")["errors"]
                if e["rule"] == "deprecated"]
        lines = sorted(int(m.split(":")[1].split()[0]) for m in msgs)
        self.assertEqual(lines, [5, 13], msgs)

    def test_fence_with_info_string_does_not_close(self) -> None:
        self.write_ref("# guide\n\n```yaml\n```bash\n  kafka:\n```\n")
        self.assert_rule_error("rpcn-test", "deprecated", fragment="references/guide.md:5 ")

    def test_diff_added_line_fails(self) -> None:
        self.write_ref("# guide\n\n```diff\n--- a.yaml\n+++ b.yaml\n@@ -1 +1 @@\n"
                       " input:\n+    - kafka:\n```\n")
        self.assert_rule_error("rpcn-test", "deprecated", fragment="references/guide.md:8 ")

    def test_diff_context_line_fails(self) -> None:
        self.write_ref("# guide\n\n```diff\n input:\n   kafka:\n```\n")
        self.assert_rule_error("rpcn-test", "deprecated", fragment="references/guide.md:5 ")

    def test_diff_removed_line_passes(self) -> None:
        self.write_ref("# guide\n\n```diff\n input:\n-  kafka:\n+  redpanda:\n```\n")
        self.assert_passes()

    def test_non_markdown_reference_is_all_code(self) -> None:
        (self.skill / "references" / "example.yaml").write_text("input:\n  kafka:\n    topics: [a]\n")
        self.assert_rule_error("rpcn-test", "deprecated", fragment="references/example.yaml:2 ")

    # Ticket 10: a fenced key is judged by the category of its section.

    def deprecated_errors(self) -> list[str]:
        code, out = self.validate()
        return [e["message"] for e in self.report(out, "rpcn-test")["errors"]
                if e["rule"] == "deprecated"]

    def test_stable_in_its_category_passes(self) -> None:
        self.write_ref("# guide\n\n```yaml\ncache_resources:\n  - label: x\n    sql:\n"
                       "      dsn: x\n```\n")
        self.assert_passes()

    def test_deprecated_in_its_category_fails(self) -> None:
        self.write_ref("# guide\n\n```yaml\noutput:\n  sql:\n    dsn: x\n```\n")
        self.assert_rule_error(
            "rpcn-test", "deprecated",
            fragment="references/guide.md:5 uses `sql` as an output, "
                     "which is deprecated (outputs, processors)",
        )

    def test_nearest_section_wins(self) -> None:
        self.write_ref("# guide\n\n```yaml\ninput:\n  generate: {}\n  processors:\n"
                       "    - jira:\n        x: 1\n```\n")
        self.assert_rule_error(
            "rpcn-test", "deprecated",
            fragment="references/guide.md:7 uses `jira` as a processor, "
                     "which is deprecated (processors)",
        )

    def test_stable_input_passes(self) -> None:
        self.write_ref("# guide\n\n```yaml\ninput:\n  jira:\n    x: 1\n```\n")
        self.assert_passes()

    def test_key_with_no_section_fails_in_any_category(self) -> None:
        self.write_ref("# guide\n\n```yaml\nsql:\n  dsn: x\n```\n")
        self.assert_rule_error(
            "rpcn-test", "deprecated",
            fragment="references/guide.md:4 uses `sql` as a component, "
                     "which is deprecated (outputs, processors)",
        )

    def test_code_span_fails_in_any_category(self) -> None:
        self.write_ref("# guide\n\nCache with `sql` here.\n")
        self.assert_rule_error(
            "rpcn-test", "deprecated", fragment="references/guide.md:3 uses `sql` as a component",
        )

    def test_removed_in_its_category_fails(self) -> None:
        self.write_ref("# guide\n\n```yaml\noutput:\n  old_out:\n    x: 1\n```\n")
        self.assert_rule_error(
            "rpcn-test", "deprecated",
            fragment="references/guide.md:5 uses `old_out` as an output, "
                     "which is removed since 4.100.0 (outputs)",
        )

    def test_fence_resets_sections(self) -> None:
        self.write_ref("# guide\n\n```yaml\ncache_resources:\n  - label: x\n    sql: {}\n```\n\n"
                       "```yaml\nsql:\n  dsn: x\n```\n")
        msgs = self.deprecated_errors()
        self.assertEqual(len(msgs), 1, msgs)
        self.assertIn("references/guide.md:10 uses `sql` as a component", msgs[0])

    def test_yaml_file_judges_by_section(self) -> None:
        (self.skill / "references" / "example.yaml").write_text(
            "cache_resources:\n  - label: c\n    sql: {}\noutput:\n  sql: {}\n")
        msgs = self.deprecated_errors()
        self.assertEqual(len(msgs), 1, msgs)
        self.assertIn("references/example.yaml:5 uses `sql` as an output", msgs[0])

    def test_sources_and_generated_not_scanned(self) -> None:
        (self.skill / "references" / "SOURCES.md").write_text("`kafka`\n")
        (self.skill / "references" / "generated").mkdir()
        (self.skill / "references" / "generated" / "x.md").write_text("`kafka`\n")
        code, out = self.validate()
        rep = self.report(out, "rpcn-test")
        self.assertEqual([e for e in rep["errors"] if e["rule"] == "deprecated"], [], rep)


class StampsRule(TreeCase):
    """The `stamps` rule (epic 4 R3, AD-12): versions match plugin.json and the index."""

    def stamp_errors(self, out: dict, skill: str = "rpcn-test") -> list[str]:
        return [e["message"] for e in self.report(out, skill)["errors"] if e["rule"] == "stamps"]

    def write_metadata(self, plugin: str | None = "0.1.0", refs: str | None = "4.120.0") -> None:
        lines = ["metadata:\n"]
        if plugin is not None:
            lines.append(f'  plugin-version: "{plugin}"\n')
        if refs is not None:
            lines.append(f'  rpcn-refs-version: "{refs}"\n')
        meta = "".join(lines) if len(lines) > 1 else ""
        self.write_skill_md(self.skill, name="rpcn-test", metadata=meta)

    def test_stamped_passes(self) -> None:
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertEqual(out["repo"], [])
        self.assertEqual(self.stamp_errors(out), [])

    def test_plugin_version_off(self) -> None:
        self.write_metadata(plugin="0.0.9")
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        [msg] = self.stamp_errors(out)
        for needle in ("rpcn-test", "'plugin-version'", "'0.0.9'", "expected '0.1.0'", "plugin.json"):
            self.assertIn(needle, msg)

    def test_refs_version_off(self) -> None:
        self.write_metadata(refs="4.117.0")
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        [msg] = self.stamp_errors(out)
        for needle in ("rpcn-test", "'rpcn-refs-version'", "'4.117.0'", "expected '4.120.0'",
                       "components.json pin"):
            self.assertIn(needle, msg)

    def test_refs_version_missing(self) -> None:
        self.write_metadata(refs=None)
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        [msg] = self.stamp_errors(out)
        self.assertIn("has no 'rpcn-refs-version'", msg)
        self.assertIn("expected '4.120.0'", msg)

    def test_no_metadata_at_all(self) -> None:
        self.write_metadata(plugin=None, refs=None)
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        msgs = self.stamp_errors(out)
        self.assertEqual(len(msgs), 2, msgs)
        self.assertTrue(any("has no 'plugin-version'" in m for m in msgs))

    def test_unquoted_number_is_not_the_version(self) -> None:
        self.write_skill_md(self.skill, name="rpcn-test",
                            metadata='metadata:\n  plugin-version: 0.1\n  rpcn-refs-version: "4.120.0"\n')
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        [msg] = self.stamp_errors(out)
        self.assertIn("is 0.1;", msg)

    def test_pin_follows_the_index(self) -> None:
        self.components_path.write_text(json.dumps({**COMPONENTS, "pin": "4.121.0"}))
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        [msg] = self.stamp_errors(out)
        self.assertIn("expected '4.121.0'", msg)
        self.assertTrue(any("REFS_VERSION is '4.120.0'" in f["message"] for f in out["repo"]), out)

    def assert_repo_failure(self, *needles: str) -> None:
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        self.assertFalse(out["ok"])
        self.assertEqual(len(out["repo"]), 1, out)
        failure = out["repo"][0]
        self.assertEqual(failure["rule"], "stamps")
        self.assertIn("tools/shared/rpcn_check/rpcn_check.py", failure["message"])
        for needle in needles:
            self.assertIn(needle, failure["message"])
        self.assertEqual(self.stamp_errors(out), [])

    def test_rpcn_check_refs_version_off(self) -> None:
        self.rpcn_check.write_text(RPCN_CHECK_STUB.replace('"4.120.0"', '"4.117.0"'))
        self.assert_repo_failure("REFS_VERSION is '4.117.0'", "expected '4.120.0'")

    def test_rpcn_check_refs_version_none(self) -> None:
        self.rpcn_check.write_text(RPCN_CHECK_STUB.replace('"4.120.0"', "None"))
        self.assert_repo_failure("REFS_VERSION is None, not a string")

    def test_rpcn_check_plugin_version_off(self) -> None:
        self.rpcn_check.write_text(RPCN_CHECK_STUB.replace('"0.1.0"', '"0.0.9"'))
        self.assert_repo_failure("PLUGIN_VERSION is '0.0.9'", "expected '0.1.0'")

    def test_rpcn_check_single_quotes(self) -> None:
        self.rpcn_check.write_text(RPCN_CHECK_STUB.replace('"0.1.0"', "'0.1.0'"))
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertEqual(out["repo"], [])
        self.rpcn_check.write_text(RPCN_CHECK_STUB.replace('"0.1.0"', "'0.0.9'"))
        self.assert_repo_failure("PLUGIN_VERSION is '0.0.9'")

    def test_index_unreadable_is_one_setup_error(self) -> None:
        import os
        if os.geteuid() == 0:
            self.skipTest("root reads any file")
        self.components_path.chmod(0)  # exists, but read_text raises OSError
        code, out = self.validate()
        self.assertEqual(code, 2, out)
        self.assertEqual(len(out["errors"]), 1, out)
        self.assertIn("cannot be read", out["errors"][0])

    def test_index_not_an_object_is_one_setup_error(self) -> None:
        self.components_path.write_text("[]")
        code, out = self.validate()
        self.assertEqual(code, 2, out)
        self.assertEqual(out["errors"], ["tools/shared/generated/components.json: not a JSON object"])

    def test_rpcn_check_constant_missing(self) -> None:
        self.rpcn_check.write_text('PLUGIN_VERSION = "0.1.0"\n')
        self.assert_repo_failure("no REFS_VERSION line")

    def test_rpcn_check_missing(self) -> None:
        self.rpcn_check.unlink()
        self.assert_repo_failure("cannot be read")

    def test_plugin_json_missing(self) -> None:
        self.plugin_json.unlink()
        code, out = self.validate()
        self.assertEqual(code, 2, out)
        self.assertTrue(any("plugin.json is missing" in e for e in out["errors"]), out)

    def test_plugin_json_without_version(self) -> None:
        self.plugin_json.write_text(json.dumps({"name": "rpcn-skills"}))
        code, out = self.validate()
        self.assertEqual(code, 2, out)
        self.assertTrue(any("'version'" in e for e in out["errors"]), out)

    def test_index_missing_is_one_setup_error(self) -> None:
        self.components_path.unlink()
        code, out = self.validate()
        self.assertEqual(code, 2, out)
        self.assertEqual(len(out["errors"]), 1, out)

    def test_index_without_pin(self) -> None:
        self.components_path.write_text(json.dumps({k: v for k, v in COMPONENTS.items() if k != "pin"}))
        code, out = self.validate()
        self.assertEqual(code, 2, out)
        self.assertTrue(any("'pin'" in e for e in out["errors"]), out)


class FailureModesRule(TreeCase):
    """The `failure-modes` rule (epic 4 R7, AD-11)."""

    @property
    def fm(self) -> Path:
        return self.skill / "references" / "failure-modes.md"

    def test_shipped_shape_passes(self) -> None:
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.report(out, "rpcn-test")["errors"], [])

    def test_no_file(self) -> None:
        self.fm.unlink()
        body = BODY.format(name="rpcn-test").replace("; see `references/failure-modes.md`", "")
        self.write_skill_md(self.skill, name="rpcn-test", body=body)
        rep = self.assert_rule_error("rpcn-test", "failure-modes", fragment="no references/failure-modes.md")
        self.assertEqual(rep["skill"], "rpcn-test")

    def test_heading_only(self) -> None:
        self.fm.write_text("# Failure modes\n\nKnown pitfalls.\n")
        self.assert_rule_error("rpcn-test", "failure-modes", fragment="has no entry")

    def test_missing_bullet(self) -> None:
        self.fm.write_text(FAILURE_MODES.replace("- **Cause:** the component reads the old message.\n", ""))
        self.assert_rule_error("rpcn-test", "failure-modes", fragment="entry 'A pitfall' has no 'Cause' bullet")

    def test_bullets_out_of_order(self) -> None:
        text = FAILURE_MODES.replace(
            "- **Symptom:** a value comes out wrong.\n- **Cause:** the component reads the old message.\n",
            "- **Cause:** the component reads the old message.\n- **Symptom:** a value comes out wrong.\n",
        )
        self.fm.write_text(text)
        self.assert_rule_error("rpcn-test", "failure-modes", fragment="entry 'A pitfall' has its bullets out of order")

    def test_extra_bullet(self) -> None:
        self.fm.write_text(FAILURE_MODES.replace("- **Fixed in:** open\n", "- **Fixed in:** open\n- **Note:** x\n"))
        self.assert_rule_error("rpcn-test", "failure-modes", fragment="'Note'")

    def test_source_not_a_connect_issue(self) -> None:
        for bad in ("https://github.com/redpanda-data/benthos/issues/12",
                    "https://github.com/redpanda-data/connect/pull/2293", "#2293"):
            with self.subTest(source=bad):
                self.fm.write_text(FAILURE_MODES.replace(
                    "https://github.com/redpanda-data/connect/issues/2293", bad))
                self.assert_rule_error("rpcn-test", "failure-modes",
                                       fragment="entry 'A pitfall' has a 'Source' that is not")

    def test_fixed_in_not_a_version(self) -> None:
        for bad in ("soon", "4.104", "v4.104.0"):
            with self.subTest(fixed_in=bad):
                self.fm.write_text(FAILURE_MODES.replace("- **Fixed in:** open", f"- **Fixed in:** {bad}"))
                self.assert_rule_error("rpcn-test", "failure-modes",
                                       fragment="entry 'A pitfall' has a 'Fixed in' that is not")

    def test_first_line_not_the_heading(self) -> None:
        self.fm.write_text(FAILURE_MODES.replace("# Failure modes\n", "# Pitfalls\n", 1))
        self.assert_rule_error("rpcn-test", "failure-modes", fragment="does not start with '# Failure modes'")

    def test_no_sentence_before_first_entry(self) -> None:
        self.fm.write_text(FAILURE_MODES.replace("Known pitfalls this skill watches for.\n", ""))
        self.assert_rule_error("rpcn-test", "failure-modes", fragment="no sentence before its first entry")

    def test_empty_symptom_cause_or_fix(self) -> None:
        for label, line in (("Symptom", "- **Symptom:** a value comes out wrong."),
                            ("Cause", "- **Cause:** the component reads the old message."),
                            ("Fix", "- **Fix:** read the new one.")):
            with self.subTest(bullet=label):
                self.fm.write_text(FAILURE_MODES.replace(line, f"- **{label}:**"))
                self.assert_rule_error("rpcn-test", "failure-modes",
                                       fragment=f"entry 'A pitfall' has an empty '{label}' bullet")

    def test_fixed_in_version_passes(self) -> None:
        self.fm.write_text(FAILURE_MODES.replace("- **Fixed in:** open", "- **Fixed in:** 4.104.0"))
        code, out = self.validate()
        self.assertEqual(code, 0, out)

    def test_every_entry_is_checked(self) -> None:
        second = FAILURE_MODES.split("## A pitfall")[1].replace("- **Fix:** read the new one.\n", "")
        self.fm.write_text(FAILURE_MODES + "\n## Another" + second)
        self.assert_rule_error("rpcn-test", "failure-modes", fragment="entry 'Another' has no 'Fix' bullet")


    def test_hand_written_failure_modes(self) -> None:
        # Story 4.10: a failure-modes.md the skill's shared.txt doesn't copy
        # from tools/shared/failure-modes/ is hand-written.
        for manifest in ("", "rpcn_check/rpcn_check.py scripts/tool.py\n",
                         "formats/x.md references/failure-modes.md\n"):
            with self.subTest(manifest=manifest):
                (self.skill / "shared.txt").write_text(manifest)
                self.assert_rule_error("rpcn-test", "failure-modes",
                                       fragment="rpcn-test: references/failure-modes.md is not copied")
        (self.skill / "shared.txt").unlink()
        self.assert_rule_error("rpcn-test", "failure-modes", fragment="rpcn-test: references/failure-modes.md is not copied")


FACTS = """\
# Caches

Which caches let a `dedupe` processor drop a repeat.

## Drops repeats

### dedupe-lru-drops-repeats
- **Claim:** A `dedupe` on an `lru` cache drops a repeat.
- **Applies to:** 4.100.0\u20134.120.0
- **Proof:** binary test: RealBinaryCommandsTest.test_fact_dedupe_cache_lru
- **Sources:** redpanda-data/benthos

## Lets every repeat through

### dedupe-redpanda-lets-repeats-through
- **Claim:** A `dedupe` on a `redpanda` cache drops no repeat: the cache's
  add writes a record without reading the topic.
- **Applies to:** 4.100.0\u20134.120.0
- **Proof:** source reading of `redpanda`: connect internal/impl/kafka/cache_redpanda.go, benthos internal/impl/pure/processor_dedupe.go
- **Sources:** redpanda-data/connect, redpanda-data/benthos
"""

OUTSIDE = """\
# Outside services

Components that need a broker, database or cloud store.

- `redpanda` (cache)
- `redis` (cache)
"""

# The rpcn_check tests a facts Proof may cite, as the validator reads them.
RPCN_CHECK_TESTS = """\
import unittest


class RealBinaryCommandsTest(unittest.TestCase):
    def setUp(self) -> None:
        pass

    def run_pipeline(self) -> None:
        pass

    def test_fact_dedupe_cache_lru(self) -> None:
        pass


def helper() -> None:
    pass


def test_module_level() -> None:
    pass
"""


class FactsRule(TreeCase):
    """The `facts` and `shared-folders` repo rules (epic 4 R8, story 4.10)."""

    def setUp(self) -> None:
        super().setUp()
        self.facts_dir = self.root / "tools" / "shared" / "facts"
        self.facts_dir.mkdir()
        self.facts.write_text(FACTS)
        (self.facts_dir / "outside-services.md").write_text(OUTSIDE)
        self.tests_dir = self.root / "tools" / "shared" / "rpcn_check" / "tests"
        self.tests_dir.mkdir()
        (self.tests_dir / "test_rpcn_check.py").write_text(RPCN_CHECK_TESTS)

    @property
    def facts(self) -> Path:
        return self.facts_dir / "caches.md"

    def assert_repo_error(self, rule: str, *needles: str) -> list[dict]:
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        self.assertFalse(out["ok"])
        hits = [e for e in out["repo"] if e["rule"] == rule]
        self.assertTrue(hits, f"no {rule!r} repo error: {out['repo']}")
        self.assertTrue(
            any(all(n in e["message"] for n in needles) for e in hits),
            f"no {rule!r} message containing {needles}: {hits}",
        )
        return hits

    def test_shipped_shape_passes(self) -> None:
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertEqual(out["repo"], [])

    def test_missing_bullet(self) -> None:
        self.facts.write_text(FACTS.replace("- **Sources:** redpanda-data/benthos\n", "", 1))
        self.assert_repo_error("facts", "tools/shared/facts/caches.md", "'dedupe-lru-drops-repeats'",
                               "no 'Sources' bullet")

    def test_extra_bullet(self) -> None:
        self.facts.write_text(FACTS.replace("- **Sources:** redpanda-data/benthos\n",
                                            "- **Sources:** redpanda-data/benthos\n- **Note:** x\n", 1))
        self.assert_repo_error("facts", "tools/shared/facts/caches.md", "'dedupe-lru-drops-repeats'", "'Note'")

    def test_bullets_reordered(self) -> None:
        self.facts.write_text(FACTS.replace(
            "- **Applies to:** 4.100.0\u20134.120.0\n- **Proof:** binary test: RealBinaryCommandsTest.test_fact_dedupe_cache_lru\n",
            "- **Proof:** binary test: RealBinaryCommandsTest.test_fact_dedupe_cache_lru\n- **Applies to:** 4.100.0\u20134.120.0\n",
            1))
        self.assert_repo_error("facts", "tools/shared/facts/caches.md", "'dedupe-lru-drops-repeats'",
                               "out of order", "Proof, Applies to")

    def test_applies_to_not_a_range(self) -> None:
        for bad in ("4.100.0", "4.100.0-4.120.0", "4.120.0\u20134.100.0", "4.100\u20134.120.0", "both pins"):
            with self.subTest(applies_to=bad):
                self.facts.write_text(FACTS.replace("4.100.0\u20134.120.0", bad, 1))
                self.assert_repo_error("facts", "tools/shared/facts/caches.md", "'dedupe-lru-drops-repeats'",
                                       "'Applies to'")

    def set_pin(self, pin: str) -> None:
        self.components_path.write_text(json.dumps({**COMPONENTS, "pin": pin}))

    def facts_errors(self, out: dict) -> list[str]:
        return [e["message"] for e in out["repo"] if e["rule"] == "facts"]

    def test_range_behind_the_pin(self) -> None:
        self.set_pin("4.121.0")
        hits = self.assert_repo_error("facts", "tools/shared/facts/caches.md", "'dedupe-lru-drops-repeats'",
                                      "4.120.0", "4.121.0")
        self.assertEqual(len(hits), 2, hits)  # both entries stop at 4.120.0
        self.assertTrue(any("'dedupe-redpanda-lets-repeats-through'" in e["message"] for e in hits), hits)

    def test_range_past_the_pin(self) -> None:
        self.set_pin("4.121.0")
        self.facts.write_text(FACTS.replace("4.100.0\u20134.120.0", "4.100.0\u20134.121.0", 1)
                              .replace("4.100.0\u20134.120.0", "4.100.0\u20134.122.0", 1))
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        [msg] = self.facts_errors(out)
        self.assertIn("'dedupe-redpanda-lets-repeats-through'", msg)
        self.assertIn("4.122.0", msg)
        self.assertIn("4.121.0", msg)

    def test_malformed_range_has_no_pin_error(self) -> None:
        for bad in ("4.100\u20134.120.0", "4.120.0\u20134.100.0", "4.100.0-4.121.0"):
            with self.subTest(applies_to=bad):
                self.facts.write_text(FACTS.replace("4.100.0\u20134.120.0", bad, 1))
                code, out = self.validate()
                self.assertEqual(code, 1, out)
                [msg] = self.facts_errors(out)
                self.assertIn("is not an X.Y.Z", msg)
                self.assertNotIn("index pin", msg)

    def test_proof_test_missing(self) -> None:
        for name in ("RealBinaryCommandsTest.test_gone", "OtherTest.test_fact_dedupe_cache_lru",
                     "test_gone", "RealBinaryCommandsTest",
                     "RealBinaryCommandsTest.setUp", "RealBinaryCommandsTest.run_pipeline",
                     "setUp", "helper"):
            with self.subTest(test=name):
                self.facts.write_text(FACTS.replace("RealBinaryCommandsTest.test_fact_dedupe_cache_lru", name, 1))
                self.assert_repo_error("facts", "tools/shared/facts/caches.md", "'dedupe-lru-drops-repeats'",
                                       f"binary test {name!r}", "tools/shared/rpcn_check/tests/")

    def test_undotted_test_name(self) -> None:
        for name in ("test_fact_dedupe_cache_lru", "test_module_level"):
            with self.subTest(test=name):
                self.facts.write_text(FACTS.replace("RealBinaryCommandsTest.test_fact_dedupe_cache_lru", name, 1))
                code, out = self.validate()
                self.assertEqual(code, 0, out)

    def test_no_tests_folder_means_no_test(self) -> None:
        (self.tests_dir / "test_rpcn_check.py").unlink()
        self.tests_dir.rmdir()
        self.assert_repo_error("facts", "'dedupe-lru-drops-repeats'",
                               "binary test 'RealBinaryCommandsTest.test_fact_dedupe_cache_lru'")

    def test_duplicate_id(self) -> None:
        entry = "## More\n\n### dedupe-lru-drops-repeats" + FACTS.split("### dedupe-lru-drops-repeats")[1].split("## Lets")[0]
        with self.subTest(where="same file"):
            self.facts.write_text(FACTS + "\n" + entry)
            self.assert_repo_error("facts", "'dedupe-lru-drops-repeats'", "already used in tools/shared/facts/caches.md")
        with self.subTest(where="another file"):
            self.facts.write_text(FACTS)
            (self.facts_dir / "more.md").write_text("# More\n\nMore facts.\n\n" + entry)
            self.assert_repo_error("facts", "tools/shared/facts/more.md", "'dedupe-lru-drops-repeats'",
                                   "already used in tools/shared/facts/caches.md")

    def test_id_not_kebab_case(self) -> None:
        self.facts.write_text(FACTS.replace("### dedupe-lru-drops-repeats", "### Dedupe_LRU", 1))
        self.assert_repo_error("facts", "'Dedupe_LRU'", "not kebab-case")

    def test_names_a_skill(self) -> None:
        self.facts.write_text(FACTS.replace("drop a repeat.\n", "drop a repeat, for `rpcn-design`.\n", 1))
        self.assert_repo_error("facts", "tools/shared/facts/caches.md", "names a skill", "rpcn-design")

    def test_source_reading_off_the_list(self) -> None:
        self.facts.write_text(FACTS.replace(
            "- **Proof:** binary test: RealBinaryCommandsTest.test_fact_dedupe_cache_lru",
            "- **Proof:** source reading of `lru`: benthos internal/impl/pure/cache_lru.go", 1))
        self.assert_repo_error("facts", "'dedupe-lru-drops-repeats'", "`lru`", "not on tools/shared/facts/outside-services.md")

    def test_bad_proof(self) -> None:
        for bad in ("checked by hand", "source reading: connect internal/impl/kafka/cache_redpanda.go",
                    "source reading of redpanda: connect x.go"):
            with self.subTest(proof=bad):
                self.facts.write_text(FACTS.replace(
                    "- **Proof:** binary test: RealBinaryCommandsTest.test_fact_dedupe_cache_lru",
                    f"- **Proof:** {bad}", 1))
                self.assert_repo_error("facts", "'dedupe-lru-drops-repeats'", "'Proof' that is neither")

    def test_proof_repo_not_connect_or_benthos(self) -> None:
        self.facts.write_text(FACTS.replace("connect internal/impl/kafka/cache_redpanda.go",
                                            "franz-go pkg/kgo/producer.go", 1))
        self.assert_repo_error("facts", "'dedupe-redpanda-lets-repeats-through'", "'franz-go pkg/kgo/producer.go'")

    def test_outside_services_is_a_list(self) -> None:
        # The list passes with no '### <id>' entries: it is not read as a facts file.
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        (self.facts_dir / "outside-services.md").write_text(OUTSIDE + "- redis, a cache\n- `redis` (cache)\n")
        self.assert_repo_error("facts", "outside-services.md", "is not a '- `<component>` (<category>)' line")
        self.assert_repo_error("facts", "outside-services.md", "`redis` is listed twice")

    def test_no_title_or_sentence(self) -> None:
        self.facts.write_text(FACTS.replace("# Caches\n", "Caches\n", 1))
        self.assert_repo_error("facts", "tools/shared/facts/caches.md", "'# <Title>'")
        self.facts.write_text(FACTS.replace("Which caches let a `dedupe` processor drop a repeat.\n", "", 1))
        self.assert_repo_error("facts", "tools/shared/facts/caches.md", "no sentence after its title")

    def test_stray_shared_folder(self) -> None:
        stray = self.root / "tools" / "shared" / "caches"
        stray.mkdir()
        (stray / "caches.md").write_text(FACTS)
        self.assert_repo_error("shared-folders", "tools/shared/caches/",
                               "rpcn_check, formats, generated, failure-modes, facts")

    def test_proof_line_is_not_a_deprecated_use(self) -> None:
        # A facts copy names a cache whose name is deprecated in another
        # category (`sql`) in its Proof; the deprecated scan skips that line
        # only in a reference shared.txt copies from facts/.
        proof = "# guide\n\n- **Proof:** source reading of `kafka`: connect x.go\n"
        ref = self.skill / "references" / "guide.md"
        ref.write_text(proof)
        self.assert_rule_error("rpcn-test", "deprecated", fragment="references/guide.md:3 uses `kafka`")
        (self.skill / "shared.txt").write_text(SHARED_TXT + "facts/caches.md references/guide.md\n")
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        ref.write_text(proof + "- **Claim:** reads from `kafka`.\n")
        self.assert_rule_error("rpcn-test", "deprecated", fragment="references/guide.md:4 uses `kafka`")

    def test_facts_entry_outside_facts_folder(self) -> None:
        entry = FACTS.split("## Lets")[0]
        for rel in ("formats/x.md", "failure-modes/x.md"):
            with self.subTest(where=rel):
                path = self.root / "tools" / "shared" / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(entry.replace("dedupe-lru", "other-lru"))
                self.assert_repo_error("facts", f"tools/shared/{rel} has a facts entry",
                                       "lives only in tools/shared/facts/")
                path.unlink()

    def test_facts_subfolder(self) -> None:
        sub = self.facts_dir / "more"
        sub.mkdir()
        (sub / "x.md").write_text(FACTS.split("## Lets")[0].replace("dedupe-lru", "other-lru"))
        self.assert_repo_error("facts", "tools/shared/facts/more/ is a subfolder")
        self.assert_repo_error("facts", "tools/shared/facts/more/x.md has a facts entry")

    def test_hand_written_facts_in_a_skill(self) -> None:
        (self.skill / "references" / "guide.md").write_text(FACTS.replace("dedupe-", "local-"))
        self.assert_repo_error("facts", "skills/rpcn-test/references/guide.md has a facts entry",
                               "not copied from tools/shared/facts/")
        (self.skill / "shared.txt").write_text(SHARED_TXT + "facts/caches.md references/guide.md\n")
        (self.skill / "references" / "guide.md").write_text(FACTS)
        code, out = self.validate()
        self.assertEqual(code, 0, out)

    def test_broken_citation(self) -> None:
        ref = self.skill / "references" / "guide.md"
        ref.write_text("# guide\n\nKeep `memory` (`caches.md`,\n`dedupe-lru-drops-repeats`).\n")
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        ref.write_text("# guide\n\nKeep `memory` (`caches.md`,\n`dedupe-gone`).\n")
        self.assert_repo_error("facts", "skills/rpcn-test/references/guide.md cites `dedupe-gone`",
                               "tools/shared/facts/caches.md has no entry")
        ref.write_text("# guide\n\nKeep `memory` (`nope.md`, `dedupe-lru-drops-repeats`).\n")
        self.assert_repo_error("facts", "skills/rpcn-test/references/guide.md cites `dedupe-lru-drops-repeats` in `nope.md`",
                               "not a facts file")


class RealRepo(unittest.TestCase):
    def test_repo_passes(self) -> None:
        code, out = run_validate(REPO_ROOT)
        self.assertEqual(code, 0, out)
        self.assertTrue(out["ok"])
        rep = next(s for s in out["skills"] if s["skill"] == "rpcn-test")
        self.assertEqual(rep["errors"], [])
        rules = {w["rule"] for w in rep["warnings"]}
        # Story 2.3 brought SKILL.md under the 1,200-token budget (AD-9).
        self.assertNotIn("size", rules)
        # Story 2.10: SKILL.md names references/design-format.md for the
        # Design check, which cleared the last file-refs warning. Story 4.8:
        # failure-modes.md is reached from a reference, not SKILL.md (no
        # room under the cap), so its warning is accepted.
        self.assertEqual(rep["warnings"], [FAILURE_MODES_UNNAMED], rep)
        # Story 4.3: no skill file or eval prompt uses a deprecated component.
        self.assertEqual(out["evals"], [])
        # Story 4.4: every stamp matches plugin.json and the index's pin.
        self.assertEqual(out["repo"], [])
        for skill in out["skills"]:
            self.assertEqual([e for e in skill["errors"] if e["rule"] == "stamps"], [], skill)

    def test_reference_with_kafka_fails(self) -> None:
        # Story 4.3 acceptance: a copy of the repo where one reference says
        # `kafka` fails, naming the file and line.
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in ("skills", "evals"):
                shutil.copytree(REPO_ROOT / rel, root / rel,
                                ignore=shutil.ignore_patterns("results"))
            for rel in ("tools/clash-list.txt", "retired.toml", ".claude-plugin/plugin.json",
                        "tools/shared/generated/components.json",
                        "tools/shared/rpcn_check/rpcn_check.py"):
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO_ROOT / rel, root / rel)
            ref = root / "skills" / "rpcn-test" / "references" / "lint-errors.md"
            lines = ref.read_text().count("\n")
            with ref.open("a") as f:
                f.write("\nRead from `kafka`.\n")
            code, out = run_validate(root)
            self.assertEqual(code, 1, out)
            rep = next(s for s in out["skills"] if s["skill"] == "rpcn-test")
            self.assertIn(
                f"references/lint-errors.md:{lines + 2} uses `kafka`",
                " ".join(e["message"] for e in rep["errors"] if e["rule"] == "deprecated"),
            )

    def test_rpcn_author_has_no_warnings(self) -> None:
        # Story 2.4: the new skill is clean, and names its sibling in "Not for".
        code, out = run_validate(REPO_ROOT)
        self.assertEqual(code, 0, out)
        rep = next(s for s in out["skills"] if s["skill"] == "rpcn-author")
        self.assertEqual(rep["errors"], [])
        # Backlog story 11: handoff-header.md is reached from the format
        # references, not SKILL.md (which stays unchanged), so its warning is
        # accepted, as failure-modes.md's is.
        self.assertEqual(rep["warnings"], [FAILURE_MODES_UNNAMED, HANDOFF_HEADER_UNNAMED])

    def test_rpcn_explain_has_no_warnings(self) -> None:
        # Epic 9 story 1: the new skill is clean. SKILL.md names every
        # reference, both failure-modes copies included (the design one at
        # its own destination), and it carries the caches facts.
        code, out = run_validate(REPO_ROOT)
        self.assertEqual(code, 0, out)
        rep = next(s for s in out["skills"] if s["skill"] == "rpcn-explain")
        self.assertEqual(rep["errors"], [])
        self.assertEqual(rep["warnings"], [])
        shared = (REPO_ROOT / "skills" / "rpcn-explain" / "shared.txt").read_text()
        for line in ("facts/caches.md references/caches.md",
                     "failure-modes/author-test.md references/failure-modes.md",
                     "failure-modes/design.md references/failure-modes-design.md",
                     # its `sql` (cache) line passes the deprecated scan, which
                     # judges an outside-services line in the category it names
                     "facts/outside-services.md references/outside-services.md"):
            self.assertIn(line, shared)

    def test_every_skill_has_a_failure_mode_naming_its_issue(self) -> None:
        # Story 4.8 acceptance: the validator passes and each skill's
        # failure-modes.md names its GitHub issue.
        code, out = run_validate(REPO_ROOT)
        self.assertEqual(code, 0, out)
        issues = {"rpcn-author": "2293", "rpcn-test": "2293", "rpcn-design": "4663"}
        for skill, issue in issues.items():
            text = (REPO_ROOT / "skills" / skill / "references" / "failure-modes.md").read_text()
            self.assertIn(f"https://github.com/redpanda-data/connect/issues/{issue}", text, skill)


    def test_every_cited_fact_id_exists(self) -> None:
        # Story 4.10 acceptance: each fact id a skill reference cites, as in
        # (`caches.md`, `<id>`), is an entry in that facts file.
        import re
        facts = REPO_ROOT / "tools" / "shared" / "facts"
        ids = {p.name: set(re.findall(r"^### (\S+)$", p.read_text(), re.MULTILINE)) for p in facts.glob("*.md")}
        cited = 0
        for ref in sorted((REPO_ROOT / "skills").glob("*/references/*.md")):
            for name, fact_id in re.findall(r"\(`([a-z0-9-]+\.md)`,\s+`([a-z0-9-]+)`\)", ref.read_text()):
                cited += 1
                self.assertIn(name, ids, f"{ref}: cites {name}, which is no facts file")
                self.assertIn(fact_id, ids[name], f"{ref}: cites {fact_id!r}, which {name} has no entry for")
        self.assertGreater(cited, 0)


class OutsideServicesLines(unittest.TestCase):
    """deprecated_uses judges an outside-services line, in a facts copy
    (skip_proof), in the category it names (epic 9 story 1)."""

    BLOCKED = {"sql": {"outputs": "deprecated", "processors": "deprecated"},
               "foo": {"caches": "deprecated"}}
    TEXT = "# Outside services\n\n- `sql` (cache)\n- `foo` (cache)\n"

    def uses(self, skip_proof: bool) -> list:
        sys.path.insert(0, str(SCRIPT.parent))
        try:
            import validate_skills
        finally:
            sys.path.remove(str(SCRIPT.parent))
        return validate_skills.deprecated_uses(self.TEXT, self.BLOCKED, skip_proof=skip_proof)

    def test_facts_copy_uses_the_named_category(self) -> None:
        self.assertEqual(self.uses(True), [(4, "foo", "caches")])

    def test_other_files_keep_the_code_span_rule(self) -> None:
        self.assertEqual(self.uses(False), [(3, "sql", None), (4, "foo", None)])


FAILURE_MODES_UNNAMED = {
    "rule": "file-refs", "message": "references/failure-modes.md is never named in SKILL.md",
}
HANDOFF_HEADER_UNNAMED = {
    "rule": "file-refs", "message": "references/handoff-header.md is never named in SKILL.md",
}


if __name__ == "__main__":
    unittest.main(verbosity=2)
