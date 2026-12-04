# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Propose failure-mode candidates from redpanda-data/connect's bug issues, closed and open (R7, AD-11).

A tool proposes, the user picks (decision 2026-11-28). This script lists the
candidates; story 4.8 turns the picked ones into `references/failure-modes.md`
entries. It never writes a skill file, never calls a model and never comments
on, labels or changes an issue.

Steps:

  1. One paginated `gh api graphql` query reads every issue labelled `bug`,
     closed or open (open ones: decision 2026-12-04): number, URL, title,
     body, state, stateReason, labels, closedAt, the last
     ClosedEvent's closer (a pull request or a commit) and the last 5 comments
     with their authorAssociation. `gh release list` gives the release tags.
  2. Drops, each counted by reason: a number seen twice (`repeated`), closed as
     DUPLICATE or labelled `duplicate` (`duplicate`), labelled `invalid` or
     `wontfix`, a URL already in any `skills/*/references/failure-modes.md`
     (`already-curated`), a second issue with the same closing pull request
     (`shared-pr`; the lowest number is kept and lists the others under
     "Also"; an open issue never has a closing pull request, even a reopened
     one with an old ClosedEvent), and a fix or hint older than the floor (`before-floor`, the first
     line of tools/rpcn_versions.txt; `--all` keeps these).
  3. Fields:
       Symptom   the title, plus the body's first prose paragraph (outside
                 fenced code, HTML comments and headings), cut to 300 chars.
       Fix       the closing pull request's title and URL (never for an open
                 issue); else the last OWNER/MEMBER/COLLABORATOR comment's
                 first paragraph; else `none found`.
       Fixed in  for a merged connect pull request, the oldest vX.Y.0 tag
                 holding its merge commit (a binary search with
                 `gh api repos/redpanda-data/connect/compare/<tag>...<sha>`,
                 `identical`/`behind` = in the tag, cached per sha); `open` for
                 an open issue or NOT_PLANNED; else `unknown` with a hint:
                 the oldest release published after closedAt. The user confirms it in story 4.8.
       Skill     a fixed keyword table over title, body and labels: rpcn-test,
                 then rpcn-design, else rpcn-author. The rule that matched is
                 named.
  4. Writes the Markdown candidates file (`--out`, default
     .cache/failure-mode-candidates.md, gitignored), sorted by skill, then
     newest closed first (open issues last), and prints a JSON summary.

Every `gh` call goes through a Runner seam, so tests replay recorded replies.

Exit 0: the file was written. Exit 1: a `gh` call failed or gave an
unreadable reply (no file written). Exit 2: setup error (no `gh`, bad
arguments).

Prints one JSON object:
  {"ok": bool, "out": str|null, "message": str,
   "counts": {"candidates": int, "skills": {skill: int}, "dropped": {reason: int}},
   "errors": [str]}

Run: uv run tools/mine_failure_modes.py [--out PATH] [--all] [--root DIR]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_REL = ".cache/failure-mode-candidates.md"
VERSIONS_REL = "tools/rpcn_versions.txt"
REPO = "redpanda-data/connect"
CUT = 300
MAINTAINERS = ("OWNER", "MEMBER", "COLLABORATOR")
SKILLS = ("rpcn-author", "rpcn-design", "rpcn-test")
DROP_REASONS = ("repeated", "duplicate", "invalid", "wontfix", "already-curated", "shared-pr", "before-floor")

# Checked in this order over title, body and labels; the first hit wins.
SKILL_TABLE: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("rpcn-test", ("lint", "unit test", "rpk connect test", "dry run", "testing")),
    ("rpcn-design", ("performance", "memory", "buffers", "rate limits", "caches", "backpressure",
                     "ordering", "delivery", "at-least-once")),
    ("rpcn-author", ("bloblang", "configuration")),
)

QUERY = """
query($endCursor: String) {
  repository(owner: "redpanda-data", name: "connect") {
    issues(states: [OPEN, CLOSED], labels: ["bug"], first: 50, after: $endCursor,
           orderBy: {field: CREATED_AT, direction: ASC}) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number url title body state stateReason closedAt
        labels(first: 30) { nodes { name } }
        timelineItems(last: 1, itemTypes: [CLOSED_EVENT]) {
          nodes {
            ... on ClosedEvent {
              closer {
                __typename
                ... on PullRequest {
                  number title url merged
                  mergeCommit { oid }
                  repository { nameWithOwner }
                }
                ... on Commit { oid }
              }
            }
          }
        }
        comments(last: 5) { nodes { authorAssociation body } }
      }
    }
  }
}
""".strip()

GRAPHQL_ARGS = ["gh", "api", "graphql", "--paginate", "-f", f"query={QUERY}"]
RELEASE_ARGS = ["gh", "release", "list", "--repo", REPO, "--limit", "1000",
                "--json", "tagName,publishedAt,isDraft,isPrerelease"]

_TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


class GhError(Exception):
    pass


class SetupError(Exception):
    pass


@dataclass
class Proc:
    returncode: int
    stdout: str = ""
    stderr: str = ""


Runner = Callable[[list[str]], Proc]


def make_runner(root: Path) -> Runner:
    def runner(args: list[str]) -> Proc:
        try:
            p = subprocess.run(args, cwd=root, capture_output=True, text=True, timeout=600, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return Proc(127, "", str(exc))
        return Proc(p.returncode, p.stdout, p.stderr)
    return runner


def vkey(version: str) -> tuple[int, int, int]:
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version)
    if not m:
        raise SetupError(f"{version!r} is not a plain x.y.z version")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


# ---- gh calls ---------------------------------------------------------------

def _gh(runner: Runner, args: list[str], what: str) -> str:
    p = runner(args)
    if p.returncode != 0:
        detail = (p.stderr or p.stdout).strip()[-800:]
        raise GhError(f"{what} failed (exit {p.returncode}): {detail}")
    return p.stdout


def _json_stream(text: str, what: str) -> list[object]:
    """`gh api --paginate` prints one JSON document per page, back to back."""
    dec = json.JSONDecoder()
    out: list[object] = []
    i, n = 0, len(text)
    while True:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            break
        try:
            obj, i = dec.raw_decode(text, i)
        except json.JSONDecodeError as exc:
            raise GhError(f"{what} gave an unreadable reply: {exc}") from exc
        out.append(obj)
    return out


def fetch_issues(runner: Runner) -> list[dict]:
    pages = _json_stream(_gh(runner, GRAPHQL_ARGS, "gh api graphql (bug issues)"), "gh api graphql")
    issues: list[dict] = []
    for page in pages:
        try:
            if page.get("errors"):
                raise GhError(f"gh api graphql returned errors: {json.dumps(page['errors'])[:800]}")
            nodes = page["data"]["repository"]["issues"]["nodes"]
        except (AttributeError, KeyError, TypeError) as exc:
            raise GhError(f"gh api graphql gave an unexpected reply shape: missing {exc}") from exc
        issues.extend(n for n in nodes if isinstance(n, dict))
    return issues


@dataclass(frozen=True)
class Release:
    version: str
    published: str


def fetch_releases(runner: Runner) -> list[Release]:
    """Published, non-prerelease, plain vX.Y.Z releases, oldest first."""
    docs = _json_stream(_gh(runner, RELEASE_ARGS, "gh release list"), "gh release list")
    if len(docs) != 1 or not isinstance(docs[0], list):
        raise GhError("gh release list gave an unreadable reply: not one JSON list")
    out = []
    for rel in docs[0]:
        if not isinstance(rel, dict) or rel.get("isDraft") or rel.get("isPrerelease"):
            continue
        m = _TAG_RE.match(str(rel.get("tagName", "")))
        if m and rel.get("publishedAt"):
            out.append(Release(f"{m.group(1)}.{m.group(2)}.{m.group(3)}", str(rel["publishedAt"])))
    out.sort(key=lambda r: vkey(r.version))
    return out


class FixedInFinder:
    """The oldest vX.Y.0 tag whose history holds a sha, by binary search; cached per sha."""

    def __init__(self, runner: Runner, releases: list[Release]) -> None:
        self.runner = runner
        self.tags = [r.version for r in releases if r.version.endswith(".0")]
        self.cache: dict[str, str | None] = {}

    def _contains(self, version: str, sha: str) -> bool:
        args = ["gh", "api", f"repos/{REPO}/compare/v{version}...{sha}", "--jq", ".status"]
        status = _gh(self.runner, args, f"gh api compare v{version}...{sha}").strip()
        if status not in ("identical", "behind", "ahead", "diverged"):
            raise GhError(f"gh api compare v{version}...{sha} gave an unreadable status {status!r}")
        return status in ("identical", "behind")

    def find(self, sha: str) -> str | None:
        if sha not in self.cache:
            lo, hi = 0, len(self.tags)  # first index whose tag holds the sha
            while lo < hi:
                mid = (lo + hi) // 2
                if self._contains(self.tags[mid], sha):
                    hi = mid
                else:
                    lo = mid + 1
            self.cache[sha] = self.tags[lo] if lo < len(self.tags) else None
        return self.cache[sha]


# ---- pure parts -------------------------------------------------------------

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_HEADING_RE = re.compile(r"^\s*(#{1,6}\s|#{1,6}$)")
_BOLD_HEADING_RE = re.compile(r"^\s*\*\*[^*]+\*\*:?\s*$")


def strip_code(text: str | None) -> str:
    """The text with HTML comments and fenced code blocks removed (each fence leaves a blank line)."""
    if not text:
        return ""
    text = re.sub(r"<!--.*?(-->|\Z)", "", text.replace("\r\n", "\n"), flags=re.S)
    kept: list[str] = []
    fence: str | None = None
    for line in text.split("\n"):
        m = _FENCE_RE.match(line)
        if fence:
            if m and m.group(1) == fence:
                fence = None
            continue
        if m:
            fence = m.group(1)
            kept.append("")
            continue
        kept.append(line)
    return "\n".join(kept)


def first_paragraph(text: str | None) -> str:
    """The first prose paragraph, outside fenced code, HTML comments and headings."""
    para: list[str] = []
    for line in strip_code(text).split("\n"):
        if not line.strip() or _HEADING_RE.match(line) or _BOLD_HEADING_RE.match(line):
            if para:
                break
            continue
        para.append(line.strip())
    return " ".join(para)


def cut(text: str, limit: int = CUT) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    head = text[: limit - 1]
    if " " in head and text[limit - 1] != " ":
        head = head.rsplit(" ", 1)[0]
    return head.rstrip(" ,;:.") + "…"


def _labels(issue: dict) -> list[str]:
    nodes = (issue.get("labels") or {}).get("nodes") or []
    return [str(n.get("name", "")) for n in nodes if isinstance(n, dict)]


def _closer(issue: dict) -> dict | None:
    nodes = (issue.get("timelineItems") or {}).get("nodes") or []
    for node in reversed(nodes):
        if isinstance(node, dict) and isinstance(node.get("closer"), dict):
            return node["closer"]
    return None


def _pr(closer: dict | None) -> dict | None:
    return closer if closer and closer.get("__typename") == "PullRequest" else None


def _closing_pr(issue: dict) -> dict | None:
    """The closing pull request; none for an open issue (a reopened one keeps its old ClosedEvent)."""
    return None if issue.get("state") == "OPEN" else _pr(_closer(issue))


def skill_fit(title: str, body: str, labels: list[str]) -> tuple[str, str]:
    """(skill, the rule that matched)."""
    parts = (("title", title), ("body", body), ("labels", " ".join(labels)))
    for skill, words in SKILL_TABLE:
        for word in words:
            pat = re.compile(r"(?<![\w-])" + re.escape(word) + r"(?![\w-])", re.I)
            for where, text in parts:
                if pat.search(text or ""):
                    return skill, f'{skill}: "{word}" in {where}'
    other = [lb for lb in labels if lb.lower() != "bug"]
    if other:
        return "rpcn-author", f'rpcn-author: label "{sorted(other)[0]}"'
    return "rpcn-author", "rpcn-author: no rule matched (default)"


def fit_issue(issue: dict) -> tuple[str, str]:
    """skill_fit over the title, the body outside HTML comments and fenced code, and the labels."""
    return skill_fit(str(issue.get("title", "")), strip_code(issue.get("body")), _labels(issue))


def symptom(issue: dict) -> str:
    title = " ".join(str(issue.get("title", "")).split())
    para = cut(first_paragraph(issue.get("body")))
    if not para:
        return title
    sep = " " if title.endswith((".", "?", "!", ":")) else ". "
    return f"{title}{sep}{para}"


def fix(issue: dict) -> str:
    pr = _closing_pr(issue)
    if pr:
        return f"{' '.join(str(pr.get('title', '')).split())} ({pr.get('url', '')})"
    comments = (issue.get("comments") or {}).get("nodes") or []
    for c in reversed(comments):  # only the last maintainer comment counts
        if isinstance(c, dict) and c.get("authorAssociation") in MAINTAINERS:
            text = cut(first_paragraph(c.get("body")))
            return f"maintainer comment: {text}" if text else "none found"
    return "none found"


@dataclass
class Candidate:
    number: int
    url: str
    closed_at: str
    symptom: str
    fix: str
    fixed_in: str
    hint: str | None
    skill: str
    rule: str
    also: list[str] = field(default_factory=list)

    def relevant_version(self) -> str | None:
        if self.fixed_in not in ("open", "unknown"):
            return self.fixed_in
        if self.fixed_in == "unknown":
            return self.hint
        return None


_URL_RE = re.compile(r"https://github\.com/[^\s`*)\]>\"]+")


def curated_urls(root: Path) -> set[str]:
    urls: set[str] = set()
    for path in sorted((root / "skills").glob("*/references/failure-modes.md")):
        text = path.read_text(encoding="utf-8", errors="replace")
        for u in _URL_RE.findall(text):
            urls.add(u.split("#", 1)[0].rstrip(".,;:!?'"))
    return urls


def read_floor(root: Path) -> str:
    path = root / VERSIONS_REL
    try:
        lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    except OSError as exc:
        raise SetupError(f"cannot read {VERSIONS_REL}: {exc}") from exc
    if not lines:
        raise SetupError(f"{VERSIONS_REL} is empty")
    vkey(lines[0])
    return lines[0]


def hint_after(closed_at: str, releases: list[Release]) -> str | None:
    """The earliest-published release after closedAt (a later patch on an old line never wins)."""
    after = [r for r in releases if r.published > closed_at]
    return min(after, key=lambda r: (r.published, vkey(r.version))).version if after else None


# ---- the run ----------------------------------------------------------------

def mine(root: Path, runner: Runner, keep_all: bool) -> tuple[list[Candidate], dict[str, int], str]:
    floor = read_floor(root)
    issues = fetch_issues(runner)
    releases = fetch_releases(runner)
    finder = FixedInFinder(runner, releases)
    curated = curated_urls(root)
    dropped = {r: 0 for r in DROP_REASONS}

    seen: set[int] = set()
    kept: list[dict] = []
    for issue in issues:
        try:
            number = int(issue["number"])
        except (KeyError, TypeError, ValueError) as exc:
            raise GhError(f"gh api graphql gave an issue without a number: {exc}") from exc
        if number in seen:
            dropped["repeated"] += 1
            continue
        seen.add(number)
        labels = {lb.lower() for lb in _labels(issue)}
        if issue.get("stateReason") == "DUPLICATE" or "duplicate" in labels:
            dropped["duplicate"] += 1
        elif "invalid" in labels:
            dropped["invalid"] += 1
        elif "wontfix" in labels:
            dropped["wontfix"] += 1
        elif str(issue.get("url", "")) in curated:
            dropped["already-curated"] += 1
        else:
            kept.append(issue)

    kept.sort(key=lambda i: int(i["number"]))
    by_pr: dict[str, Candidate] = {}
    candidates: list[Candidate] = []
    for issue in kept:
        pr = _closing_pr(issue)
        pr_url = str(pr.get("url", "")) if pr else ""
        if pr_url and pr_url in by_pr:
            by_pr[pr_url].also.append(str(issue.get("url", "")))
            dropped["shared-pr"] += 1
            continue
        closed_at = str(issue.get("closedAt") or "")
        hint = None
        sha = ((pr or {}).get("mergeCommit") or {}).get("oid")
        repo = ((pr or {}).get("repository") or {}).get("nameWithOwner")
        if issue.get("state") == "OPEN" or issue.get("stateReason") == "NOT_PLANNED":
            fixed_in = "open"
        elif pr and pr.get("merged") and repo == REPO and sha:
            fixed_in = finder.find(sha) or "unknown"
        else:
            fixed_in = "unknown"
        if fixed_in == "unknown":
            hint = hint_after(closed_at, releases)
        title = str(issue.get("title", ""))
        skill, rule = fit_issue(issue)
        cand = Candidate(int(issue["number"]), str(issue.get("url", "")), closed_at, symptom(issue),
                         fix(issue), fixed_in, hint, skill, rule)
        if pr_url:
            by_pr[pr_url] = cand
        candidates.append(cand)

    out: list[Candidate] = []
    for cand in candidates:
        ver = cand.relevant_version()
        if not keep_all and ver and vkey(ver) < vkey(floor):
            dropped["before-floor"] += 1
            continue
        out.append(cand)
    out.sort(key=lambda c: c.number)
    out.sort(key=lambda c: c.closed_at, reverse=True)
    out.sort(key=lambda c: SKILLS.index(c.skill))
    return out, dropped, floor


def render(cands: list[Candidate], floor: str, keep_all: bool) -> str:
    lines = [
        "# Failure-mode candidates",
        "",
        f"Proposed by `tools/mine_failure_modes.py` from `{REPO}` `bug` issues, closed and open.",
        f"Floor {floor}" + (" (`--all`: candidates fixed before the floor are kept)." if keep_all
                             else ": candidates fixed before it are left out."),
        "Tick `- [x] pick` on the ones to keep, confirm Fixed in, and fill Cause and",
        "Proof in story 4.8. Nothing here is a skill file.",
    ]
    for skill in SKILLS:
        group = [c for c in cands if c.skill == skill]
        lines += ["", f"## {skill} ({len(group)})"]
        for c in group:
            lines += [
                "",
                f"### #{c.number}",
                "",
                "- [ ] pick",
                f"- Symptom: {c.symptom}",
                "- Cause:",
                f"- Fix: {c.fix}",
                f"- Source: {c.url}",
                f"- Fixed in: {c.fixed_in}",
            ]
            if c.fixed_in == "unknown":
                lines.append(f"- Hint: first release after the close date: {c.hint}" if c.hint
                             else "- Hint: no release after the close date yet")
            lines.append(f"- Skill: {c.skill} (rule: {c.rule})")
            lines.append(f"- Closed: {c.closed_at or 'open'}")
            for url in c.also:
                lines.append(f"- Also: {url}")
            lines.append("- Proof:")
    return "\n".join(lines) + "\n"


def _empty_counts() -> dict:
    return {"candidates": 0, "skills": {s: 0 for s in SKILLS}, "dropped": {r: 0 for r in DROP_REASONS}}


def run(root: Path, out: Path, keep_all: bool, runner: Runner | None = None) -> tuple[dict, int]:
    result: dict = {"ok": False, "out": None, "message": "", "counts": _empty_counts(), "errors": []}
    runner = runner or make_runner(root)
    try:
        p = runner(["gh", "--version"])
        if p.returncode == 127:
            raise SetupError(f"`gh` cannot run: {(p.stderr or p.stdout).strip()[-200:]}")
        read_floor(root)
    except SetupError as exc:
        result["errors"].append(str(exc))
        result["message"] = f"setup error: {exc}"
        return result, 2
    try:
        cands, dropped, floor = mine(root, runner, keep_all)
    except GhError as exc:
        result["errors"].append(str(exc))
        result["message"] = f"gh failed; no file written: {exc}"
        return result, 1
    text = render(cands, floor, keep_all)
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(text.encode("utf-8"))
    except OSError as exc:
        result["errors"].append(f"cannot write {out}: {exc}")
        result["message"] = f"cannot write {out}: {exc}"
        return result, 1
    skills = {s: sum(1 for c in cands if c.skill == s) for s in SKILLS}
    result.update(ok=True, out=str(out),
                  counts={"candidates": len(cands), "skills": skills, "dropped": dropped},
                  message=f"{len(cands)} candidates written to {out}")
    return result, 0


class _ArgError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):  # report through the JSON summary instead of exiting
        raise _ArgError(f"{self.prog}: error: {message}")


def main(argv: list[str] | None = None, runner: Runner | None = None) -> int:
    parser = _Parser(prog="mine_failure_modes.py",
                     description="Propose failure-mode candidates from connect bug issues (R7).")
    parser.add_argument("--out", type=Path, default=None,
                        help=f"the candidates file (default: <root>/{DEFAULT_OUT_REL})")
    parser.add_argument("--all", action="store_true", dest="keep_all",
                        help="keep candidates fixed (or hinted) before the floor")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="repo root (default: this repo)")
    try:
        args = parser.parse_args(argv)
    except _ArgError as exc:
        result = {"ok": False, "out": None, "message": f"setup error: bad arguments: {exc}",
                  "counts": _empty_counts(), "errors": [str(exc), parser.format_usage().strip()]}
        print(json.dumps(result, indent=2), flush=True)
        print(f"mine_failure_modes: {result['message']}", file=sys.stderr)
        return 2
    root = args.root.resolve()
    out = args.out if args.out is not None else root / DEFAULT_OUT_REL
    result, code = run(root, out, args.keep_all, runner)
    print(json.dumps(result, indent=2), flush=True)
    print(f"mine_failure_modes: {result['message']}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
