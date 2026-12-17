# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Unit tests for tools/tool_common.py, the helpers the epic 4 tools share.

Run: uv run tools/tests/test_tool_common.py
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import tool_common  # noqa: E402


class Boom(Exception):
    pass


class ParseVersionTest(unittest.TestCase):
    def test_plain_version(self) -> None:
        self.assertEqual(tool_common.parse_version("4.123.0", Boom), (4, 123, 0))

    def test_bad_version_raises_the_callers_class_and_message(self) -> None:
        for bad in ("v4.1.0", "4.1", "4.1.0-rc1", " 4.1.0", ""):
            with self.assertRaises(Boom) as cm:
                tool_common.parse_version(bad, Boom)
            self.assertEqual(str(cm.exception), f"{bad!r} is not a plain x.y.z version")
        with self.assertRaises(Boom) as cm:
            tool_common.parse_version("x", Boom, "version {!r} is not X.Y.Z")
        self.assertEqual(str(cm.exception), "version 'x' is not X.Y.Z")


class RunnerTest(unittest.TestCase):
    def test_runs_in_root_and_maps_a_missing_program_to_127(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run = tool_common.make_runner(Path(tmp), 30)
            p = run([sys.executable, "-c", "import os, sys; print(os.getcwd()); sys.exit(3)"])
            self.assertEqual(p.returncode, 3)
            self.assertEqual(Path(p.stdout.strip()).resolve(), Path(tmp).resolve())
            missing = run(["/nonexistent/no-such-program"])
            self.assertEqual((missing.returncode, missing.stdout), (127, ""))
            self.assertTrue(missing.stderr)

    def test_timeout_is_127(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = tool_common.make_runner(Path(tmp), 0.2)([sys.executable, "-c", "import time; time.sleep(5)"])
            self.assertEqual(p.returncode, 127)
            self.assertIn("timed out", p.stderr)


class JsonArgParserTest(unittest.TestCase):
    def test_error_raises_instead_of_exiting(self) -> None:
        parser = tool_common.JsonArgParser(prog="x.py")
        parser.add_argument("step", choices=("a", "b"))
        with self.assertRaises(tool_common.ArgError) as cm:
            parser.parse_args(["c"])
        self.assertTrue(str(cm.exception).startswith("x.py: error: argument step: invalid choice"))
        self.assertEqual(parser.parse_args(["a"]).step, "a")


class MetadataLinesTest(unittest.TestCase):
    def scan(self, text: str) -> tool_common.MetadataBlock:
        return tool_common.metadata_lines("s/SKILL.md", text.splitlines(keepends=True), Boom)

    def test_keys_bounds_and_indents(self) -> None:
        block = self.scan(
            "---\nname: x\nmetadata:\n  a: 1\n\n  # note\n\tb: 2\nnext: 3\n  c: 4\n---\nbody\n"
        )
        self.assertEqual((block.meta, block.end), (2, 9))
        self.assertEqual([(k.line, k.key, k.indent) for k in block.keys], [(3, "a", "  "), (6, "b", "\t")])

    def test_errors_use_the_callers_class(self) -> None:
        cases = {
            "name: x\n": "s/SKILL.md does not open with '---' YAML frontmatter",
            "": "s/SKILL.md does not open with '---' YAML frontmatter",
            "---\nname: x\n": "s/SKILL.md frontmatter is never closed",
            "---\nname: x\n---\n": "s/SKILL.md frontmatter has no `metadata:` block",
        }
        for text, message in cases.items():
            with self.assertRaises(Boom) as cm:
                self.scan(text)
            self.assertEqual(str(cm.exception), message)

    def test_eol_of(self) -> None:
        self.assertEqual([tool_common.eol_of(s) for s in ("a\r\n", "a\n", "a")], ["\r\n", "\n", ""])


if __name__ == "__main__":
    unittest.main(verbosity=2)
