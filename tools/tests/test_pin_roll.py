# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Unit tests for tools/pin_roll.py and .github/workflows/pin-roll.yml.

Run: uv run tools/tests/test_pin_roll.py
Offline: the release list is fixture JSON, the fetcher writes a fake binary,
and git and `gh` go through a fake runner that records every call. gen_refs
runs for real on a temporary repo tree with fake binaries, its source index
built from fixture source folders (never a download).
"""

from __future__ import annotations

import io
import json
import re
import shutil
import stat
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
REPO_ROOT = TOOLS.parent
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "pin-roll.yml"
CI = REPO_ROOT / ".github" / "workflows" / "ci.yml"
sys.path.insert(0, str(TOOLS))
import fetch_rpcn  # noqa: E402
import gen_refs  # noqa: E402
import pin_roll  # noqa: E402

INDEX_REL = "tools/shared/generated/components.json"
SOURCE_REL = "tools/shared/generated/source-index.json"
# Fixture sources registering every component the fake binaries list.
FIXTURE_CONNECT = {
    "go.mod": "module c\n\nrequire github.com/redpanda-data/benthos/v4 v4.50.0\n",
    "internal/impl/kafka/input_kafka.go": 'package kafka\n\nfunc init() { service.MustRegisterBatchInput("kafka", s, c) }\n',
    "internal/impl/x/input_old.go": 'package x\n\nfunc init() { service.MustRegisterInput("old", s, c) }\n',
    "internal/impl/x/input_new_thing.go": 'package x\n\nfunc init() { service.MustRegisterInput("new_thing", s, c) }\n',
}
FIXTURE_BENTHOS = {
    "internal/impl/pure/output_drop.go": 'package pure\n\nfunc init() { service.MustRegisterOutput("drop", s, c) }\n',
}
CHECK_REL = "tools/shared/rpcn_check/rpcn_check.py"
CAT = shutil.which("cat") or "/bin/cat"
RPCN_CHECK_STUB = (
    'PLUGIN_VERSION = "0.1.0"\n'
    'REFS_VERSION: str | None = "4.117.0"  # the newest pin, written by tools/gen_refs.py\n'
)
PR_URL = "https://github.com/example/rpcn-skills/pull/7"
SKILL_REL = "skills/rpcn-test/SKILL.md"
SKILL_MD = (
    "---\nname: rpcn-test\nmetadata:\n"
    '  plugin-version: "0.1.0"\n  rpcn-refs-version: "4.117.0"\n'
    "---\n\n# rpcn-test\n"
)


def release(tag: str, *, draft: bool = False, prerelease: bool = False) -> dict:
    return {"tag_name": tag, "draft": draft, "prerelease": prerelease, "name": tag}


NEWER = [
    release("v4.119.0", draft=True),
    release("v4.118.1-rc1"),
    release("v4.118.1", prerelease=True),
    release("v4.118.0"),
    release("v4.117.0"),
    release("v4.116.3"),
]


def json_full(version: str, inputs: dict[str, str]) -> dict:
    return {
        "version": version,
        "inputs": [{"name": n, "status": s} for n, s in inputs.items()],
        "outputs": [{"name": "drop", "status": "stable"}],
    }


VALIDATOR_CLEAN = {"ok": True, "skills": [], "evals": [], "repo": [], "errors": []}


def fake_validator(root: Path) -> tuple[dict, int]:
    """A fixed, passing result; ValidatorSectionTest covers the real one."""
    return VALIDATOR_CLEAN, 0


class FakeRunner:
    """Records git/gh calls; answers from a table of overrides."""

    def __init__(self, overrides: dict[str, pin_roll.Proc] | None = None) -> None:
        self.calls: list[list[str]] = []
        self.overrides = overrides or {}  # "git push" -> the answer to any `git push ...`

    def __call__(self, args: list[str]) -> pin_roll.Proc:
        self.calls.append(list(args))
        for prefix, proc in self.overrides.items():
            if args[:len(prefix.split())] == prefix.split():
                return proc
        if args[:2] == ["git", "ls-remote"]:
            return pin_roll.Proc(0, "")
        if args[:3] == ["gh", "pr", "list"]:
            return pin_roll.Proc(0, "[]")
        if args[:2] == ["git", "status"]:
            return pin_roll.Proc(0, "")
        if args[:4] == ["git", "rev-parse", "--abbrev-ref", "HEAD"]:
            return pin_roll.Proc(0, "main\n")
        if args[:2] == ["git", "rev-parse"]:
            return pin_roll.Proc(0, "0123456789abcdef\n")
        if args[:3] == ["gh", "pr", "create"]:
            return pin_roll.Proc(0, PR_URL + "\n")
        return pin_roll.Proc(0, "")

    def verbs(self) -> list[str]:
        return [" ".join(c[:3]) if c[0] == "gh" else " ".join(c[:2]) for c in self.calls]


class TreeCase(unittest.TestCase):
    """A temporary repo: pins 4.100.0 and 4.117.0, their fake binaries, one skill."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "tools" / "shared" / "rpcn_check").mkdir(parents=True)
        self.versions = self.root / "tools" / "rpcn_versions.txt"
        self.versions.write_text("4.100.0\n4.117.0\n")
        (self.root / CHECK_REL).write_text(RPCN_CHECK_STUB)
        skill = self.root / "skills" / "rpcn-test"
        skill.mkdir(parents=True)
        (skill / "shared.txt").write_text("rpcn_check/rpcn_check.py scripts/rpcn_check.py\n")
        (self.root / SKILL_REL).write_text(SKILL_MD)
        (self.root / "SOURCES.md").write_text("| row | connect `v4.117.0` | proved on 4.100.0 and 4.117.0 |\n")
        self.fake_binary("4.100.0", json_full("4.100.0", {"kafka": "stable", "old": "beta"}))
        self.fake_binary("4.117.0", json_full("4.117.0", {"kafka": "deprecated"}))
        self.fetched: list[str] = []
        self.sources: dict[str, Path] = {}
        for repo, files in (("connect", FIXTURE_CONNECT), ("benthos", FIXTURE_BENTHOS)):
            folder = self.root / ".cache" / "src" / repo  # under .cache: never in a snapshot
            for rel, text in files.items():
                (folder / rel).parent.mkdir(parents=True, exist_ok=True)
                (folder / rel).write_text(text)
            self.sources[repo] = folder

    def regenerate(self, root: Path) -> tuple[dict, int]:
        """pin_roll.regenerate, with the fixture sources instead of a download."""
        return gen_refs.run(root, False, {None: self.sources})

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def fake_binary(self, version: str, payload: dict) -> None:
        folder = self.root / ".cache" / "rpcn" / version
        folder.mkdir(parents=True, exist_ok=True)
        data = folder / "list.json"
        data.write_text(json.dumps(payload))
        binary = folder / fetch_rpcn.BINARY_NAME
        binary.write_text(
            "#!/bin/sh\n"
            'if [ "$1" = "list" ]; then\n'
            f'  {CAT} "{data}"; exit 0\n'
            "fi\n"
            "exit 1\n"
        )
        binary.chmod(binary.stat().st_mode | stat.S_IXUSR)

    def good_fetcher(self, version: str) -> Path:
        self.fetched.append(version)
        self.fake_binary(version, json_full(version, {"kafka": "deprecated", "new_thing": "beta"}))
        return self.root / ".cache" / "rpcn" / version / fetch_rpcn.BINARY_NAME

    def snapshot(self) -> dict[str, bytes]:
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file() and ".cache" not in p.parts}

    def roll(self, reply: object = NEWER, *, runner: FakeRunner | None = None,
             fetcher=None, dry_run: bool = False, query=None, regen=None,
             validator=None) -> tuple[dict, int, FakeRunner]:
        runner = runner or FakeRunner()
        result, code = pin_roll.run(
            self.root,
            dry_run=dry_run,
            query=query or (lambda: reply),
            fetcher=fetcher or self.good_fetcher,
            regen=regen or self.regenerate,
            validator=validator or fake_validator,
            runner=runner,
        )
        json.dumps(result)  # the CLI prints it
        return result, code, runner


class NewerReleaseTest(TreeCase):
    def test_rolls_regenerates_pushes_and_opens_pr(self) -> None:
        result, code, runner = self.roll()
        self.assertEqual(code, 0, result)
        self.assertEqual(result["state"], "proposed")
        self.assertEqual(result["release"], "4.118.0")  # not the draft, rc or prerelease
        self.assertEqual(result["branch"], "pin-roll/v4.118.0")
        self.assertEqual(result["pr_url"], PR_URL)
        self.assertEqual(self.fetched, ["4.118.0"])  # the new pin only
        self.assertEqual(self.versions.read_text(), "4.100.0\n4.118.0\n")
        index = json.loads((self.root / INDEX_REL).read_text())
        self.assertEqual((index["pin"], index["floor"]), ("4.118.0", "4.100.0"))
        self.assertIn("new_thing", index["components"]["inputs"])
        self.assertIn('REFS_VERSION: str | None = "4.118.0"', (self.root / CHECK_REL).read_text())
        copy = self.root / "skills" / "rpcn-test" / "scripts" / "rpcn_check.py"
        self.assertEqual(copy.read_bytes(), (self.root / CHECK_REL).read_bytes())
        self.assertEqual(
            result["files"],
            ["tools/rpcn_versions.txt", INDEX_REL, CHECK_REL, SKILL_REL, SOURCE_REL,
             "skills/rpcn-test/scripts/rpcn_check.py"],
        )
        # The branch carries the rewritten stamp, and only the stamp changed.
        self.assertEqual((self.root / SKILL_REL).read_text(), SKILL_MD.replace('"4.117.0"', '"4.118.0"'))
        self.assertEqual(runner.verbs(), [
            "git ls-remote", "gh pr list", "git status", "git rev-parse", "git fetch",
            "git rev-parse", "git rev-parse", "git ls-files", "git checkout", "git add",
            "git commit", "git push", "gh pr create", "gh pr list",
        ])
        self.assertEqual(result["superseded"], [])
        self.assertIn("## Validator on the rolled tree", result["body"])
        self.assertEqual(result["validator"], {"ran": True, "errors": [], "reason": ""})
        push = next(c for c in runner.calls if c[:2] == ["git", "push"])
        self.assertEqual(push, ["git", "push", "origin", "HEAD:refs/heads/pin-roll/v4.118.0"])
        add = next(c for c in runner.calls if c[:2] == ["git", "add"])
        self.assertEqual(add[3:], result["files"])
        create = next(c for c in runner.calls if c[:3] == ["gh", "pr", "create"])
        self.assertEqual(create[create.index("--base") + 1], "main")
        self.assertEqual(create[create.index("--head") + 1], "pin-roll/v4.118.0")
        body = create[create.index("--body") + 1]
        self.assertEqual(body, result["body"])
        for needle in ("run_evals.py", "SOURCES.md", "SCHEMA.md", "questions.md",
                       "starts no CI run", "- [ ]", "SOURCES.md:1"):
            self.assertIn(needle, body)
        # The text names the source index gen_refs now writes and the roll commits.
        self.assertIn("the source index `source-index.json`", body)
        commit = next(c for c in runner.calls if c[:2] == ["git", "commit"])
        self.assertIn("the source index source-index.json", commit[3])
        for call in runner.calls:  # never merges, approves or touches main
            self.assertNotIn("merge", call)
            self.assertNotIn("review", call)
            self.assertFalse(any(a.endswith(":main") or a == "main" for a in call if call[:2] == ["git", "push"]))

    def test_comments_kept_and_floor_never_changes(self) -> None:
        self.versions.write_text("# tested pins\n4.100.0  # floor\n\n4.117.0  # newest\n")
        result, code, _ = self.roll()
        self.assertEqual(code, 0, result)
        self.assertEqual(self.versions.read_text(), "# tested pins\n4.100.0  # floor\n\n4.118.0  # newest\n")


class DryRunTest(TreeCase):
    def test_dry_run_plans_and_changes_nothing(self) -> None:
        before = self.snapshot()
        result, code, runner = self.roll(dry_run=True)
        self.assertEqual(code, 0, result)
        self.assertEqual(result["state"], "planned")
        self.assertEqual(result["new_pins"], ["4.100.0", "4.118.0"])
        self.assertEqual(result["branch"], "pin-roll/v4.118.0")
        self.assertIn("run_evals.py", result["body"])
        self.assertIn("Dry run: nothing has happened yet", result["body"])
        self.assertNotIn("fetched and checked", result["body"])
        self.assertIn("nothing changed", result["message"])
        self.assertIn("skills/*/SKILL.md (rpcn-refs-version stamps)", result["files"])
        self.assertIn("rpcn-refs-version", result["body"])
        self.assertIn("the source index `source-index.json`", result["body"])
        self.assertIn("tools/shared/generated/source-index.json", result["files"])  # story 9.3
        self.assertIn("Spot-check `tools/shared/generated/source-index.json` on `v4.118.0`", result["body"])
        self.assertEqual(self.fetched, [])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(runner.verbs(), ["git ls-remote", "gh pr list"])  # read-only
        self.assertNotIn("Validator on the rolled tree", result["body"])  # no rolled tree yet
        self.assertIsNone(result["validator"])

    def test_cli_root_dry_run_plans_on_that_tree(self) -> None:
        before = self.snapshot()
        runner = FakeRunner()
        roots: list[Path] = []

        def fake_make_runner(root: Path) -> FakeRunner:
            roots.append(root)
            return runner

        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(pin_roll, "query_releases", return_value=NEWER), \
                mock.patch.object(pin_roll, "make_runner", side_effect=fake_make_runner), \
                mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
            code = pin_roll.main(["--root", str(self.root), "--dry-run"])
        self.assertEqual(code, 0, err.getvalue())
        result = json.loads(out.getvalue())
        self.assertEqual(result["state"], "planned")
        self.assertEqual(result["pins"], ["4.100.0", "4.117.0"])  # read from the --root tree
        self.assertEqual(result["new_pins"], ["4.100.0", "4.118.0"])
        self.assertEqual(roots, [self.root.resolve()])
        self.assertEqual(runner.verbs(), ["git ls-remote", "gh pr list"])
        self.assertEqual(self.snapshot(), before)

    def test_cli_other_root_without_dry_run_is_refused(self) -> None:
        before = self.snapshot()
        runner = FakeRunner()
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(pin_roll, "query_releases", return_value=NEWER) as query, \
                mock.patch.object(pin_roll, "make_runner", return_value=runner), \
                mock.patch.object(fetch_rpcn, "fetch") as fetch, \
                mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
            code = pin_roll.main(["--root", str(self.root)])
        self.assertEqual(code, 1)
        result = json.loads(out.getvalue())
        self.assertEqual(result["state"], "failed")
        self.assertEqual(result["message"], "`--root` other than this repo is only for `--dry-run`")
        fetch.assert_not_called()
        query.assert_not_called()
        self.assertEqual(runner.calls, [])  # no git or gh call
        self.assertEqual(self.snapshot(), before)

    def test_dry_run_up_to_date(self) -> None:
        result, code, runner = self.roll([release("v4.117.0")], dry_run=True)
        self.assertEqual((code, result["state"]), (0, "up-to-date"))
        self.assertIn("up to date", result["message"])
        self.assertEqual(runner.calls, [])


class FactsChecklistTest(TreeCase):
    """The body asks to re-prove each fact and lists the facts lines naming the old pin (story 7)."""

    ITEM = ("- [ ] Re-prove each fact in `tools/shared/facts/` on `v4.118.0` and move its "
            "'Applies to' upper end to `4.118.0`; CI fails until every fact reaches the pin.")

    def setUp(self) -> None:
        super().setUp()
        facts = self.root / "tools" / "shared" / "facts"
        facts.mkdir()
        (facts / "caches.md").write_text(
            "# Caches\n\nFacts.\n\n### a\n- **Claim:** x.\n- **Applies to:** 4.100.0\u20134.117.0\n"
            "- **Proof:** binary test: test_a\n- **Sources:** r\n")
        # A list of components, not facts: never listed even when it names the pin.
        (facts / "outside-services.md").write_text("# Outside services\n\nSee 4.117.0.\n\n- `redis` (cache)\n")

    def assert_facts_body(self, body: str) -> None:
        self.assertIn(self.ITEM, body)
        lines = body.splitlines()
        sources = lines.index("- [ ] Re-prove the `SOURCES.md` rows that cite `v4.117.0` on `v4.118.0` "
                              "(`RPCN_TEST_BINARIES=<4.100.0>:<4.118.0> uv run --with pytest pytest "
                              "tools/shared/rpcn_check/tests`), and change a row only when its proof passes. "
                              "A fact that changed is reported, not papered over.")
        self.assertEqual(lines[sources + 1], self.ITEM)  # right after the SOURCES.md item
        self.assertIn("- [ ] Merge only when CI is green.", lines)
        self.assertIn("- `tools/shared/facts/caches.md:7`", lines)
        self.assertIn("- `SOURCES.md:1`", lines)
        self.assertNotIn("outside-services.md", body)

    def test_dry_run_body(self) -> None:
        before = self.snapshot()
        result, code, _ = self.roll(dry_run=True)
        self.assertEqual((code, result["state"]), (0, "planned"), result)
        self.assert_facts_body(result["body"])
        self.assertEqual(self.snapshot(), before)

    def test_real_run_body_and_facts_untouched(self) -> None:
        facts = (self.root / "tools" / "shared" / "facts" / "caches.md").read_text()
        result, code, _ = self.roll()
        self.assertEqual((code, result["state"]), (0, "proposed"), result)
        self.assert_facts_body(result["body"])
        self.assertEqual((self.root / "tools" / "shared" / "facts" / "caches.md").read_text(), facts)
        self.assertFalse(any("facts" in f for f in result["files"]), result["files"])

    def test_mentions_cap_keeps_a_real_sized_list(self) -> None:
        self.assertEqual(pin_roll.MAX_MENTIONS, 80)
        mentions = [f"tools/shared/facts/caches.md:{n}" for n in range(1, 60)]
        body = pin_roll.pr_body("4.117.0", "4.118.0", "4.100.0", [], mentions)
        self.assertIn("- `tools/shared/facts/caches.md:59`", body)
        self.assertNotIn("more", body.split("Lines naming")[1])


class NoNewerReleaseTest(TreeCase):
    def assertUntouched(self, reply: object) -> None:
        before = self.snapshot()
        result, code, runner = self.roll(reply)
        self.assertEqual(code, 0, result)
        self.assertEqual(result["state"], "up-to-date")
        self.assertIn("up to date", result["message"])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(runner.calls, [])
        self.assertEqual(self.fetched, [])

    def test_equal(self) -> None:
        self.assertUntouched([release("v4.117.0"), release("v4.116.0")])

    def test_older_patch_published_later(self) -> None:
        self.assertUntouched([release("v4.116.4"), release("v4.117.0")])

    def test_prerelease_only(self) -> None:
        self.assertUntouched([
            release("v4.118.0-rc1"), release("v4.118.0", prerelease=True),
            release("v4.119.0", draft=True), release("v4.117.0"),
        ])

    def test_no_published_release(self) -> None:
        self.assertUntouched([release("v4.118.0-rc1")])


class AlreadyProposedTest(TreeCase):
    def assertNothingNew(self, runner: FakeRunner) -> None:
        before = self.snapshot()
        result, code, runner = self.roll(runner=runner)
        self.assertEqual(code, 0, result)
        self.assertEqual(result["state"], "already-proposed")
        self.assertIn("already proposed", result["message"])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.fetched, [])
        self.assertFalse(any(c[:2] == ["git", "push"] or c[:3] == ["gh", "pr", "create"] for c in runner.calls))

    def test_branch_exists(self) -> None:
        """A branch with no open pull request (closed unmerged) fails loudly, story 9."""
        before = self.snapshot()
        runner = FakeRunner({"git ls-remote": pin_roll.Proc(0, "abc123\trefs/heads/pin-roll/v4.118.0\n")})
        result, code, runner = self.roll(runner=runner)
        self.assertEqual((code, result["state"], result["ok"]), (1, "stale-branch", False), result)
        self.assertIn("pin-roll/v4.118.0", result["message"])
        self.assertIn("git push origin --delete pin-roll/v4.118.0", result["message"])
        self.assertIn("reopen", result["message"])
        self.assertEqual(result["errors"], [result["message"]])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.fetched, [])
        self.assertEqual(runner.verbs(), ["git ls-remote", "gh pr list"])  # nothing pushed, closed or deleted

    def test_branch_exists_dry_run(self) -> None:
        runner = FakeRunner({"git ls-remote": pin_roll.Proc(0, "abc123\trefs/heads/pin-roll/v4.118.0\n")})
        result, code, runner = self.roll(runner=runner, dry_run=True)
        self.assertEqual((code, result["state"]), (1, "stale-branch"))
        self.assertEqual(runner.verbs(), ["git ls-remote", "gh pr list"])

    def test_branch_with_open_pull_request(self) -> None:
        self.assertNothingNew(FakeRunner({
            "git ls-remote": pin_roll.Proc(0, "abc123\trefs/heads/pin-roll/v4.118.0\n"),
            "gh pr list": pin_roll.Proc(0, json.dumps([{"number": 7, "url": PR_URL}])),
        }))

    def test_open_pull_request_exists(self) -> None:
        self.assertNothingNew(FakeRunner({"gh pr list": pin_roll.Proc(
            0, json.dumps([{"number": 7, "url": PR_URL}]))}))

    def test_check_fails(self) -> None:
        result, code, runner = self.roll(runner=FakeRunner({"git ls-remote": pin_roll.Proc(128, "", "no origin")}))
        self.assertEqual((code, result["state"]), (1, "failed"))
        self.assertIn("no origin", result["message"])
        self.assertEqual(self.versions.read_text(), "4.100.0\n4.117.0\n")


class FailureTest(TreeCase):
    def assertNoBranch(self, result: dict, code: int, runner: FakeRunner) -> None:
        self.assertEqual(code, 1, result)
        self.assertEqual(result["state"], "failed")
        self.assertTrue(result["errors"])
        self.assertEqual(self.versions.read_text(), "4.100.0\n4.117.0\n")
        self.assertFalse(any(c[:3] in (["git", "checkout", "-b"], ["gh", "pr", "create"]) or c[:2] == ["git", "push"]
                             for c in runner.calls))

    def test_checksum_mismatch(self) -> None:
        def bad(version: str) -> Path:
            raise fetch_rpcn.FetchError(f"checksum mismatch for redpanda-connect_{version}: expected a, got b")
        before = self.snapshot()
        result, code, runner = self.roll(fetcher=bad)
        self.assertNoBranch(result, code, runner)
        self.assertIn("checksum mismatch", result["message"])
        self.assertEqual(self.snapshot(), before)

    def test_gen_refs_exits_2(self) -> None:
        before = self.snapshot()
        result, code, runner = self.roll(fetcher=lambda v: Path("/nonexistent"))  # no binary in the cache
        self.assertNoBranch(result, code, runner)
        self.assertIn("gen_refs exited 2", result["message"])
        self.assertIsNone(result["source_gaps"])  # story 9.3: only a gap has its own state
        self.assertIn(["git", "checkout", "--", "."], runner.calls)
        self.assertEqual(self.snapshot(), before)

    def test_source_gap_fails_with_its_own_state(self) -> None:
        # Story 9.3: the new pin lists a component no source file registers.
        def gap_fetcher(version: str) -> Path:
            self.fetched.append(version)
            self.fake_binary(version, json_full(version, {"kafka": "deprecated", "ghost": "beta"}))
            return self.root / ".cache" / "rpcn" / version / fetch_rpcn.BINARY_NAME
        before = self.snapshot()
        result, code, runner = self.roll(fetcher=gap_fetcher)
        self.assertEqual((code, result["state"], result["ok"]), (1, "source-gap", False), result)
        self.assertEqual(result["source_gaps"], [{"pin": "4.118.0", "missing": ["inputs/ghost"]}])
        self.assertIn("inputs/ghost", result["message"])
        self.assertIn("file_registrations", result["message"])
        self.assertEqual(self.versions.read_text(), "4.100.0\n4.117.0\n")
        self.assertFalse(any(c[:3] in (["git", "checkout", "-b"], ["gh", "pr", "create"]) or c[:2] == ["git", "push"]
                             for c in runner.calls))
        self.assertEqual(self.snapshot(), before)

    def test_dirty_tree(self) -> None:
        result, code, runner = self.roll(runner=FakeRunner({"git status": pin_roll.Proc(0, " M tools/x.py\n")}))
        self.assertNoBranch(result, code, runner)
        self.assertIn("uncommitted", result["message"])
        self.assertEqual(self.fetched, [])

    def test_push_fails(self) -> None:
        result, code, runner = self.roll(runner=FakeRunner({"git push": pin_roll.Proc(1, "", "denied")}))
        self.assertEqual(code, 1)
        self.assertIn("no pull request opened", result["message"])
        self.assertFalse(any(c[:3] == ["gh", "pr", "create"] for c in runner.calls))
        self.assertIn(["git", "checkout", "-f", "main"], runner.calls)
        self.assertIn(["git", "branch", "-D", "pin-roll/v4.118.0"], runner.calls)

    def test_bad_archive(self) -> None:
        import tarfile

        def bad(version: str) -> Path:
            raise tarfile.ReadError("file could not be opened successfully")
        result, code, runner = self.roll(fetcher=bad)
        self.assertNoBranch(result, code, runner)
        self.assertIn("could not be opened", result["message"])

    def test_head_not_main(self) -> None:
        runner = FakeRunner({"git rev-parse --abbrev-ref": pin_roll.Proc(0, "feature\n")})
        result, code, runner = self.roll(runner=runner)
        self.assertNoBranch(result, code, runner)
        self.assertIn("not 'main'", result["message"])
        self.assertEqual(self.fetched, [])

    def test_head_behind_origin(self) -> None:
        runner = FakeRunner({"git rev-parse origin/main": pin_roll.Proc(0, "fedcba9876543210\n")})
        result, code, runner = self.roll(runner=runner)
        self.assertNoBranch(result, code, runner)
        self.assertIn("is not origin/main", result["message"])
        self.assertIn(["git", "fetch", "origin", "main"], runner.calls)
        self.assertEqual(self.fetched, [])


class RealGitRestoreTest(TreeCase):
    """A failed roll leaves a real git checkout as it found it (git is local; `gh` is faked)."""

    def setUp(self) -> None:
        super().setUp()
        if shutil.which("git") is None:
            self.skipTest("git not installed")
        self.origin = Path(self._tmp.name + "-origin.git")
        self.addCleanup(shutil.rmtree, self.origin, True)
        (self.root / ".gitignore").write_text(".cache/\n")
        # The skill copy exists in the commit, so gen_refs rewrites a tracked file.
        copy = self.root / "skills" / "rpcn-test" / "scripts"
        copy.mkdir(parents=True)
        (copy / "rpcn_check.py").write_text(RPCN_CHECK_STUB)
        self.git("init", "-q", "--bare", str(self.origin))
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "base")
        self.git("remote", "add", "origin", str(self.origin))
        self.git("push", "-q", "origin", "main")
        self.real = pin_roll.make_runner(self.root)

    def git(self, *args: str) -> str:
        import subprocess
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True,
                              text=True).stdout

    def hybrid(self, fail_push: bool = False) -> FakeRunner:
        real = self.real

        class Hybrid(FakeRunner):
            def __call__(self, args: list[str]) -> pin_roll.Proc:
                self.calls.append(list(args))
                if args[0] == "gh":
                    return pin_roll.Proc(0, "[]")
                if fail_push and args[:2] == ["git", "push"]:
                    return pin_roll.Proc(1, "", "denied")
                if args[:2] == ["git", "commit"]:
                    args = ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args[1:]]
                return real(args)
        return Hybrid()

    def assertAsFound(self) -> None:
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "HEAD").strip(), "main")
        self.assertEqual(self.git("branch", "--list", "pin-roll/*"), "")

    def test_gen_refs_failure_after_writing(self) -> None:
        def half_regen(root: Path) -> tuple[dict, int]:
            (root / INDEX_REL).parent.mkdir(parents=True, exist_ok=True)
            (root / INDEX_REL).write_text("{}\n")  # a new, untracked file
            (root / CHECK_REL).write_text("changed\n")  # a tracked file
            return {"files": [{"path": INDEX_REL, "state": "written"},
                              {"path": CHECK_REL, "state": "written"}],
                    "errors": ["sync_shared: disk full"]}, 2
        result, code, _ = self.roll(runner=self.hybrid(), regen=half_regen)
        self.assertEqual(code, 1, result)
        self.assertIn("The tree was restored", result["message"])
        self.assertAsFound()

    def test_gen_refs_raises_after_creating_a_file(self) -> None:
        """An exception leaves `gen` empty; the untracked snapshot still finds the new file (story 9)."""
        new = "tools/shared/generated/new.json"

        def raising_regen(root: Path) -> tuple[dict, int]:
            (root / new).parent.mkdir(parents=True, exist_ok=True)
            (root / new).write_text("{}\n")
            (root / CHECK_REL).write_text("changed\n")
            raise RuntimeError("boom")
        result, code, _ = self.roll(runner=self.hybrid(), regen=raising_regen)
        self.assertEqual(code, 1, result)
        self.assertIn("gen_refs failed: boom", result["message"])
        self.assertIn("The tree was restored", result["message"])
        self.assertIn(f"Removed the new files: {new}", result["message"])
        self.assertFalse((self.root / new).exists())
        self.assertEqual((self.root / CHECK_REL).read_text(), RPCN_CHECK_STUB)
        self.assertAsFound()

    def test_cleanup_keeps_untracked_files_that_were_there(self) -> None:
        keep = self.root / "notes.txt"
        keep.write_text("mine\n")  # untracked before the run; `git status --untracked-files=no` allows it

        def raising_regen(root: Path) -> tuple[dict, int]:
            (root / "made.txt").write_text("x\n")
            raise RuntimeError("boom")
        result, code, _ = self.roll(runner=self.hybrid(), regen=raising_regen)
        self.assertEqual(code, 1, result)
        self.assertTrue(keep.exists())
        self.assertFalse((self.root / "made.txt").exists())
        self.assertIn("Removed the new files: made.txt", result["message"])
        self.assertNotIn("notes.txt", result["message"])
        self.assertEqual(self.git("status", "--porcelain"), "?? notes.txt\n")

    def test_overwritten_preexisting_untracked_file_is_kept(self) -> None:
        mine = self.root / "tools" / "shared" / "generated" / "components.json"
        mine.parent.mkdir(parents=True, exist_ok=True)
        mine.write_text("mine\n")  # untracked before the run

        def half_regen(root: Path) -> tuple[dict, int]:
            (root / INDEX_REL).write_text("{}\n")  # gen_refs overwrites it
            return {"files": [{"path": INDEX_REL, "state": "written"}], "errors": ["boom"]}, 2
        result, code, runner = self.roll(runner=self.hybrid(), regen=half_regen)
        self.assertEqual(code, 1, result)
        self.assertTrue(mine.exists())
        self.assertFalse(any(c[:2] == ["git", "clean"] for c in runner.calls))
        self.assertNotIn("Removed the new files", result["message"])

    def test_failed_clean_does_not_claim_removal(self) -> None:
        real = self.real

        class FailClean(FakeRunner):
            def __call__(self, args: list[str]) -> pin_roll.Proc:
                self.calls.append(list(args))
                if args[0] == "gh":
                    return pin_roll.Proc(0, "[]")
                if args[:2] == ["git", "clean"]:
                    return pin_roll.Proc(1, "", "permission denied")
                return real(args)

        def raising_regen(root: Path) -> tuple[dict, int]:
            (root / "made.txt").write_text("x\n")
            raise RuntimeError("boom")
        result, code, _ = self.roll(runner=FailClean(), regen=raising_regen)
        self.assertEqual(code, 1, result)
        self.assertIn("Cleanup incomplete", result["message"])
        self.assertIn("permission denied", result["message"])
        self.assertNotIn("Removed the new files", result["message"])

    def test_push_failure_drops_the_local_branch(self) -> None:
        result, code, _ = self.roll(runner=self.hybrid(fail_push=True))
        self.assertEqual(code, 1, result)
        self.assertIn("The tree was restored", result["message"])
        self.assertAsFound()
        self.assertEqual(self.versions.read_text(), "4.100.0\n4.117.0\n")


class QueryFailureTest(TreeCase):
    def assertNoChange(self, result: dict, code: int, runner: FakeRunner, needle: str) -> None:
        self.assertEqual(code, 1, result)
        self.assertEqual(result["state"], "failed")
        self.assertIn(needle, result["message"])
        self.assertEqual(self.versions.read_text(), "4.100.0\n4.117.0\n")
        self.assertEqual(runner.calls, [])

    def test_query_raises(self) -> None:
        def boom() -> object:
            raise pin_roll.RollError("release query failed: HTTP 403 rate limit exceeded")
        result, code, runner = self.roll(query=boom)
        self.assertNoChange(result, code, runner, "HTTP 403")

    def test_reply_not_a_list(self) -> None:
        result, code, runner = self.roll({"message": "Not Found"})
        self.assertNoChange(result, code, runner, "unreadable reply")

    def test_release_not_an_object(self) -> None:
        result, code, runner = self.roll(["v4.118.0"])
        self.assertNoChange(result, code, runner, "unreadable reply")

    def test_http_error(self) -> None:
        err = urllib.error.HTTPError(pin_roll.RELEASES_URL, 502, "Bad Gateway", {}, io.BytesIO(b""))
        with mock.patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaisesRegex(pin_roll.RollError, "HTTP 502"):
                pin_roll.query_releases()

    def test_network_error(self) -> None:
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("no route")):
            with self.assertRaisesRegex(pin_roll.RollError, "release query .* failed"):
                pin_roll.query_releases()

    def test_invalid_json_and_token_header(self) -> None:
        seen = {}

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake_urlopen(req, timeout):
            seen["auth"] = req.get_header("Authorization")
            seen["url"] = req.full_url
            return Resp(b"<html>oops")
        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            with self.assertRaisesRegex(pin_roll.RollError, "unreadable reply"):
                pin_roll.query_releases("tok")
        self.assertEqual(seen["auth"], "Bearer tok")
        self.assertEqual(seen["url"], "https://api.github.com/repos/redpanda-data/connect/releases?per_page=20")

    def test_no_token_no_header(self) -> None:
        seen = {}

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake_urlopen(req, timeout):
            seen["auth"] = req.get_header("Authorization")
            return Resp(b"[]")
        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            self.assertEqual(pin_roll.query_releases(None), [])
        self.assertIsNone(seen["auth"])


class PullRequestRefusedTest(TreeCase):
    def test_setting_off(self) -> None:
        refused = pin_roll.Proc(1, "", "pull request create failed: GraphQL: GitHub Actions is not permitted "
                                       "to create or approve pull requests (createPullRequest)")
        result, code, runner = self.roll(runner=FakeRunner({"gh pr create": refused}))
        self.assertEqual(code, 1, result)
        self.assertEqual(result["state"], "failed")
        self.assertIn("Allow GitHub Actions to create and approve pull requests", result["message"])
        self.assertIn("stays pushed", result["message"])
        self.assertTrue(any(c[:2] == ["git", "push"] for c in runner.calls))  # the branch was pushed
        self.assertEqual(runner.verbs()[-1], "gh pr create")


class SupersedeTest(TreeCase):
    """A new roll closes the older open rolls, and only those (story 9)."""

    OPEN = [
        {"number": 3, "headRefName": "pin-roll/v4.116.0", "url": "https://x/pull/3", "isCrossRepository": False},
        {"number": 4, "headRefName": "pin-roll/v4.117.1", "url": "https://x/pull/4", "isCrossRepository": False},
        {"number": 5, "headRefName": "feature/x", "url": "https://x/pull/5", "isCrossRepository": False},
        {"number": 6, "headRefName": "pin-roll/v4.119.0", "url": "https://x/pull/6", "isCrossRepository": False},  # newer
        {"number": 8, "headRefName": "pin-roll/vfoo", "url": "https://x/pull/8", "isCrossRepository": False},
        {"number": 9, "headRefName": "pin-roll/v4.116.0-rc1", "url": "https://x/pull/9", "isCrossRepository": False},
        {"number": 10, "headRefName": "other/pin-roll/v4.116.0", "url": "https://x/pull/10", "isCrossRepository": False},
        {"number": 11, "headRefName": "pin-roll/v4.118.0", "url": "https://x/pull/11", "isCrossRepository": False},  # same version
    ]

    def runner(self, **extra: pin_roll.Proc) -> FakeRunner:
        overrides = {"gh pr list --state": pin_roll.Proc(0, json.dumps(self.OPEN))}
        overrides.update({k.replace("_", " "): v for k, v in extra.items()})
        return FakeRunner(overrides)

    def closes(self, runner: FakeRunner) -> list[list[str]]:
        return [c for c in runner.calls if c[:3] == ["gh", "pr", "close"]]

    def test_closes_only_older_rolls_and_keeps_branches(self) -> None:
        result, code, runner = self.roll(runner=self.runner())
        self.assertEqual((code, result["state"]), (0, "proposed"), result)
        self.assertEqual(result["superseded"], [3, 4])
        comment = f"Superseded by {PR_URL} (v4.118.0)."
        self.assertEqual(self.closes(runner), [
            ["gh", "pr", "close", "3", "--comment", comment],
            ["gh", "pr", "close", "4", "--comment", comment],
        ])
        listing = next(c for c in runner.calls if c[:4] == ["gh", "pr", "list", "--state"])
        self.assertIn("number,headRefName,url,isCrossRepository", listing)
        self.assertIn("#3, #4", result["message"])
        self.assertEqual(result["errors"], [])
        for call in runner.calls:
            self.assertNotIn("--delete-branch", call)
            self.assertNotIn("merge", call)
            self.assertNotIn("review", call)
            self.assertFalse(call[:2] == ["git", "push"] and "--delete" in call)
        # Supersede runs only after the new pull request exists.
        verbs = runner.verbs()
        self.assertLess(verbs.index("gh pr create"), verbs.index("gh pr close"))

    def test_refused_close_is_reported_not_fatal(self) -> None:
        runner = self.runner(**{"gh_pr_close_3": pin_roll.Proc(1, "", "HTTP 403: forbidden")})
        result, code, runner = self.roll(runner=runner)
        self.assertEqual((code, result["state"], result["ok"]), (0, "proposed", True), result)
        self.assertEqual(result["pr_url"], PR_URL)  # the new pull request is kept
        self.assertEqual(result["superseded"], [4])
        self.assertEqual(len(result["errors"]), 1)
        self.assertIn("gh pr close 3", result["errors"][0])
        self.assertIn("forbidden", result["message"])
        self.assertFalse(any(c[:3] == ["gh", "pr", "close"] and c[3] not in ("3", "4") for c in runner.calls))

    def test_listing_fails_is_reported_not_fatal(self) -> None:
        runner = FakeRunner({"gh pr list --state": pin_roll.Proc(1, "", "boom")})
        result, code, runner = self.roll(runner=runner)
        self.assertEqual((code, result["state"]), (0, "proposed"), result)
        self.assertIn("boom", result["message"])
        self.assertTrue(any("boom" in e for e in result["errors"]), result["errors"])
        self.assertEqual(result["superseded"], [])
        self.assertEqual(self.closes(runner), [])

    def test_matrix_row_both_older_rolls_closed(self) -> None:
        open_prs = [{"number": n, "headRefName": f"pin-roll/v{v}", "url": f"https://x/pull/{n}",
                     "isCrossRepository": False} for n, v in ((21, "4.121.0"), (22, "4.122.0"))]
        runner = FakeRunner({"gh pr list --state": pin_roll.Proc(0, json.dumps(open_prs))})
        result, code, runner = self.roll([release("v4.123.0")], runner=runner)
        self.assertEqual((code, result["state"]), (0, "proposed"), result)
        self.assertEqual(result["superseded"], [21, 22])
        comment = f"Superseded by {PR_URL} (v4.123.0)."
        self.assertEqual(self.closes(runner), [["gh", "pr", "close", "21", "--comment", comment],
                                               ["gh", "pr", "close", "22", "--comment", comment]])

    def test_no_url_comment_names_the_branch(self) -> None:
        runner = self.runner(**{"gh_pr_create": pin_roll.Proc(0, "")})
        result, code, runner = self.roll(runner=runner)
        self.assertEqual(code, 0, result)
        self.assertIsNone(result["pr_url"])
        self.assertEqual(self.closes(runner)[0][-1], "Superseded by pin-roll/v4.118.0 (v4.118.0).")

    def test_fork_branch_with_the_same_name_is_untouched(self) -> None:
        prs = [{"number": 30, "headRefName": "pin-roll/v4.116.0", "url": "u", "isCrossRepository": True},
               {"number": 31, "headRefName": "pin-roll/v4.116.0", "url": "u"}]  # unknown: skipped too
        self.assertEqual(pin_roll.older_rolls(prs, "4.118.0"), [])
        runner = FakeRunner({"gh pr list --state": pin_roll.Proc(0, json.dumps(prs))})
        result, code, runner = self.roll(runner=runner)
        self.assertEqual((code, result["superseded"]), (0, []), result)
        self.assertEqual(self.closes(runner), [])

    def test_no_close_on_failed_create(self) -> None:
        runner = self.runner(**{"gh_pr_create": pin_roll.Proc(1, "", "refused")})
        result, code, runner = self.roll(runner=runner)
        self.assertEqual(code, 1)
        self.assertEqual(self.closes(runner), [])
        self.assertFalse(any(c[:4] == ["gh", "pr", "list", "--state"] for c in runner.calls))

    def test_read_only_paths_never_close(self) -> None:
        for kwargs in ({"dry_run": True},
                       {"runner_extra": {"gh_pr_list_--head": pin_roll.Proc(0, json.dumps([{"number": 7}]))}},
                       {"reply": [release("v4.117.0")]}):
            with self.subTest(kwargs=kwargs):
                extra = kwargs.pop("runner_extra", {})
                runner = self.runner(**extra)
                result, code, runner = self.roll(runner=runner, **kwargs)
                self.assertEqual(code, 0, result)
                self.assertEqual(self.closes(runner), [])
                self.assertFalse(any(c[0] == "gh" and c[2] not in ("list",) for c in runner.calls))

    def test_older_rolls_filter(self) -> None:
        self.assertEqual([pr["number"] for pr in pin_roll.older_rolls(self.OPEN, "4.118.0")], [3, 4])
        self.assertEqual(pin_roll.older_rolls([{"number": True, "headRefName": "pin-roll/v1.0.0",
                                                "isCrossRepository": False},
                                               {"number": "2", "headRefName": "pin-roll/v1.0.0",
                                                "isCrossRepository": False},
                                               "junk"], "4.118.0"), [])


class ValidatorSectionTest(TreeCase):
    """The validator runs on the rolled tree; its result is information only (story 9)."""

    def report(self, *, skills=(), evals=(), repo=(), errors=()) -> dict:
        return {"ok": not (skills or evals or repo), "skills": list(skills), "evals": list(evals),
                "repo": list(repo), "errors": list(errors)}

    def test_errors_listed_and_exit_unchanged(self) -> None:
        seen = []

        def validator(root: Path) -> tuple[dict, int]:
            seen.append(self.versions.read_text())  # runs on the rolled tree
            return self.report(
                skills=[{"skill": "rpcn-test", "errors": [{"rule": "deprecated", "message": "uses `old`"}],
                         "warnings": [{"rule": "size", "message": "big"}]}],
                evals=[{"rule": "deprecated", "message": "evals/x/prompt.md uses `old`"}],
                repo=[{"rule": "facts", "message": "caches.md a: 'Applies to' ends at 4.117.0, not 4.118.0"}],
            ), 1
        result, code, _ = self.roll(validator=validator)
        self.assertEqual((code, result["state"]), (0, "proposed"), result)
        self.assertEqual(seen, ["4.100.0\n4.118.0\n"])
        body = result["body"]
        section = body.split("## Validator on the rolled tree", 1)[1]
        self.assertIn("found 3 error(s)", section)
        self.assertIn("- rpcn-test: [deprecated] uses `old`", section)
        self.assertIn("- evals: [deprecated] evals/x/prompt.md uses `old`", section)
        self.assertIn("- repo: [facts] caches.md a: 'Applies to' ends at 4.117.0, not 4.118.0", section)
        self.assertNotIn("big", section)  # warnings are not errors
        self.assertTrue(result["validator"]["ran"])
        self.assertEqual(len(result["validator"]["errors"]), 3)

    def test_passed(self) -> None:
        result, code, _ = self.roll(validator=lambda root: (self.report(), 0))
        self.assertEqual(code, 0, result)
        self.assertIn("`tools/validate_skills.py` passed on the rolled tree.", result["body"])

    def test_crash_says_why(self) -> None:
        def boom(root: Path) -> tuple[dict, int]:
            raise ModuleNotFoundError("No module named 'yaml'")
        result, code, _ = self.roll(validator=boom)
        self.assertEqual((code, result["state"]), (0, "proposed"), result)
        self.assertIn("could not run on the rolled tree: ModuleNotFoundError: No module named 'yaml'",
                      result["body"])

    def test_setup_error_says_why(self) -> None:
        result, code, _ = self.roll(validator=lambda root: (self.report(errors=["no clash list"]), 2))
        self.assertEqual(code, 0, result)
        self.assertIn("could not run on the rolled tree: no clash list", result["body"])

    def test_cap(self) -> None:
        validation = {"ran": True, "errors": [f"repo: [facts] e{n}" for n in range(100)], "reason": ""}
        body = pin_roll.pr_body("4.117.0", "4.118.0", "4.100.0", [], [], validation=validation)
        self.assertIn("- repo: [facts] e79", body)
        self.assertNotIn("- repo: [facts] e80", body)
        self.assertIn("- ... and 20 more", body)

    def test_real_validator_on_this_repo_runs(self) -> None:
        report, code = pin_roll.validate_tree(REPO_ROOT)
        self.assertIn(code, (0, 1))
        self.assertTrue(pin_roll.validator_summary(report, code)["ran"])


class TestProjectChecklistTest(TreeCase):
    """Every body asks to update the local test project's checks naming the old pin (story 9)."""

    ITEM = ("- [ ] Update the local test project's checks that name `v4.117.0` or `4.117.0` "
            "(`../rpcn-test-skills`, such as the `newer_binary` scenarios) to `4.118.0`, then run its tests "
            "(`uv run tests/test_run_scenarios.py`) before the eval record.")

    def assert_item(self, body: str) -> None:
        lines = body.splitlines()
        tested = next(i for i, ln in enumerate(lines) if ln.startswith("- [ ] Update the tested-pin wording"))
        self.assertEqual(lines[tested + 1], self.ITEM)

    def test_dry_run(self) -> None:
        result, code, _ = self.roll(dry_run=True)
        self.assertEqual(code, 0, result)
        self.assert_item(result["body"])

    def test_real_run(self) -> None:
        result, code, _ = self.roll()
        self.assertEqual(code, 0, result)
        self.assert_item(result["body"])


class RollTextTest(unittest.TestCase):
    def test_single_line_appends(self) -> None:
        self.assertEqual(pin_roll.roll_text("4.100.0\n", "4.118.0"), "4.100.0\n4.118.0\n")
        self.assertEqual(pin_roll.roll_text("4.100.0", "4.118.0"), "4.100.0\n4.118.0\n")

    def test_empty_fails(self) -> None:
        with self.assertRaises(pin_roll.RollError):
            pin_roll.roll_text("# nothing\n", "4.118.0")

    def test_newest_published_ignores_odd_tags(self) -> None:
        reply = [release("4.200.0"), release("v4.118"), release("v4.118.0.1"), release("v4.118.0")]
        self.assertEqual(pin_roll.newest_published(reply), "4.118.0")
        self.assertEqual(pin_roll.newest_published([{"tag_name": "v5.0.0"}]), None)  # no flags: not published

    def test_version_order_is_numeric(self) -> None:
        self.assertEqual(pin_roll.newest_published([release("v4.99.0"), release("v4.100.0")]), "4.100.0")


class WorkflowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.text = WORKFLOW.read_text()

    def test_parses_with_triggers_and_permissions(self) -> None:
        try:
            import yaml
        except ImportError:
            self.skipTest("pyyaml not installed (run `uv run tools/tests/test_pin_roll.py`)")
        data = yaml.safe_load(self.text)
        on = data.get("on", data.get(True))  # YAML 1.1 reads a bare `on` as true
        self.assertEqual(set(on), {"schedule", "workflow_dispatch"})
        self.assertTrue(on["schedule"][0]["cron"])
        self.assertEqual(data["permissions"], {"contents": "write", "pull-requests": "write"})
        steps = data["jobs"]["pin-roll"]["steps"]
        self.assertFalse(any("permissions" in job for job in data["jobs"].values()))
        uses = [s.get("uses") for s in steps if "uses" in s]
        self.assertIn("actions/checkout@v7", uses)
        self.assertIn("astral-sh/setup-uv@v10.3.0", uses)
        cache = next(s for s in steps if str(s.get("uses", "")).startswith("actions/cache@"))
        self.assertIn("hashFiles('tools/rpcn_versions.txt')", cache["with"]["key"])
        self.assertTrue(any(s.get("run", "").strip() == "uv run tools/pin_roll.py" for s in steps))

    def test_text_rules(self) -> None:
        self.assertNotIn("pull_request_target", self.text)
        self.assertNotRegex(self.text, r"secrets\.")  # only github.token
        self.assertRegex(self.text, r"(?m)^permissions:\n  contents: write\n  pull-requests: write\n(?!  )")
        self.assertRegex(self.text, r"(?m)^  schedule:\n    - cron: ")
        self.assertRegex(self.text, r"(?m)^  workflow_dispatch:")
        self.assertNotRegex(self.text, r"(?i)ANTHROPIC|CLAUDE_|run_evals|--dry-run")

    def test_ci_runs_these_tests(self) -> None:
        self.assertRegex(CI.read_text(), r"(?m)^\s+run: uv run tools/tests/test_pin_roll\.py$")


if __name__ == "__main__":
    unittest.main(verbosity=2)
