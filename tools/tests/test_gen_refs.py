# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Unit tests for tools/gen_refs.py, run against temporary repo trees.

Run: uv run tools/tests/test_gen_refs.py
The fake binaries are shell scripts printing fixed `list --format json-full`
output, so the tests are fast and offline. The real-pin test runs only when
RPCN_TEST_BINARIES lists binary paths (separated by `:`), for example the ones
printed by `uv run tools/fetch_rpcn.py`; otherwise it is skipped.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "gen_refs.py"
REPO_ROOT = SCRIPT.parent.parent
INDEX_REL = "tools/shared/generated/components.json"
CHECK_REL = "tools/shared/rpcn_check/rpcn_check.py"
CAT = shutil.which("cat") or "/bin/cat"
sys.path.insert(0, str(SCRIPT.parent))
import fetch_rpcn  # noqa: E402

RPCN_CHECK_STUB = (
    "PLUGIN_VERSION = \"0.1.0\"\n"
    "REFS_VERSION: str | None = None  # old comment\n"
    "MIN_VERSION_STR = \"4.100.0\"\n"
)
SKILL_REL = "skills/rpcn-test/SKILL.md"
SKILL_MD = (
    "---\n"
    "name: rpcn-test\n"
    "description: 'Checks pipelines. Use when the user says \"lint it\".'\n"
    "license: Apache-2.0\n"
    "metadata:\n"
    '  plugin-version: "0.1.0"\n'
    "---\n"
    "\n"
    "# rpcn-test\n"
    "\n"
    'Body text with rpcn-refs-version: "1.0.0" in it, never touched.\n'
)


def stamped(text: str, pin: str) -> str:
    return text.replace('  plugin-version: "0.1.0"\n',
                        f'  plugin-version: "0.1.0"\n  rpcn-refs-version: "{pin}"\n', 1)


def json_full(version: str, inputs: dict[str, str], outputs: dict[str, str]) -> dict:
    """A trimmed `list --format json-full` object."""
    def items(kind: str, entries: dict[str, str]) -> list[dict]:
        # Unsorted on purpose: the index must sort them.
        return [{"name": n, "status": s, "type": kind, "config": {}} for n, s in reversed(entries.items())]
    return {
        "version": version,
        "date": "2026-07-15T14:30:13Z",
        "config": [{"name": "http", "type": "object", "children": []}],
        "inputs": items("input", inputs),
        "outputs": items("output", outputs),
        "bloblang-functions": [{"name": "now", "status": "stable"}],
    }


FLOOR = json_full(
    "4.100.0",
    {"kafka": "stable", "generate": "stable", "old_thing": "beta"},
    {"kafka": "stable", "drop": "stable"},
)
NEWEST = json_full(
    "4.117.0",
    {"kafka": "deprecated", "generate": "stable", "kafka_franz": "deprecated", "new_thing": "experimental"},
    {"kafka": "deprecated", "drop": "stable"},
)


def run_gen(root: Path, *args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), *args],
        capture_output=True, text=True, timeout=120,
    )
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"stdout is not JSON: {proc.stdout!r} {proc.stderr!r}") from exc
    return proc.returncode, out


def snapshot(root: Path) -> dict[str, tuple[bytes, int]]:
    return {
        p.relative_to(root).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns)
        for p in root.rglob("*") if p.is_file() and ".cache" not in p.parts
    }


class TreeCase(unittest.TestCase):
    """A temporary repo: two pins, fake cached binaries, rpcn_check and one skill."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        tools = self.root / "tools"
        (tools / "shared" / "rpcn_check").mkdir(parents=True)
        (tools / "rpcn_versions.txt").write_text("# pins\n4.100.0\n4.117.0\n")
        self.check_file = self.root / CHECK_REL
        self.check_file.write_text(RPCN_CHECK_STUB)
        self.index = self.root / INDEX_REL
        skill = self.root / "skills" / "rpcn-test"
        skill.mkdir(parents=True)
        (skill / "shared.txt").write_text("rpcn_check/rpcn_check.py scripts/rpcn_check.py\n")
        self.copy = skill / "scripts" / "rpcn_check.py"
        self.skill_md = self.root / SKILL_REL
        self.skill_md.write_text(SKILL_MD)
        self.fake_binary("4.100.0", FLOOR)
        self.fake_binary("4.117.0", NEWEST)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def fake_binary(self, version: str, payload: dict) -> Path:
        folder = self.root / ".cache" / "rpcn" / version
        folder.mkdir(parents=True, exist_ok=True)
        data = folder / "list.json"
        data.write_text(json.dumps(payload))
        binary = folder / "redpanda-connect"
        binary.write_text(
            "#!/bin/sh\n"
            f'if [ "$1" = "list" ] && [ "$2" = "--format" ] && [ "$3" = "json-full" ]; then\n'
            f'  {CAT} "{data}"; exit 0\n'
            "fi\n"
            "exit 1\n"
        )
        binary.chmod(binary.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        return binary


class GenerateTest(TreeCase):
    def test_generate(self) -> None:
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        self.assertTrue(out["ok"])
        self.assertEqual((out["pin"], out["floor"]), ("4.117.0", "4.100.0"))
        index = json.loads(self.index.read_text())
        self.assertEqual(index["pin"], "4.117.0")
        self.assertEqual(index["floor"], "4.100.0")
        self.assertEqual(
            index["components"],
            {
                "bloblang-functions": {"now": "stable"},
                "inputs": {"generate": "stable", "kafka": "deprecated",
                           "kafka_franz": "deprecated", "new_thing": "experimental"},
                "outputs": {"drop": "stable", "kafka": "deprecated"},
            },
        )
        self.assertNotIn("config", index["components"])
        self.assertEqual(
            index["removed_since_floor"],
            {"bloblang-functions": [], "inputs": ["old_thing"], "outputs": []},
        )
        text = self.check_file.read_text()
        self.assertIn('REFS_VERSION: str | None = "4.117.0"  # the newest pin, written by tools/gen_refs.py\n', text)
        self.assertEqual(text.count("REFS_VERSION"), 1)
        self.assertIn("MIN_VERSION_STR", text)  # the rest of the file is untouched
        self.assertEqual(self.copy.read_bytes(), self.check_file.read_bytes())  # skills re-synced
        states = {f["path"]: f["state"] for f in out["files"]}
        self.assertEqual(states[INDEX_REL], "written")
        self.assertEqual(states[CHECK_REL], "written")
        self.assertEqual(states["skills/rpcn-test/scripts/rpcn_check.py"], "written")
        self.assertEqual(states[SKILL_REL], "written")
        self.assertEqual(self.skill_md.read_text(), stamped(SKILL_MD, "4.117.0"))

    def test_deterministic_bytes(self) -> None:
        run_gen(self.root)
        raw = self.index.read_bytes()
        self.assertTrue(raw.endswith(b"}\n"))
        self.assertNotIn(b"2026-07-15", raw)  # no timestamp
        self.assertNotIn(str(self.root).encode(), raw)  # no path
        index = json.loads(raw)
        self.assertEqual(raw, (json.dumps(index, indent=2, sort_keys=True) + "\n").encode())

    def test_twice_is_byte_identical_and_rewrites_nothing(self) -> None:
        run_gen(self.root)
        before = snapshot(self.root)
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual({f["state"] for f in out["files"]}, {"unchanged"})

    def test_existing_stamp_is_rewritten_in_place(self) -> None:
        # Another key after the stamp, and CRLF line ends: only the stamp's value changes.
        text = stamped(SKILL_MD, "4.100.0").replace(
            '  rpcn-refs-version: "4.100.0"\n', '  rpcn-refs-version: "4.100.0"\n  other: x\n',
        ).replace("\n", "\r\n")
        self.skill_md.write_bytes(text.encode())
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.skill_md.read_bytes(), text.replace('"4.100.0"', '"4.117.0"', 1).encode())

    def test_comment_inside_metadata_does_not_end_it(self) -> None:
        text = SKILL_MD.replace('metadata:\n', 'metadata:\n# a comment at column 0\n\n')
        self.skill_md.write_text(text)
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.skill_md.read_text(), stamped(text, "4.117.0"))
        # A second run finds the stamp past the comment and rewrites nothing.
        code, out = run_gen(self.root, "--check")
        self.assertEqual(code, 0, out)

    def test_skill_without_skill_md_is_skipped(self) -> None:
        self.skill_md.unlink()
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        self.assertNotIn(SKILL_REL, {f["path"] for f in out["files"]})
        self.assertFalse(self.skill_md.exists())

    def test_floor_equal_to_pin(self) -> None:
        (self.root / "tools" / "rpcn_versions.txt").write_text("4.117.0\n")
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        index = json.loads(self.index.read_text())
        self.assertEqual(index["floor"], "4.117.0")
        self.assertEqual(set(map(len, index["removed_since_floor"].values())), {0})


class CheckTest(TreeCase):
    def test_clean(self) -> None:
        run_gen(self.root)
        code, out = run_gen(self.root, "--check")
        self.assertEqual(code, 0, out)
        self.assertTrue(out["ok"])
        self.assertEqual({f["state"] for f in out["files"]}, {"ok"})

    def test_hand_edited_index(self) -> None:
        run_gen(self.root)
        edited = self.index.read_text().replace('"deprecated"', '"stable"', 1)
        self.index.write_text(edited)
        code, out = run_gen(self.root, "--check")
        self.assertEqual(code, 1, out)
        self.assertFalse(out["ok"])
        self.assertTrue(any(INDEX_REL in e for e in out["errors"]), out)
        self.assertFalse(any(CHECK_REL in e for e in out["errors"]), out)
        self.assertEqual(self.index.read_text(), edited)  # --check writes nothing

    def test_refs_version_differs(self) -> None:
        run_gen(self.root)
        edited = re.sub(r'"4\.117\.0"', '"4.116.0"', self.check_file.read_text())
        self.check_file.write_text(edited)
        code, out = run_gen(self.root, "--check")
        self.assertEqual(code, 1, out)
        self.assertTrue(any(CHECK_REL in e for e in out["errors"]), out)
        self.assertFalse(any(INDEX_REL in e for e in out["errors"]), out)
        self.assertEqual(self.check_file.read_text(), edited)

    def test_never_generated(self) -> None:
        code, out = run_gen(self.root, "--check")
        self.assertEqual(code, 1, out)
        self.assertFalse(self.index.exists())
        self.assertEqual(len(out["errors"]), 3, out)
        self.assertEqual(self.skill_md.read_text(), SKILL_MD)  # --check writes nothing

    def test_stale_skill_stamp(self) -> None:
        # The pin rolled, the stamps were not rewritten.
        run_gen(self.root)
        other = self.root / "skills" / "rpcn-design" / "SKILL.md"
        other.parent.mkdir(parents=True)
        other.write_text(stamped(SKILL_MD, "4.116.0"))
        old = stamped(SKILL_MD, "4.116.0")
        self.skill_md.write_text(old)
        code, out = run_gen(self.root, "--check")
        self.assertEqual(code, 1, out)
        self.assertFalse(out["ok"])
        for rel in (SKILL_REL, "skills/rpcn-design/SKILL.md"):
            self.assertTrue(any(rel in e for e in out["errors"]), out)
        self.assertFalse(any(INDEX_REL in e or CHECK_REL in e for e in out["errors"]), out)
        self.assertEqual(self.skill_md.read_text(), old)
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        code, out = run_gen(self.root, "--check")
        self.assertEqual(code, 0, out)

    def test_missing_skill_stamp(self) -> None:
        run_gen(self.root)
        self.skill_md.write_text(SKILL_MD)
        code, out = run_gen(self.root, "--check")
        self.assertEqual(code, 1, out)
        self.assertTrue(any(SKILL_REL in e for e in out["errors"]), out)


class EnvErrorTest(TreeCase):
    def assertNothingWritten(self, before: dict) -> None:
        self.assertEqual(snapshot(self.root), before)
        self.assertFalse(self.index.exists())

    def test_missing_newest_binary(self) -> None:
        shutil.rmtree(self.root / ".cache" / "rpcn" / "4.117.0")
        before = snapshot(self.root)
        for args in ((), ("--check",)):
            with self.subTest(args=args):
                code, out = run_gen(self.root, *args)
                self.assertEqual(code, 2, out)
                self.assertIn("4.117.0", out["errors"][0])
                self.assertIn("uv run tools/fetch_rpcn.py", out["errors"][0])
        self.assertNothingWritten(before)

    def test_missing_floor_binary(self) -> None:
        shutil.rmtree(self.root / ".cache" / "rpcn" / "4.100.0")
        before = snapshot(self.root)
        code, out = run_gen(self.root)
        self.assertEqual(code, 2, out)
        self.assertIn("4.100.0", out["errors"][0])
        self.assertIn("uv run tools/fetch_rpcn.py", out["errors"][0])
        self.assertNothingWritten(before)

    def test_stale_cache_version(self) -> None:
        self.fake_binary("4.117.0", json_full("4.116.0", {}, {}))
        before = snapshot(self.root)
        code, out = run_gen(self.root)
        self.assertEqual(code, 2, out)
        self.assertIn("4.116.0", out["errors"][0])
        self.assertNothingWritten(before)

    def test_bad_manifest_writes_nothing(self) -> None:
        (self.root / "skills" / "rpcn-test" / "shared.txt").write_text("nope.py scripts/nope.py\n")
        before = snapshot(self.root)
        code, out = run_gen(self.root)
        self.assertEqual(code, 2, out)
        self.assertIn("sync_shared", out["errors"][0])
        self.assertNothingWritten(before)

    def test_skill_md_without_metadata(self) -> None:
        self.skill_md.write_text(SKILL_MD.replace('metadata:\n  plugin-version: "0.1.0"\n', ""))
        before = snapshot(self.root)
        code, out = run_gen(self.root)
        self.assertEqual(code, 2, out)
        self.assertIn(SKILL_REL, out["errors"][0])
        self.assertIn("metadata", out["errors"][0])
        self.assertNothingWritten(before)

    def test_skill_md_without_plugin_version(self) -> None:
        self.skill_md.write_text(SKILL_MD.replace('  plugin-version: "0.1.0"\n', "  other: x\n"))
        before = snapshot(self.root)
        code, out = run_gen(self.root)
        self.assertEqual(code, 2, out)
        self.assertIn("plugin-version", out["errors"][0])
        self.assertNothingWritten(before)

    def test_no_refs_line(self) -> None:
        self.check_file.write_text("PLUGIN_VERSION = \"0.1.0\"\n")
        before = snapshot(self.root)
        code, out = run_gen(self.root)
        self.assertEqual(code, 2, out)
        self.assertIn("REFS_VERSION", out["errors"][0])
        self.assertNothingWritten(before)


def _real_binaries() -> list[str]:
    raw = os.environ.get("RPCN_TEST_BINARIES", "")
    return [os.path.abspath(p) for p in raw.split(os.pathsep) if p.strip()]


def _version_of(binary: str) -> str:
    proc = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=30)
    m = re.search(r"^\s*Version:\s*v?(\S+)\s*$", proc.stdout + proc.stderr, re.MULTILINE)
    assert m, f"{binary} --version printed no Version line"
    return m.group(1)


def _key(version: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", version)[:3])


@unittest.skipUnless(
    _real_binaries(),
    "real-pin test skipped: set RPCN_TEST_BINARIES to binary paths (see tools/fetch_rpcn.py)",
)
class RealPinTest(unittest.TestCase):
    """gen_refs on the real binaries in RPCN_TEST_BINARIES, in a temporary tree."""

    def test_real_pins(self) -> None:
        versions = sorted({_version_of(b): b for b in _real_binaries()}.items(), key=lambda kv: _key(kv[0]))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tools" / "shared" / "rpcn_check").mkdir(parents=True)
            (root / "tools" / "rpcn_versions.txt").write_text("".join(f"{v}\n" for v, _ in versions))
            (root / CHECK_REL).write_text(RPCN_CHECK_STUB)
            (root / "skills").mkdir()
            for version, binary in versions:
                folder = root / ".cache" / "rpcn" / version
                folder.mkdir(parents=True)
                (folder / "redpanda-connect").symlink_to(binary)
            code, out = run_gen(root)
            self.assertEqual(code, 0, out)
            first = (root / INDEX_REL).read_bytes()
            code, out = run_gen(root, "--check")
            self.assertEqual(code, 0, out)
            run_gen(root)
            self.assertEqual((root / INDEX_REL).read_bytes(), first)

            index = json.loads(first)
            self.assertEqual(index["pin"], versions[-1][0])
            self.assertEqual(index["floor"], versions[0][0])
            for category in ("inputs", "outputs", "processors", "caches", "bloblang-methods"):
                self.assertIn(category, index["components"])
            self.assertEqual(index["components"]["inputs"]["kafka"], "deprecated")
            self.assertEqual(index["components"]["inputs"]["kafka_franz"], "deprecated")
            self.assertEqual(index["components"]["inputs"]["generate"], "stable")

            # The same pins as this repo give the committed index byte for byte.
            repo_versions = fetch_rpcn.read_versions(REPO_ROOT / "tools" / "rpcn_versions.txt")
            if (repo_versions[0], repo_versions[-1]) == (versions[0][0], versions[-1][0]):
                self.assertEqual(first, (REPO_ROOT / INDEX_REL).read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
