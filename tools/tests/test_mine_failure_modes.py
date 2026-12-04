# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Unit tests for tools/mine_failure_modes.py, one per row of the story's I/O matrix and a few more.

Run: uv run tools/tests/test_mine_failure_modes.py
Offline: every `gh` call goes to a fake runner keyed on argv that serves the
recorded replies in tools/tests/fixtures/mine/ (two GraphQL pages, the
release list and the compare statuses). Each test runs on a temporary repo
root holding tools/rpcn_versions.txt and one skills/*/references/failure-modes.md.
"""

from __future__ import annotations

import contextlib
import io
import json
import math
import re
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
REPO_ROOT = TOOLS.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "mine"
sys.path.insert(0, str(TOOLS))
import mine_failure_modes as mfm  # noqa: E402

C = "https://github.com/redpanda-data/connect"
CURATED = f"{C}/issues/113"


class FakeGh:
    """Answers gh calls from the recorded fixtures; records every call."""

    def __init__(self, *, graphql: mfm.Proc | None = None, compare_fail: bool = False, no_gh: bool = False) -> None:
        self.calls: list[list[str]] = []
        self.graphql = graphql
        self.compare_fail = compare_fail
        self.no_gh = no_gh
        self.compare = json.loads((FIXTURES / "compare.json").read_text())

    def __call__(self, args: list[str]) -> mfm.Proc:
        self.calls.append(list(args))
        if self.no_gh:
            return mfm.Proc(127, "", "[Errno 2] No such file or directory: 'gh'")
        if args == ["gh", "--version"]:
            return mfm.Proc(0, "gh version 2.97.0\n")
        if args == mfm.GRAPHQL_ARGS:
            if self.graphql is not None:
                return self.graphql
            pages = [(FIXTURES / f"issues_page{i}.json").read_text() for i in (1, 2)]
            return mfm.Proc(0, "".join(pages))
        if args == mfm.RELEASE_ARGS:
            return mfm.Proc(0, (FIXTURES / "releases.json").read_text())
        m = re.fullmatch(r"repos/redpanda-data/connect/compare/(.+)", args[2]) if args[:2] == ["gh", "api"] else None
        if m and args[3:] == ["--jq", ".status"]:
            if self.compare_fail:
                return mfm.Proc(1, "", "gh: Not Found (HTTP 404)")
            if m.group(1) in self.compare:
                return mfm.Proc(0, self.compare[m.group(1)] + "\n")
        return mfm.Proc(1, "", f"FakeGh: no recorded reply for {args!r}")

    def compares(self) -> list[str]:
        return [a[2] for a in self.calls if len(a) > 2 and "/compare/" in a[2]]


def sections(text: str) -> dict[int, str]:
    out = {}
    for chunk in text.split("\n### #")[1:]:
        num, _, rest = chunk.partition("\n")
        out[int(num)] = rest.split("\n## ")[0]
    return out


def field_of(section: str, name: str) -> str | None:
    m = re.search(rf"^- {re.escape(name)}:(.*)$", section, re.M)
    return m.group(1).strip() if m else None


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "tools").mkdir()
        (self.root / "tools/rpcn_versions.txt").write_text("4.100.0\n4.120.0\n")
        fm = self.root / "skills/rpcn-test/references/failure-modes.md"
        fm.parent.mkdir(parents=True)
        fm.write_text(f"# Failure modes\n\n## Something\n\n- Source: `{CURATED}#issuecomment-99`\n"
                      f"- Source: {C}/issues/122\n")
        self.out = self.root / ".cache/failure-mode-candidates.md"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def mine(self, gh: FakeGh | None = None, keep_all: bool = False) -> tuple[dict, int, str, dict[int, str]]:
        gh = gh or FakeGh()
        self.gh = gh
        result, code = mfm.run(self.root, self.out, keep_all, gh)
        text = self.out.read_text(encoding="utf-8") if self.out.exists() else ""
        return result, code, text, sections(text)


class MatrixRows(Base):
    def test_fixed_by_pr(self) -> None:
        result, code, text, secs = self.mine()
        self.assertEqual(code, 0, result)
        s = secs[101]
        self.assertIn("- [ ] pick", s)
        self.assertTrue(field_of(s, "Symptom").startswith(
            "kafka_franz input stops consuming after a rebalance. After a consumer group rebalance"))
        self.assertEqual(field_of(s, "Fix"),
                         f"kafka_franz: resume fetching after a rebalance ({C}/pull/5001)")
        self.assertEqual(field_of(s, "Source"), f"{C}/issues/101")
        self.assertEqual(field_of(s, "Fixed in"), "4.105.0")
        self.assertIsNone(field_of(s, "Hint"))
        self.assertEqual(field_of(s, "Skill"), 'rpcn-author (rule: rpcn-author: label "inputs")')
        self.assertEqual(field_of(s, "Cause"), "")
        self.assertEqual(field_of(s, "Proof"), "")

    def test_fixed_in_is_a_cached_binary_search_over_x_y_0_tags(self) -> None:
        self.mine()
        calls = self.gh.compares()
        self.assertEqual(len(calls), len(set(calls)), "a compare was repeated")
        a105 = [c for c in calls if c.endswith("...a105a105")]
        self.assertLessEqual(len(a105), 4)  # 8 vX.Y.0 tags -> at most ceil(log2 8) + 1
        self.assertTrue(all(re.search(r"/v\d+\.\d+\.0\.\.\.", c) for c in calls), calls)

    def test_not_planned(self) -> None:
        _, code, _, secs = self.mine()
        self.assertEqual(code, 0)
        s = secs[102]
        self.assertEqual(field_of(s, "Fixed in"), "open")
        self.assertEqual(field_of(s, "Fix"),
                         "maintainer comment: This is expected when the output is slower than the input: "
                         "put a `memory` buffer in front.")
        self.assertEqual(field_of(s, "Symptom"),
                         "Memory grows without bound with the http_server input. "
                         "RSS climbs by about 1 GiB an hour under steady load.")

    def test_no_linked_fix(self) -> None:
        result, code, _, secs = self.mine()
        self.assertEqual(code, 0)
        # no closer, closed after v4.110.0 was published
        self.assertEqual(field_of(secs[103], "Fixed in"), "unknown")
        self.assertEqual(field_of(secs[103], "Hint"), "first release after the close date: 4.111.0")
        self.assertEqual(field_of(secs[103], "Fix"), "none found")
        # a benthos PR: its title is the fix, the version stays unknown
        self.assertEqual(field_of(secs[104], "Fixed in"), "unknown")
        self.assertEqual(field_of(secs[104], "Fix"),
                         "bloblang: return an error from parse_json on empty input "
                         "(https://github.com/redpanda-data/benthos/pull/301)")
        self.assertEqual(field_of(secs[104], "Hint"), "first release after the close date: 4.120.0")
        # a bare commit, only a contributor comment
        self.assertEqual(field_of(secs[105], "Fixed in"), "unknown")
        self.assertEqual(field_of(secs[105], "Fix"), "none found")
        self.assertEqual(field_of(secs[105], "Hint"), "first release after the close date: 4.111.0")
        # closed after the newest release
        self.assertEqual(field_of(secs[116], "Hint"), "no release after the close date yet")
        # hinted before the floor -> dropped
        self.assertNotIn(106, secs)
        # benthos PRs and bare commits are never looked up in connect's history
        self.assertFalse([c for c in self.gh.compares() if c.endswith(("b104b104", "c105c105"))])

    def test_fixed_before_the_floor(self) -> None:
        result, _, _, secs = self.mine()
        self.assertNotIn(107, secs)
        self.assertEqual(result["counts"]["dropped"]["before-floor"], 2)  # 106 (hint 4.95.0), 107 (4.90.0)
        result, code, text, secs = self.mine(keep_all=True)
        self.assertEqual(code, 0)
        self.assertEqual(field_of(secs[107], "Fixed in"), "4.90.0")
        self.assertEqual(field_of(secs[106], "Hint"), "first release after the close date: 4.95.0")
        self.assertEqual(result["counts"]["dropped"]["before-floor"], 0)
        self.assertIn("--all", text)

    def test_duplicates(self) -> None:
        result, _, _, secs = self.mine()
        for n in (108, 109, 110, 111, 112, 113, 122, 123):
            self.assertNotIn(n, secs)
        self.assertEqual(result["counts"]["dropped"], {
            "repeated": 1, "duplicate": 3, "invalid": 1, "wontfix": 1,
            "already-curated": 2, "shared-pr": 1, "before-floor": 2,
        })
        self.assertEqual(field_of(secs[101], "Also"), f"{C}/issues/112")
        self.assertEqual(secs[101].count("- Also:"), 1)

    def test_skill_fit(self) -> None:
        result, _, text, secs = self.mine()
        want = {
            103: ("rpcn-test", 'rpcn-test: "lint" in title'),
            116: ("rpcn-test", 'rpcn-test: "unit test" in title'),
            102: ("rpcn-design", 'rpcn-design: "memory" in title'),
            105: ("rpcn-design", 'rpcn-design: "ordering" in title'),
            115: ("rpcn-design", 'rpcn-design: "rate limits" in title'),
            104: ("rpcn-author", 'rpcn-author: "bloblang" in title'),
            101: ("rpcn-author", 'rpcn-author: label "inputs"'),
            114: ("rpcn-author", "rpcn-author: no rule matched (default)"),
            120: ("rpcn-design", 'rpcn-design: "delivery" in body'),
            121: ("rpcn-test", 'rpcn-test: "dry run" in title'),
            124: ("rpcn-author", 'rpcn-author: label "outputs"'),
        }
        for n, (skill, rule) in want.items():
            self.assertEqual(field_of(secs[n], "Skill"), f"{skill} (rule: {rule})", n)
        self.assertEqual(set(secs), set(want))
        self.assertEqual(result["counts"]["skills"], {"rpcn-author": 4, "rpcn-design": 4, "rpcn-test": 3})
        self.assertEqual(result["counts"]["candidates"], 11)
        # sorted by skill, then newest closed first; open issues last
        order = [int(n) for n in re.findall(r"^### #(\d+)$", text, re.M)]
        self.assertEqual(order, [114, 104, 101, 124, 115, 105, 102, 120, 116, 103, 121])
        self.assertEqual(field_of(secs[115], "Fixed in"), "4.120.0")  # `identical` counts as in the tag

    def test_open_issues(self) -> None:
        result, code, _, secs = self.mine()
        self.assertEqual(code, 0)
        for n in (120, 121, 124):
            self.assertEqual(field_of(secs[n], "Fixed in"), "open", n)
            self.assertIsNone(field_of(secs[n], "Hint"), n)
            self.assertEqual(field_of(secs[n], "Closed"), "open", n)
        # the last maintainer comment's first paragraph, else none found
        self.assertEqual(field_of(secs[120], "Fix"),
                         "maintainer comment: Confirmed: the context is cancelled before the ack runs.")
        self.assertEqual(field_of(secs[121], "Fix"), "none found")
        # a reopened issue's old closing PR is neither its Fix nor a shared-PR group
        self.assertEqual(field_of(secs[124], "Fix"),
                         "maintainer comment: Reopening: the earlier fix did not cover retries.")
        self.assertEqual(secs[101].count("- Also:"), 1)
        self.assertNotIn("issues/124", secs[101])
        # never dropped as before-floor, even with a floor above every release
        (self.root / "tools/rpcn_versions.txt").write_text("9.0.0\n9.1.0\n")
        _, _, _, secs = self.mine()
        self.assertEqual({n for n in secs if field_of(secs[n], "Fixed in") == "open"} & {120, 121, 124},
                         {120, 121, 124})
        self.assertNotIn(101, secs)

    def test_query_reads_open_and_closed(self) -> None:
        self.assertIn("states: [OPEN, CLOSED]", mfm.QUERY)
        self.assertRegex(mfm.QUERY, r"\bstate\b")

    def test_skill_table_order_and_words(self) -> None:
        self.assertEqual(mfm.skill_fit("memory leak in lint", "", ["bug"])[0], "rpcn-test")
        self.assertEqual(mfm.skill_fit("x", "the backpressure is wrong", ["bug"]),
                         ("rpcn-design", 'rpcn-design: "backpressure" in body'))
        self.assertEqual(mfm.skill_fit("x", "", ["bug", "performance"]),
                         ("rpcn-design", 'rpcn-design: "performance" in labels'))
        self.assertEqual(mfm.skill_fit("splinter blinting", "", ["bug"])[1],
                         "rpcn-author: no rule matched (default)")
        self.assertEqual(mfm.skill_fit("bad configuration", "", ["bug"])[1],
                         'rpcn-author: "configuration" in title')

    def test_gh_fails(self) -> None:
        gh = FakeGh(graphql=mfm.Proc(1, "", "HTTP 502: Bad Gateway (https://api.github.com/graphql)"))
        result, code, _, _ = self.mine(gh)
        self.assertEqual(code, 1)
        self.assertFalse(result["ok"])
        self.assertFalse(self.out.exists())
        self.assertIn("HTTP 502: Bad Gateway", result["errors"][0])
        result, code, _, _ = self.mine(FakeGh(compare_fail=True))
        self.assertEqual(code, 1)
        self.assertFalse(self.out.exists())
        self.assertIn("Not Found (HTTP 404)", result["errors"][0])
        result, code, _, _ = self.mine(FakeGh(graphql=mfm.Proc(0, '{"errors": [{"message": "rate limited"}]}')))
        self.assertEqual(code, 1)
        self.assertIn("rate limited", result["errors"][0])
        self.assertFalse(self.out.exists())

    def test_no_gh_and_bad_args(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            code = mfm.main(["--root", str(self.root)], runner=FakeGh(no_gh=True))
        self.assertEqual(code, 2)
        summary = json.loads(buf.getvalue())
        self.assertFalse(summary["ok"])
        self.assertIn("`gh` cannot run", summary["errors"][0])
        self.assertFalse(self.out.exists())
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            code = mfm.main(["--bogus"], runner=FakeGh())
        self.assertEqual(code, 2)
        summary = json.loads(buf.getvalue())
        self.assertIn("unrecognized arguments: --bogus", summary["errors"][0])
        self.assertEqual(set(summary), {"ok", "out", "message", "counts", "errors"})


class Review(unittest.TestCase):
    def test_hint_is_the_earliest_published_release_after_the_close(self) -> None:
        rels = [mfm.Release("4.99.3", "2026-10-26T00:00:00Z"), mfm.Release("4.111.0", "2026-10-25T00:00:00Z"),
                mfm.Release("4.110.0", "2026-10-01T00:00:00Z")]
        self.assertEqual(mfm.hint_after("2026-10-20T12:00:00Z", rels), "4.111.0")
        tie = [mfm.Release("4.111.1", "2026-10-25T00:00:00Z"), mfm.Release("4.99.3", "2026-10-25T00:00:00Z")]
        self.assertEqual(mfm.hint_after("2026-10-20T12:00:00Z", tie), "4.99.3")
        self.assertIsNone(mfm.hint_after("2026-12-01T00:00:00Z", rels))

    def test_keywords_inside_fences_and_comments_do_not_pick_the_skill(self) -> None:
        issue = {"title": "kafka input crashes", "labels": {"nodes": [{"name": "bug"}]},
                 "body": "<!-- lint your config first -->\nIt crashes.\n\n```yaml\nbuffer:\n  memory: {}\n```\n"}
        self.assertEqual(mfm.fit_issue(issue), ("rpcn-author", "rpcn-author: no rule matched (default)"))
        issue["body"] += "\nThe memory use spikes."
        self.assertEqual(mfm.fit_issue(issue)[0], "rpcn-design")

    def test_curated_urls_in_markdown_forms(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fm = Path(tmp) / "skills/a/references/failure-modes.md"
            fm.parent.mkdir(parents=True)
            fm.write_text(f"`{C}/issues/1`\n**{C}/issues/2**\n[x]({C}/issues/3)\n[{C}/issues/4]\n"
                          f'"{C}/issues/5"\n<{C}/issues/6>\n{C}/issues/7#issuecomment-12.\n{C}/issues/8,\n')
            self.assertEqual(mfm.curated_urls(Path(tmp)), {f"{C}/issues/{n}" for n in range(1, 9)})

    def test_fix_uses_only_the_last_maintainer_comment(self) -> None:
        issue = {"comments": {"nodes": [
            {"authorAssociation": "MEMBER", "body": "Use a buffer."},
            {"authorAssociation": "OWNER", "body": "```\nlogs only\n```"},
            {"authorAssociation": "NONE", "body": "Thanks."}]}}
        self.assertEqual(mfm.fix(issue), "none found")

    def test_fixed_in_finder_caches_per_sha(self) -> None:
        gh = FakeGh()
        releases = mfm.fetch_releases(gh)
        finder = mfm.FixedInFinder(gh, releases)
        self.assertEqual(finder.find("a105a105"), "4.105.0")
        first = len(gh.compares())
        self.assertGreater(first, 0)
        self.assertLessEqual(first, math.ceil(math.log2(len(finder.tags))) + 1)
        self.assertEqual(finder.find("a105a105"), "4.105.0")
        self.assertEqual(len(gh.compares()), first, "the second find made compare calls")


class Output(Base):
    def test_second_run_gives_identical_bytes(self) -> None:
        self.mine()
        first = self.out.read_bytes()
        self.mine()
        self.assertEqual(first, self.out.read_bytes())

    def test_every_candidate_has_the_fields_and_nothing_else_changed(self) -> None:
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        skills_before = sorted((p.relative_to(REPO_ROOT), p.stat().st_mtime_ns)
                               for p in (REPO_ROOT / "skills").rglob("*") if p.is_file())
        result, code, _, secs = self.mine()
        self.assertEqual(code, 0)
        self.assertTrue(secs)
        for n, s in secs.items():
            for name in ("Symptom", "Fix", "Source", "Fixed in", "Skill"):
                self.assertTrue(field_of(s, name), (n, name))
            for name in ("Cause", "Proof"):
                self.assertEqual(field_of(s, name), "", (n, name))
            self.assertEqual(s.count("- [ ] pick"), 1)
        after = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(set(after) - set(before), {self.out})
        self.assertEqual({p: after[p] for p in before}, before)
        skills_after = sorted((p.relative_to(REPO_ROOT), p.stat().st_mtime_ns)
                              for p in (REPO_ROOT / "skills").rglob("*") if p.is_file())
        self.assertEqual(skills_before, skills_after)
        self.assertEqual(result["out"], str(self.out))

    def test_default_out_and_summary_on_stdout(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            code = mfm.main(["--root", str(self.root)], runner=FakeGh())
        self.assertEqual(code, 0)
        summary = json.loads(buf.getvalue())
        self.assertTrue(summary["ok"])
        self.assertEqual(summary["out"], str(self.out.resolve()))
        self.assertEqual(summary["errors"], [])
        self.assertTrue(self.out.exists())

    def test_ci_runs_these_tests(self) -> None:
        ci = (REPO_ROOT / ".github/workflows/ci.yml").read_text()
        self.assertIn("run: uv run tools/tests/test_mine_failure_modes.py", ci)


class Parsing(unittest.TestCase):
    def test_first_paragraph_skips_code_comments_and_headings(self) -> None:
        body = ("<!-- template\nmulti-line -->\n## Describe the bug\n**Steps**\n\n"
                "```yaml\ninput: {}\n```\n\nThe real\nparagraph.\n\nSecond one.")
        self.assertEqual(mfm.first_paragraph(body), "The real paragraph.")
        self.assertEqual(mfm.first_paragraph(None), "")
        self.assertEqual(mfm.first_paragraph("~~~\nonly code\n~~~\n"), "")

    def test_cut_on_a_word_boundary(self) -> None:
        text = ("word " * 100).strip()
        got = mfm.cut(text)
        self.assertLessEqual(len(got), 300)
        self.assertTrue(got.endswith("word…"), got)
        self.assertEqual(mfm.cut("short"), "short")


if __name__ == "__main__":
    unittest.main(verbosity=2)
