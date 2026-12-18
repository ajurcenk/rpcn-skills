# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Unit tests for tools/gen_refs.py, run against temporary repo trees.

Run: uv run tools/tests/test_gen_refs.py
The fake binaries are shell scripts printing fixed `list --format json-full`
output, and the source index is built from fixture tarballs made in setUp
(through --source-dir), so the tests are fast and offline. The real-pin test runs only when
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
import tarfile
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "gen_refs.py"
REPO_ROOT = SCRIPT.parent.parent
INDEX_REL = "tools/shared/generated/components.json"
SOURCE_REL = "tools/shared/generated/source-index.json"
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


APACHE = (
    "// Copyright 2025 Redpanda Data, Inc.\n//\n"
    "// Licensed under the Apache License, Version 2.0 (the \"License\");\n"
)
RCL = (
    "// Copyright 2025 Redpanda Data, Inc.\n//\n"
    "// Licensed as a Redpanda Enterprise file under the Redpanda Community\n"
    "// License (the \"License\"); you may not use this file except in compliance\n"
)
# The fixture repos: every component FLOOR and NEWEST list, plus the decoys.
CONNECT_FILES = {
    "go.mod": (
        "module github.com/redpanda-data/connect/v4\n\ngo 1.24\n\nrequire (\n"
        "\tgithub.com/other/thing v1.2.3\n"
        "\tgithub.com/redpanda-data/benthos/v4 v4.50.0\n)\n"
    ),
    # A nested go.mod that requires another benthos: only the root one counts.
    "cmd/tools/go.mod": "module x\n\nrequire github.com/redpanda-data/benthos/v4 v4.1.0\n",
    "internal/impl/kafka/input_kafka.go": APACHE + (
        "\npackage kafka\n\nfunc init() {\n"
        "\tservice.MustRegisterBatchInput(\"kafka\", spec(), ctor)\n}\n"
    ),
    "internal/impl/kafka/output_kafka.go": APACHE + (
        "\npackage kafka\n\nfunc init() {\n"
        "\terr := service.RegisterBatchOutput(\"kafka\", spec(), ctor)\n}\n"
    ),
    "internal/impl/kafka/input_kafka_franz.go": RCL + (
        "\npackage kafka\n\nfunc init() {\n"
        "\tservice.MustRegisterBatchInput(\n\t\t\"kafka_franz\",\n\t\tspec(), ctor)\n}\n"
    ),
    # The clash: connect and benthos both register outputs/drop; connect wins.
    "internal/impl/pure/output_drop.go": APACHE + (
        "\npackage pure\n\nfunc init() {\n\tservice.MustRegisterOutput(\"drop\", spec(), ctor)\n}\n"
    ),
    # A build-tagged pair: the `wasm` file sorts first and is skipped; `!wasm` stays.
    "internal/impl/thing/input_new_thing.go": (
        "//go:build wasm\n\npackage thing\n\nfunc init() {\n"
        "\tservice.MustRegisterInput(\"new_thing\", spec(), ctor)\n}\n"
    ),
    "internal/impl/thing/input_new_thing_native.go": (
        "//go:build !wasm\n\npackage thing\n\nfunc init() {\n"
        "\tservice.MustRegisterInput(\"new_thing\", spec(), ctor)\n}\n"
    ),
    # A template, indexed by its .tmpl.yaml.
    "internal/impl/tmpl/old_thing.tmpl.yaml": "name: old_thing\ntype: input\nstatus: beta\nmapping: 'root = {}'\n",
    # Decoys that sort first and must never be indexed.
    "config/template_examples/input_old_thing.tmpl.yaml": "name: old_thing\ntype: input\n",
    "internal/aaa_test.go": "package internal\n\nfunc init() { service.MustRegisterInput(\"generate\", s, c) }\n",
    "internal/testdata/input_generate.go": "package x\n\nfunc init() { service.MustRegisterInput(\"generate\", s, c) }\n",
}
BENTHOS_FILES = {
    "go.mod": "module github.com/redpanda-data/benthos/v4\n",
    "internal/impl/pure/input_generate.go": (
        "package pure\n\nfunc init() {\n\tservice.MustRegisterInput(`generate`, spec(), ctor)\n}\n"
    ),
    "internal/impl/pure/output_drop.go": (
        "package pure\n\nfunc init() {\n\tservice.MustRegisterOutput(\"drop\", spec(), ctor)\n}\n"
    ),
}
# What the fixture repos give for a pin listing NEWEST.
NEWEST_SOURCE = {
    "inputs": {
        "generate": {"repo": "benthos", "path": "internal/impl/pure/input_generate.go"},
        "kafka": {"repo": "connect", "path": "internal/impl/kafka/input_kafka.go"},
        "kafka_franz": {"repo": "connect", "path": "internal/impl/kafka/input_kafka_franz.go"},
        "new_thing": {"repo": "connect", "path": "internal/impl/thing/input_new_thing_native.go"},
    },
    "outputs": {
        "drop": {"repo": "connect", "path": "internal/impl/pure/output_drop.go"},
        "kafka": {"repo": "connect", "path": "internal/impl/kafka/output_kafka.go"},
    },
}


def write_tarball(dest: Path, top: str, files: dict[str, str]) -> Path:
    """A tarball with one top folder, as codeload serves it."""
    staging = dest.with_suffix(".d")
    for rel, text in files.items():
        f = staging / top / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    with tarfile.open(dest, "w:gz") as tar:
        tar.add(staging / top, arcname=top)
    shutil.rmtree(staging)
    return dest


def write_tree(dest: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        f = dest / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    return dest


def source_arg(root: Path) -> list[str]:
    """--source-dir for the fixture tarballs under <root>/.cache/src, when there."""
    src = root / ".cache" / "src"
    connect, benthos = src / "connect.tar.gz", src / "benthos.tar.gz"
    if connect.is_file() and benthos.is_file():
        return ["--source-dir", f"connect={connect},benthos={benthos}"]
    return []


def run_gen(root: Path, *args: str, env: dict | None = None) -> tuple[int, dict]:
    if "--check" not in args and "--source-dir" not in args:
        args = (*args, *source_arg(root))
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), *args],
        capture_output=True, text=True, timeout=120, env=env,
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
        self.source = self.root / SOURCE_REL
        src = self.root / ".cache" / "src"  # under .cache, so snapshot() ignores it
        src.mkdir(parents=True)
        self.connect_tgz = write_tarball(src / "connect.tar.gz", "connect-4.117.0", CONNECT_FILES)
        self.benthos_tgz = write_tarball(src / "benthos.tar.gz", "benthos-4.50.0", BENTHOS_FILES)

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
        self.assertEqual(states[SOURCE_REL], "written")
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
        self.assertEqual(len(out["errors"]), 4, out)
        self.assertTrue(any(SOURCE_REL in e and "missing" in e for e in out["errors"]), out)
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


class SourceIndexTest(TreeCase):
    """generated/source-index.json: every pin, from the fixture repos (AD-11, AD-16)."""

    def source_index(self) -> dict:
        return json.loads(self.source.read_text())

    def test_index_shape_and_rules(self) -> None:
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        index = self.source_index()
        self.assertEqual(set(index), {"schema", "generated_by", "pins"})
        self.assertEqual((index["schema"], index["generated_by"]), (1, "tools/gen_refs.py"))
        self.assertEqual(sorted(index["pins"]), ["4.100.0", "4.117.0"])
        newest = index["pins"]["4.117.0"]
        self.assertEqual(newest["connect_tag"], "v4.117.0")
        self.assertEqual(newest["benthos_version"], "4.50.0")  # the root go.mod, not cmd/tools/go.mod
        # Bloblang is never indexed; the clash goes to connect; the `wasm` file is
        # skipped for its `!wasm` twin; _test.go and testdata never count.
        self.assertEqual(newest["components"], NEWEST_SOURCE)
        floor = index["pins"]["4.100.0"]
        self.assertEqual(floor["connect_tag"], "v4.100.0")
        # The template by its .tmpl.yaml, never the template_examples decoy.
        self.assertEqual(floor["components"]["inputs"]["old_thing"],
                         {"repo": "connect", "path": "internal/impl/tmpl/old_thing.tmpl.yaml"})
        self.assertNotIn("new_thing", floor["components"]["inputs"])  # only what that pin lists

    def test_a_rebuild_never_keeps_an_old_entry(self) -> None:
        # Story 9.3: each run rebuilds every pin from its own source, so a path
        # that is gone at a tag can't survive in the index.
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        index = self.source_index()
        index["pins"]["4.117.0"]["components"]["inputs"]["kafka"] = {"repo": "connect", "path": "gone/old_path.go"}
        self.source.write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        self.assertNotIn("gone/old_path.go", self.source.read_text())
        self.assertEqual(self.source_index()["pins"]["4.117.0"]["components"], NEWEST_SOURCE)

    def test_a_roll_drops_the_old_pins_entries(self) -> None:
        # Story 9.3: an index carried across a roll keeps nothing of the old pin.
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        index = self.source_index()
        index["pins"]["4.100.0"]["components"]["inputs"]["kafka"] = {"repo": "connect", "path": "gone/floor_path.go"}
        self.source.write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")
        (self.root / "tools" / "rpcn_versions.txt").write_text("# pins\n4.100.0\n4.118.0\n")
        self.fake_binary("4.118.0", dict(NEWEST, version="4.118.0"))
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        rolled = self.source_index()
        self.assertEqual(sorted(rolled["pins"]), ["4.100.0", "4.118.0"])
        self.assertNotIn("gone/floor_path.go", self.source.read_text())
        self.assertEqual(rolled["pins"]["4.118.0"]["components"], NEWEST_SOURCE)

    def test_gaps_on_every_pin_are_named_at_once(self) -> None:
        # Story 9.3: the decision names every missing component, so a gap on
        # one pin does not hide a gap on another.
        for version, payload in (("4.100.0", FLOOR), ("4.117.0", NEWEST)):
            ghosted = json.loads(json.dumps(payload))
            ghosted["inputs"].append({"name": "ghost", "status": "beta"})
            self.fake_binary(version, ghosted)
        before = snapshot(self.root)
        code, out = run_gen(self.root)
        self.assertEqual(code, 2, out)
        self.assertEqual(out["source_gaps"], [{"pin": "4.100.0", "missing": ["inputs/ghost"]},
                                              {"pin": "4.117.0", "missing": ["inputs/ghost"]}])
        self.assertEqual(snapshot(self.root), before)

    def test_a_gap_is_reported_with_its_components(self) -> None:
        # Story 9.3: pin_roll reads `source_gaps` to fail the roll with its own state.
        import gen_refs  # noqa: E402
        go_mod = b"module c\n\nrequire github.com/redpanda-data/benthos/v4 v4.50.0\n"
        with self.assertRaises(gen_refs.SourceGapError) as ctx:
            gen_refs.build_pin_entry("4.117.0", {"inputs": {"ghost": "beta"}}, {"go.mod": go_mod}, {})
        self.assertEqual(ctx.exception.gaps, [{"pin": "4.117.0", "missing": ["inputs/ghost"]}])
        self.assertIsInstance(ctx.exception, gen_refs.GenError)  # still exit 2 for gen_refs itself

    def test_deterministic_bytes(self) -> None:
        run_gen(self.root)
        raw = self.source.read_bytes()
        self.assertNotIn(str(self.root).encode(), raw)
        self.assertEqual(raw, (json.dumps(json.loads(raw), indent=2, sort_keys=True) + "\n").encode())
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.source.read_bytes(), raw)

    def test_checkout_folders_give_the_same_bytes(self) -> None:
        run_gen(self.root)
        tarred = self.source.read_bytes()
        connect = write_tree(self.root / ".cache" / "co" / "connect", CONNECT_FILES)
        benthos = write_tree(self.root / ".cache" / "co" / "benthos", BENTHOS_FILES)
        self.source.unlink()
        code, out = run_gen(self.root, "--source-dir", f"connect={connect},benthos={benthos}")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.source.read_bytes(), tarred)

    def test_per_pin_source_dir(self) -> None:
        other = dict(CONNECT_FILES)
        other["go.mod"] = other["go.mod"].replace("v4.50.0", "v4.49.2")
        floor_connect = write_tarball(self.root / ".cache" / "src" / "floor.tar.gz", "connect-4.100.0", other)
        code, out = run_gen(
            self.root,
            "--source-dir", f"4.100.0:connect={floor_connect},benthos={self.benthos_tgz}",
            "--source-dir", f"connect={self.connect_tgz},benthos={self.benthos_tgz}",
        )
        self.assertEqual(code, 0, out)
        pins = self.source_index()["pins"]
        self.assertEqual((pins["4.100.0"]["benthos_version"], pins["4.117.0"]["benthos_version"]),
                         ("4.49.2", "4.50.0"))

    def test_listed_component_with_no_entry_exits_2(self) -> None:
        payload = json.loads(json.dumps(NEWEST))
        payload["inputs"].append({"name": "ghost", "status": "beta", "type": "input", "config": {}})
        payload["caches"] = [{"name": "nowhere", "status": "stable", "type": "cache", "config": {}}]
        self.fake_binary("4.117.0", payload)
        before = snapshot(self.root)
        code, out = run_gen(self.root)
        self.assertEqual(code, 2, out)
        self.assertIn("inputs/ghost", out["errors"][0])
        self.assertIn("caches/nowhere", out["errors"][0])
        self.assertEqual(snapshot(self.root), before)  # nothing written

    def test_no_benthos_in_go_mod_exits_2(self) -> None:
        files = dict(CONNECT_FILES, **{"go.mod": "module x\n"})
        write_tarball(self.connect_tgz, "connect-4.117.0", files)
        code, out = run_gen(self.root)
        self.assertEqual(code, 2, out)
        self.assertIn("benthos/v4", out["errors"][0])

    def test_generate_without_sources_needs_network(self) -> None:
        # No --source-dir and no network (a proxy that refuses): exit 2, nothing written.
        before = snapshot(self.root)
        env = dict(os.environ, https_proxy="http://127.0.0.1:9", HTTPS_PROXY="http://127.0.0.1:9", no_proxy="", NO_PROXY="")
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(self.root)],
            capture_output=True, text=True, timeout=120, env=env,
        )
        self.assertEqual(proc.returncode, 2, proc.stdout)
        out = json.loads(proc.stdout)
        self.assertIn("codeload.github.com/redpanda-data/connect/tar.gz/refs/tags/v4.100.0", out["errors"][0])
        self.assertEqual(snapshot(self.root), before)

    def test_bad_source_dir_is_a_usage_error(self) -> None:
        for args in (
            ("--source-dir", f"connect={self.connect_tgz}"),
            ("--source-dir", f"connect={self.connect_tgz},other=x"),
            ("--check", "--source-dir", f"connect={self.connect_tgz},benthos={self.benthos_tgz}"),
        ):
            with self.subTest(args=args):
                proc = subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.root), *args],
                                      capture_output=True, text=True, timeout=60)
                self.assertEqual(proc.returncode, 2, proc.stderr)
                self.assertIn("--source-dir", proc.stderr)
                self.assertFalse(self.source.exists())

    def test_source_dir_for_an_unknown_pin_is_a_usage_error(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(self.root),
             "--source-dir", f"4.999.0:connect={self.connect_tgz},benthos={self.benthos_tgz}",
             "--source-dir", f"connect={self.connect_tgz},benthos={self.benthos_tgz}"],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("4.999.0", proc.stderr)
        self.assertIn("rpcn_versions.txt", proc.stderr)
        self.assertFalse(self.source.exists())

    def test_download_errors_are_gen_errors(self) -> None:
        # A URL with no scheme (ValueError) and a broken reply (http.client.HTTPException)
        # are the download's exit 2, never a traceback.
        sys.path.insert(0, str(SCRIPT.parent))
        import http.client
        from unittest import mock
        import gen_refs
        dest = self.root / ".cache" / "dl.tgz"
        with self.assertRaises(gen_refs.GenError) as ctx:
            gen_refs._download("no-scheme/connect.tar.gz", dest)
        self.assertIn("no-scheme/connect.tar.gz", str(ctx.exception))
        with mock.patch.object(gen_refs.urllib.request, "urlopen",
                               side_effect=http.client.RemoteDisconnected("closed")):
            with self.assertRaises(gen_refs.GenError) as ctx:
                gen_refs._download("https://codeload.invalid/x.tar.gz", dest)
        self.assertIn("RemoteDisconnected", str(ctx.exception))

    def test_missing_source_dir_exits_2(self) -> None:
        code, out = run_gen(self.root, "--source-dir", f"connect={self.root / 'nope.tgz'},benthos={self.benthos_tgz}")
        self.assertEqual(code, 2, out)
        self.assertIn("nope.tgz", out["errors"][0])


class SourceIndexCheckTest(TreeCase):
    """--check never reads source: pins, each pin's `list`, and the entries' shape."""

    def setUp(self) -> None:
        super().setUp()
        code, out = run_gen(self.root)
        self.assertEqual(code, 0, out)
        # --check must not need the sources at all.
        shutil.rmtree(self.root / ".cache" / "src")

    def edit(self, change) -> None:
        index = json.loads(self.source.read_text())
        change(index)
        self.source.write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")

    def assertDrift(self, *needles: str) -> dict:
        code, out = run_gen(self.root, "--check")
        self.assertEqual(code, 1, out)
        self.assertFalse(out["ok"])
        source_errors = [e for e in out["errors"] if SOURCE_REL in e]
        self.assertTrue(source_errors, out)
        for needle in needles:
            self.assertTrue(any(needle in e for e in source_errors), (needle, out))
        self.assertEqual({f["state"] for f in out["files"] if f["path"] != SOURCE_REL}, {"ok"})
        return out

    def test_clean_and_offline(self) -> None:
        env = dict(os.environ, https_proxy="http://127.0.0.1:9", HTTPS_PROXY="http://127.0.0.1:9")
        code, out = run_gen(self.root, "--check", env=env)
        self.assertEqual(code, 0, out)
        self.assertIn({"path": SOURCE_REL, "state": "ok"}, out["files"])

    def test_pins_differ_from_versions_file(self) -> None:
        self.edit(lambda i: i["pins"].pop("4.100.0"))
        self.assertDrift("tools/rpcn_versions.txt")

    def test_list_gained_a_component(self) -> None:
        payload = json.loads(json.dumps(NEWEST))
        payload["outputs"].append({"name": "fresh", "status": "beta", "type": "output", "config": {}})
        self.fake_binary("4.117.0", payload)
        code, out = run_gen(self.root, "--check")
        self.assertEqual(code, 1, out)
        self.assertTrue(any(SOURCE_REL in e and "outputs not indexed: fresh" in e for e in out["errors"]), out)

    def test_indexed_but_not_listed(self) -> None:
        self.edit(lambda i: i["pins"]["4.117.0"]["components"]["inputs"].update(
            gone={"repo": "connect", "path": "internal/gone.go"}))
        self.assertDrift("not in `list`: gone")

    def test_malformed_entries(self) -> None:
        for bad in ({"repo": "elsewhere", "path": "a.go"}, {"repo": "connect", "path": "../a.go"},
                    {"repo": "connect", "path": "/abs/a.go"}, {"repo": "connect", "path": "a_test.go"},
                    {"repo": "connect", "path": "README.md"},
                    {"repo": "connect", "path": "config/template_examples/x.tmpl.yaml"},
                    {"repo": "connect", "path": "a.go", "extra": 1}):
            with self.subTest(entry=bad):
                saved = self.source.read_bytes()
                self.edit(lambda i: i["pins"]["4.117.0"]["components"]["inputs"].update(kafka=bad))
                self.assertDrift("inputs/kafka has a malformed entry")
                self.source.write_bytes(saved)

    def test_wrong_tag_and_benthos_version(self) -> None:
        def change(i: dict) -> None:
            i["pins"]["4.117.0"]["connect_tag"] = "main"
            i["pins"]["4.117.0"]["benthos_version"] = "v4.50.0"
        self.edit(change)
        self.assertDrift("connect_tag", "benthos_version")

    def test_hand_formatted(self) -> None:
        self.source.write_text(json.dumps(json.loads(self.source.read_text())))
        self.assertDrift("canonical form")

    def test_malformed_pin_entry(self) -> None:
        for bad in (None, [], "v4.117.0"):
            with self.subTest(entry=bad):
                saved = self.source.read_bytes()
                self.edit(lambda i: i["pins"].update({"4.117.0": bad}))
                self.assertDrift("pin 4.117.0: malformed pin entry")
                self.source.write_bytes(saved)

    def test_not_json(self) -> None:
        self.source.write_text("{")
        self.assertDrift("not valid JSON")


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


def write_real_sources(root: Path, binaries: list[str]) -> None:
    """Fixture tarballs under <root>/.cache/src whose connect repo registers every
    component the binaries list (one Go file per category)."""
    sys.path.insert(0, str(SCRIPT.parent / "shared" / "rpcn_check"))
    import rpcn_check  # noqa: PLC0415
    kind_for = {}
    for kind, category in rpcn_check.REGISTER_KINDS.items():
        kind_for.setdefault(category, kind)
    names: dict[str, set[str]] = {}
    for binary in binaries:
        listed = json.loads(subprocess.run([binary, "list", "--format", "json-full"], capture_output=True,
                                           text=True, timeout=120, check=True).stdout)
        for category, items in listed.items():
            if category in kind_for and isinstance(items, list):
                names.setdefault(category, set()).update(i["name"] for i in items if isinstance(i, dict))
    files = {"go.mod": "module m\n\nrequire github.com/redpanda-data/benthos/v4 v4.50.0\n"}
    for category, found in names.items():
        calls = "".join(f'\tservice.MustRegister{kind_for[category]}("{n}", s, c)\n' for n in sorted(found))
        files[f"internal/all_{category}.go"] = f"package all\n\nfunc init() {{\n{calls}}}\n"
    src = root / ".cache" / "src"
    src.mkdir(parents=True, exist_ok=True)
    write_tarball(src / "connect.tar.gz", "connect-x", files)
    write_tarball(src / "benthos.tar.gz", "benthos-x", {"go.mod": "module b\n"})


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
            # Offline: a fixture connect repo registering every component the
            # real binaries list, so the source index builds without a download.
            write_real_sources(root, [b for _, b in versions])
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
            # The committed source index matches these binaries' `list`, offline.
            if repo_versions == [v for v, _ in versions]:
                shutil.copyfile(REPO_ROOT / SOURCE_REL, root / SOURCE_REL)
                code, out = run_gen(root, "--check")
                self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
