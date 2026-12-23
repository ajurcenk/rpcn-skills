# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Unit tests for tools/release.py, one per row of the story's I/O matrix and a few more.

Run: uv run tools/tests/test_release.py
Each test builds a temporary git checkout with a bare `origin`, holding a
minimal copy of this repo (plugin.json, the three skills, tools/shared/ with
rpcn_check.py, its test sources and the index, retired.toml, the clash list). git runs for
real, with the user's global config ignored; `gh` is a fake that answers
`gh run list` from the test's CI state. Nothing leaves the temporary folder.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
REPO_ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import eval_record  # noqa: E402
import release  # noqa: E402

GIT_ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "release-test", "GIT_AUTHOR_EMAIL": "release-test@example.invalid",
    "GIT_COMMITTER_NAME": "release-test", "GIT_COMMITTER_EMAIL": "release-test@example.invalid",
    "GIT_TERMINAL_PROMPT": "0",
}
SKILLS = ("rpcn-author", "rpcn-design", "rpcn-explain", "rpcn-test")
COPIES = [f"skills/{s}/scripts/rpcn_check.py" for s in SKILLS]
SKILL_MDS = [f"skills/{s}/SKILL.md" for s in SKILLS]
STAMPED = sorted([release.PLUGIN_JSON_REL, release.RPCN_CHECK_REL, *SKILL_MDS, *COPIES])


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(["git", *args], cwd=cwd, env=GIT_ENV, capture_output=True, text=True, check=False)
    if check and p.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {p.stderr}")
    return p


class Repo(unittest.TestCase):
    """A clean, pushed main whose newest CI run is green for HEAD."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.origin = base / "origin.git"
        self.root = base / "work"
        self.root.mkdir()
        ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "tests")
        shutil.copytree(REPO_ROOT / "skills", self.root / "skills", ignore=ignore)
        shutil.copytree(REPO_ROOT / "tools" / "shared", self.root / "tools" / "shared", ignore=ignore)
        # The facts rule reads the rpcn_check test names a Proof cites (story 7):
        # copy the test sources, not their fixtures.
        tests = self.root / "tools" / "shared" / "rpcn_check" / "tests"
        tests.mkdir()
        for src in (REPO_ROOT / "tools" / "shared" / "rpcn_check" / "tests").glob("*.py"):
            shutil.copy2(src, tests / src.name)
        shutil.copytree(REPO_ROOT / ".claude-plugin", self.root / ".claude-plugin")
        for rel in ("retired.toml", "tools/clash-list.txt", ".gitignore"):
            shutil.copy2(REPO_ROOT / rel, self.root / rel)
        git(base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "commit.gpgsign", "false")
        git(self.root, "config", "tag.gpgsign", "false")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "base")
        git(self.root, "remote", "add", "origin", str(self.origin))
        git(self.root, "push", "-q", "-u", "origin", "main")
        self.ci = {"status": "completed", "conclusion": "success", "headSha": self.head()}
        self.gh_calls: list[list[str]] = []
        self.fail_tag = False

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def head(self) -> str:
        return git(self.root, "rev-parse", "HEAD").stdout.strip()

    def runner(self, args: list[str]) -> release.Proc:
        if args[0] == "gh":
            self.gh_calls.append(args)
            if args[1:] == ["--version"]:
                return release.Proc(0, "gh version 2.0.0\n")
            if args[1:3] == ["run", "list"]:
                run = {"databaseId": 1, "url": "https://example.invalid/runs/1", **self.ci}
                return release.Proc(0, json.dumps([run]))
            return release.Proc(1, "", f"unexpected gh call {args}")
        if self.fail_tag and args[:2] == ["git", "tag"] and "-a" in args:
            return release.Proc(128, "", "fatal: simulated tag failure")
        p = subprocess.run(args, cwd=self.root, env=GIT_ENV, capture_output=True, text=True, check=False)
        return release.Proc(p.returncode, p.stdout, p.stderr)

    def run_step(self, step: str, version: str, **kw) -> tuple[dict, int]:
        return release.run(self.root, step, version, runner=self.runner, **kw)

    def snapshot(self) -> dict[str, bytes]:
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file() and ".git" not in p.parts}

    def status(self) -> str:
        return git(self.root, "status", "--porcelain", "--untracked-files=all").stdout

    def write_record(self, full_hash: str | None = None, passed: bool = True, mode: str | None = None,
                     date: str = "2026-12-04", schema: int = 1) -> str:
        full = full_hash or eval_record.skills_hash(self.root)
        if schema == 1:  # the old name, with no mode
            path = eval_record.results_dir(self.root) / f"{date}-{full[:12]}.json"
        else:
            path = eval_record.record_path(self.root, date, full, mode or "full")
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"schema": schema, "skills_hash": full, "passed": passed}
        if mode is not None:
            data["mode"] = mode
        if schema == 2:
            hashes = eval_record.skill_hashes(self.root)
            data.update(mode=mode or "full", skill_hashes=hashes, covers=hashes, scenarios=[],
                        descriptions_hash=eval_record.descriptions_hash(self.root))
        path.write_text(json.dumps(data) + "\n")
        return path.relative_to(self.root).as_posix()

    def commit_and_push(self, msg: str) -> None:
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", msg)
        git(self.root, "push", "-q", "origin", "main")
        self.ci["headSha"] = self.head()

    def assertRefused(self, result: dict, code: int, *needles: str) -> None:
        self.assertEqual(code, 1, result)
        self.assertFalse(result["ok"])
        text = " ".join(result["errors"])
        for needle in needles:
            self.assertIn(needle, text)


class Prepare(Repo):
    def test_prepare_stamps_and_commits_nothing(self) -> None:
        before = self.snapshot()
        head = self.head()
        result, code = self.run_step("prepare", "0.2.0")
        self.assertEqual(code, 0, result)
        self.assertEqual(result["files"], STAMPED)
        self.assertEqual(result["commit"], None)
        self.assertIn("uv run tools/run_evals.py", result["message"])
        self.assertEqual(self.head(), head)
        self.assertEqual(json.loads((self.root / release.PLUGIN_JSON_REL).read_text())["version"], "0.2.0")
        for rel in [release.RPCN_CHECK_REL, *COPIES]:
            self.assertIn('PLUGIN_VERSION = "0.2.0"\n', (self.root / rel).read_text())
        # gen_refs' stamp is the index's pin, and prepare leaves it untouched.
        pin = json.loads((self.root / "tools/shared/generated/components.json").read_text())["pin"]
        for rel in SKILL_MDS:
            text = (self.root / rel).read_text()
            self.assertIn('  plugin-version: "0.2.0"\n', text)
            self.assertIn(f'  rpcn-refs-version: "{pin}"\n', text)
        # Byte-preserving: exactly one line differs in each stamped file.
        after = self.snapshot()
        for rel in STAMPED:
            old, new = before[rel].decode().splitlines(True), after[rel].decode().splitlines(True)
            self.assertEqual(len(old), len(new), rel)
            self.assertEqual(sum(a != b for a, b in zip(old, new)), 1, rel)
        self.assertEqual({k for k in after if before.get(k) != after[k]}, set(STAMPED))
        self.assertEqual(before["retired.toml"], after["retired.toml"])
        report, vcode = release.validate_skills.run(self.root)
        self.assertEqual(vcode, 0, report)

    def test_dirty_tree_refused(self) -> None:
        (self.root / "notes.txt").write_text("untracked\n")
        before = self.snapshot()
        result, code = self.run_step("prepare", "0.2.0")
        self.assertRefused(result, code, "not clean", "notes.txt")
        self.assertEqual(self.snapshot(), before)

    def test_other_branch_refused(self) -> None:
        git(self.root, "checkout", "-q", "-b", "feature")
        result, code = self.run_step("prepare", "0.2.0")
        self.assertRefused(result, code, "'feature', not 'main'")

    def test_head_not_origin_main_refused(self) -> None:
        (self.root / "retired.toml").write_text((self.root / "retired.toml").read_text() + "# local\n")
        git(self.root, "commit", "-q", "-am", "local only")
        self.ci["headSha"] = self.head()
        result, code = self.run_step("prepare", "0.2.0")
        self.assertRefused(result, code, "is not origin/main")

    def test_red_ci_refused(self) -> None:
        for ci, needle in (
            ({"status": "completed", "conclusion": "failure"}, "concluded 'failure'"),
            ({"status": "in_progress", "conclusion": ""}, "still in_progress"),
            ({"headSha": "f" * 40}, "is for ffffffffffff"),
        ):
            with self.subTest(ci=ci):
                saved = dict(self.ci)
                self.ci.update(ci)
                result, code = self.run_step("prepare", "0.2.0")
                self.assertRefused(result, code, needle)
                self.ci = saved
        self.assertEqual(self.status(), "")
        listed = [c for c in self.gh_calls if c[1:3] == ["run", "list"]][0]
        self.assertIn("ci.yml", listed)
        self.assertIn("main", listed)

    def test_tagged_or_not_newer_refused(self) -> None:
        git(self.root, "tag", "v0.2.0")
        result, code = self.run_step("prepare", "0.2.0")
        self.assertRefused(result, code, "tag v0.2.0 already exists locally")
        git(self.root, "tag", "-d", "v0.2.0")
        # A tag only on origin, on a commit `git fetch` does not follow (so it stays remote-only).
        git(self.root, "checkout", "-q", "-b", "side")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "side")
        git(self.root, "tag", "v0.2.0")
        git(self.root, "push", "-q", "origin", "v0.2.0")
        git(self.root, "checkout", "-q", "main")
        git(self.root, "branch", "-q", "-D", "side")
        git(self.root, "tag", "-d", "v0.2.0")
        result, code = self.run_step("prepare", "0.2.0")
        self.assertRefused(result, code, "tag v0.2.0 already exists on origin")
        for version in ("0.1.0", "0.0.9"):
            result, code = self.run_step("prepare", version)
            self.assertRefused(result, code, f"{version} is not newer than")
        for version in ("0.2", "0.2.0\n", "v0.2.0"):
            result, code = self.run_step("prepare", version)
            self.assertRefused(result, code, "is not X.Y.Z")
        self.assertEqual(self.status(), "")

    def test_validator_failure_restores_files(self) -> None:
        # Green at HEAD: the stamp's value sits on a continuation line, which YAML reads as
        # "0.1.0". The writer replaces only the key line, leaving `"0.1.0"` dangling after
        # the new value, so the frontmatter no longer parses: only the stamp turns it red.
        path = self.root / SKILL_MDS[SKILLS.index("rpcn-test")]
        text = path.read_text()
        path.write_text(text.replace('  plugin-version: "0.1.0"\n', '  plugin-version:\n    "0.1.0"\n', 1))
        self.commit_and_push("stamp value on a continuation line")
        green, vcode = release.validate_skills.run(self.root)
        self.assertEqual(vcode, 0, green)
        before = self.snapshot()
        result, code = self.run_step("prepare", "0.2.0")
        self.assertRefused(result, code, "validator exited 1", "rpcn-test")
        self.assertIn("restored", result["message"])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.status(), "")

    def test_injected_validator_failure_restores_files(self) -> None:
        before = self.snapshot()
        result, code = self.run_step("prepare", "0.2.0",
                                     validate=lambda root: ({"errors": ["boom"]}, 1))
        self.assertRefused(result, code, "boom")
        self.assertEqual(self.snapshot(), before)

    def test_missing_git_or_gh_is_setup_error(self) -> None:
        def no_gh(args: list[str]) -> release.Proc:
            if args[0] == "gh":
                return release.Proc(127, "", "No such file or directory: 'gh'")
            return self.runner(args)
        result, code = release.run(self.root, "prepare", "0.2.0", runner=no_gh)
        self.assertEqual(code, 2, result)
        self.assertIn("`gh` cannot run", result["errors"][0])

    def test_root_inside_another_checkout_is_setup_error(self) -> None:
        inner = self.root / "skills"
        result, code = release.run(inner, "prepare", "0.2.0", runner=self.runner)
        self.assertEqual(code, 2, result)
        self.assertIn("not a checkout's root", result["errors"][0])

    def test_cli_bad_arguments_exit_2(self) -> None:
        for argv in (["publish", "0.2.0"], ["prepare"]):
            with self.subTest(argv=argv):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    code = release.main(argv)
                self.assertEqual(code, 2)
                summary = json.loads(out.getvalue())
                self.assertFalse(summary["ok"])
                self.assertIsNone(summary["commit"])
                self.assertIn("error:", summary["errors"][0])
                self.assertTrue(summary["errors"][1].startswith("usage:"))


class Tag(Repo):
    def prepare(self) -> None:
        result, code = self.run_step("prepare", "0.2.0")
        self.assertEqual(code, 0, result)

    def test_tag_commits_stamps_and_record(self) -> None:
        self.prepare()
        record = self.write_record()
        base = self.head()
        result, code = self.run_step("tag", "0.2.0")
        self.assertEqual(code, 0, result)
        sha = self.head()
        self.assertNotEqual(sha, base)
        self.assertEqual(result["commit"], sha)
        self.assertEqual(result["tag"], "v0.2.0")
        self.assertEqual(git(self.root, "rev-parse", "v0.2.0^{commit}").stdout.strip(), sha)
        self.assertEqual(git(self.root, "rev-parse", "HEAD~1").stdout.strip(), base)
        committed = git(self.root, "show", "--name-only", "--format=", "HEAD").stdout.split()
        self.assertEqual(sorted(committed), sorted(STAMPED + [record]))
        self.assertEqual(self.status(), "")
        # Nothing pushed: origin's main and tags are as before.
        self.assertEqual(git(self.origin, "rev-parse", "main").stdout.strip(), base)
        self.assertEqual(git(self.origin, "tag", "--list").stdout.strip(), "")
        report, vcode = release.validate_skills.run(self.root)
        self.assertEqual(vcode, 0, report)

    def test_crlf_skill_md_prepare_then_tag(self) -> None:
        path = self.root / SKILL_MDS[0]
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n").replace("# ".encode(), "# é ".encode(), 1))
        git(self.root, "config", "core.autocrlf", "false")
        self.commit_and_push("a CRLF, non-ASCII SKILL.md")
        before = path.read_bytes()
        self.prepare()
        after = path.read_bytes()
        self.assertEqual(after, before.replace(b'plugin-version: "0.1.0"\r\n', b'plugin-version: "0.2.0"\r\n', 1))
        self.write_record()
        result, code = self.run_step("tag", "0.2.0")
        self.assertEqual(code, 0, result)
        self.assertEqual(result["tag"], "v0.2.0")

    def test_tag_without_record_names_hash(self) -> None:
        self.prepare()
        full = eval_record.skills_hash(self.root)
        result, code = self.run_step("tag", "0.2.0")
        self.assertRefused(result, code, full[:12], "run_evals.py")
        self.assertEqual(result["commit"], None)

    def test_tag_with_record_for_other_hash_refused(self) -> None:
        self.prepare()
        full = eval_record.skills_hash(self.root)
        other = self.write_record("0" * 64)
        result, code = self.run_step("tag", "0.2.0")
        self.assertRefused(result, code, full[:12], other)

    def test_tag_with_failed_record_refused(self) -> None:
        self.prepare()
        self.write_record(passed=False)
        result, code = self.run_step("tag", "0.2.0")
        self.assertRefused(result, code, "no new passing record")

    def test_tag_with_retry_record_refused(self) -> None:
        self.prepare()
        record = self.write_record(mode="retry")
        base = self.head()
        result, code = self.run_step("tag", "0.2.0")
        self.assertRefused(result, code, record, "is a retry record (mode: retry)", "a release needs a full record",
                           "run_evals.py --full")
        self.assertNotIn("changes other than", " ".join(result["errors"]))
        self.assertEqual(self.head(), base)

    def test_full_record_is_used_though_a_newer_retry_record_passes(self) -> None:
        full = eval_record.skills_hash(self.root)
        older = self.write_record(mode="full", date="2026-12-03")
        newer = self.write_record(mode="retry", date="2026-12-04")
        no_mode = self.write_record(date="2026-12-02")
        self.assertEqual(eval_record.find_passing(self.root, full).relative_to(self.root).as_posix(), newer)
        self.assertEqual(release.find_passing_full(self.root, full).relative_to(self.root).as_posix(), older)
        (self.root / older).unlink()
        # a record without `mode` counts as full
        self.assertEqual(release.find_passing_full(self.root, full).relative_to(self.root).as_posix(), no_mode)
        (self.root / no_mode).unlink()
        self.assertIsNone(release.find_passing_full(self.root, full))

    def test_tag_takes_the_full_record_and_names_a_new_retry_one_as_extra(self) -> None:
        self.prepare()
        self.write_record(mode="full", date="2026-12-03")
        retry = self.write_record(mode="retry", date="2026-12-04")
        result, code = self.run_step("tag", "0.2.0")
        text = " ".join(result["errors"])
        self.assertNotIn("is a retry record", text)
        self.assertRefused(result, code, f"changes other than the stamps and one record: {retry}")

    def test_tag_with_only_a_scoped_schema_2_record_refused(self) -> None:
        self.prepare()
        record = self.write_record(mode="scoped", schema=2)
        self.assertTrue(record.endswith("-scoped.json"), record)
        base = self.head()
        result, code = self.run_step("tag", "0.2.0")
        self.assertRefused(result, code, record, "is a scoped record (mode: scoped)",
                           "a release needs a full record")
        self.assertEqual(self.head(), base)

    def test_tag_with_a_full_schema_2_record(self) -> None:
        self.prepare()
        self.write_record(mode="scoped", schema=2, date="2026-12-04")
        record = self.write_record(mode="full", schema=2, date="2026-12-04")
        self.assertTrue(record.endswith("-full.json"), record)
        # a scoped and a full record of the same day and hash never collide
        self.assertTrue((self.root / record.replace("-full.json", "-scoped.json")).is_file())
        (self.root / record.replace("-full.json", "-scoped.json")).unlink()
        result, code = self.run_step("tag", "0.2.0")
        self.assertEqual(code, 0, result)
        self.assertIn(record, result["files"])

    def test_tag_with_full_mode_record(self) -> None:
        self.prepare()
        self.write_record(mode="full")
        result, code = self.run_step("tag", "0.2.0")
        self.assertEqual(code, 0, result)

    def test_tag_with_extra_file_names_it(self) -> None:
        self.prepare()
        self.write_record()
        (self.root / "retired.toml").write_text((self.root / "retired.toml").read_text() + "# extra\n")
        result, code = self.run_step("tag", "0.2.0")
        self.assertRefused(result, code, "retired.toml")
        self.assertEqual(git(self.root, "rev-parse", "HEAD").stdout.strip(), self.ci["headSha"])

    def test_tag_with_edited_stamp_file_refused(self) -> None:
        self.prepare()
        path = self.root / SKILL_MDS[0]
        path.write_text(path.read_text() + "\nmore\n")
        self.write_record()
        result, code = self.run_step("tag", "0.2.0")
        self.assertRefused(result, code, f"{SKILL_MDS[0]} differs from what prepare 0.2.0 writes")

    def test_tag_without_prepare_refused(self) -> None:
        self.write_record()
        result, code = self.run_step("tag", "0.2.0")
        self.assertRefused(result, code, "unchanged", release.PLUGIN_JSON_REL)

    def test_tag_rechecks_preconditions(self) -> None:
        self.prepare()
        self.write_record()
        self.ci["conclusion"] = "failure"
        result, code = self.run_step("tag", "0.2.0")
        self.assertRefused(result, code, "concluded 'failure'")

    def test_tag_failure_keeps_commit(self) -> None:
        self.prepare()
        self.write_record()
        base = self.head()
        self.fail_tag = True
        result, code = self.run_step("tag", "0.2.0")
        self.assertEqual(code, 1, result)
        self.assertNotEqual(self.head(), base)
        self.assertEqual(result["commit"], self.head())
        self.assertIsNone(result["tag"])
        self.assertIn(f"git tag -a v0.2.0 -m 'rpcn-skills v0.2.0' {self.head()}", result["message"])
        self.assertEqual(git(self.root, "tag", "--list").stdout.strip(), "")


class Renderers(unittest.TestCase):
    def test_skill_md_writer_skips_comments_and_blank_lines(self) -> None:
        text = ('---\nname: x\nmetadata:\n  # a comment\n\n  plugin-version: "0.1.0"\r\n'
                '  rpcn-refs-version: "4.120.0"\nother: plugin-version\n---\nplugin-version: "0.1.0"\n')
        out = release.render_skill_md("x", text, "0.3.0")
        self.assertEqual(out, text.replace('plugin-version: "0.1.0"\r\n', 'plugin-version: "0.3.0"\r\n', 1))

    def test_skill_md_writer_needs_the_line(self) -> None:
        with self.assertRaises(release.ReleaseError):
            release.render_skill_md("x", "---\nname: x\nmetadata:\n  a: b\n---\n", "0.3.0")

    def test_plugin_json_and_constant(self) -> None:
        pj = '{\n  "name": "n",\n  "version": "0.1.0",\n  "author": {"name": "a"}\n}\n'
        self.assertEqual(release.render_plugin_json(pj, "0.2.0"), pj.replace("0.1.0", "0.2.0"))
        src = 'X = 1\nPLUGIN_VERSION = "0.1.0"  # keep\nREFS_VERSION = "4.120.0"\n'
        self.assertEqual(release.render_rpcn_check(src, "0.2.0"), src.replace("0.1.0", "0.2.0"))


class CiWorkflow(unittest.TestCase):
    def test_ci_runs_these_tests(self) -> None:
        ci = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text()
        self.assertIn("run: uv run tools/tests/test_release.py", ci)


if __name__ == "__main__":
    unittest.main(verbosity=2)
