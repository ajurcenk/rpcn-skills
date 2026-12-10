# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Propose a pin roll when Redpanda Connect publishes a newer release (AD-14, R5).

Run weekly by .github/workflows/pin-roll.yml, or by hand. Steps:

  1. Ask the GitHub API for redpanda-data/connect's releases and take the
     newest published one: drafts, prereleases and tags with a suffix
     (`v4.118.0-rc1`) never count. Sends GITHUB_TOKEN as a header when set.
  2. When it is not newer than the newest pin (the last line of
     tools/rpcn_versions.txt), print "up to date" and exit 0.
  3. When a `pin-roll/v<version>` branch or an open pull request for it is
     already there, say so and exit 0.
  4. Refuse unless the tracked tree is clean, HEAD is the base branch (main),
     and it equals origin/<base> after a `git fetch`. Then fetch and check the new binary (tools/fetch_rpcn.py), replace the newest
     pin in tools/rpcn_versions.txt (the floor, the first line, never
     changes), and run tools/gen_refs.py (index, REFS_VERSION, the SKILL.md
     rpcn-refs-version stamps, skills sync); every file it writes is committed.
     A failure from here until the push puts the tree back as it was found
     (tracked files restored, new files removed, the local branch deleted).
  5. Commit on a new `pin-roll/v<version>` branch, push it, and open a pull
     request whose body is the checklist of what the job cannot do (evals,
     SOURCES.md proofs, re-proving each fact in tools/shared/facts/ and
     moving its "Applies to" upper end, tested-pin wording). It never
     merges, and never edits a fact.

`--dry-run` stops after step 3 and prints the plan (the new pins, the branch,
the pull request's title and body); it fetches, writes and pushes nothing.

The release query, the fetch, gen_refs and every git and `gh` call go through
seams (`run`'s keyword arguments) so tests replace them with fakes.

Exit 0: up to date, already proposed, planned (dry run) or proposed.
Exit 1: anything failed: the query, the fetch or check, gen_refs, git, or
`gh pr create` (then the branch stays pushed, and the message names the
repository setting that lets Actions open pull requests).

Prints one JSON object:
  {"ok": bool, "state": "up-to-date"|"already-proposed"|"planned"|"proposed"|"failed",
   "message": str, "pins": [str], "release": str|null, "branch": str|null,
   "new_pins": [str]|null, "files": [str], "pr_url": str|null,
   "title": str|null, "body": str|null, "errors": [str]}

Run: uv run tools/pin_roll.py [--dry-run] [--base main]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_rpcn  # noqa: E402
import gen_refs  # noqa: E402

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
VERSIONS_REL = "tools/rpcn_versions.txt"
RELEASES_URL = "https://api.github.com/repos/redpanda-data/connect/releases?per_page=20"
BRANCH_PREFIX = "pin-roll/v"
PR_SETTING = (
    'Settings -> Actions -> General -> Workflow permissions -> '
    '"Allow GitHub Actions to create and approve pull requests"'
)
# Files the checklist asks the maintainer to re-check for the old pin.
PIN_WORDING_FILES = (
    "SOURCES.md",
    "tools/shared/rpcn_check/SCHEMA.md",
    "skills/rpcn-author/references/questions.md",
)
# The facts files (globbed at run time) whose "Applies to" ranges name the pin;
# outside-services.md is a list of components, not facts.
FACTS_REL = "tools/shared/facts"
FACTS_SKIP = ("outside-services.md",)
MAX_MENTIONS = 80

_TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


class RollError(Exception):
    pass


@dataclass
class Proc:
    returncode: int
    stdout: str = ""
    stderr: str = ""


Runner = Callable[[list[str]], Proc]


# ---- seams (the real implementations) -------------------------------------

def query_releases(token: str | None = None) -> object:
    """The parsed JSON reply of the release list. Raises RollError on any failure."""
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "rpcn-skills-pin-roll"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(RELEASES_URL, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        raise RollError(f"release query {RELEASES_URL} failed: HTTP {exc.code} {exc.reason}") from exc
    except OSError as exc:
        raise RollError(f"release query {RELEASES_URL} failed: {exc}") from exc
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise RollError(f"release query {RELEASES_URL} gave an unreadable reply: {exc}") from exc


def fetch_binary(version: str) -> Path:
    return fetch_rpcn.fetch(version, fetch_rpcn.platform_tag())


def regenerate(root: Path) -> tuple[dict, int]:
    return gen_refs.run(root, False)


def make_runner(root: Path) -> Runner:
    def runner(args: list[str]) -> Proc:
        try:
            p = subprocess.run(args, cwd=root, capture_output=True, text=True, timeout=300, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return Proc(127, "", str(exc))
        return Proc(p.returncode, p.stdout, p.stderr)
    return runner


# ---- pure parts -------------------------------------------------------------

def vkey(version: str) -> tuple[int, int, int]:
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version)
    if not m:
        raise RollError(f"{version!r} is not a plain x.y.z version")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def newest_published(reply: object) -> str | None:
    """The newest published, non-prerelease, unsuffixed `v<x.y.z>` release, or None."""
    if not isinstance(reply, list):
        raise RollError("release query gave an unreadable reply: not a JSON list of releases")
    best: tuple[int, int, int] | None = None
    for rel in reply:
        if not isinstance(rel, dict):
            raise RollError("release query gave an unreadable reply: a release is not an object")
        if rel.get("draft") is not False or rel.get("prerelease") is not False:
            continue
        m = _TAG_RE.match(str(rel.get("tag_name", "")))
        if not m:
            continue
        key = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if best is None or key > best:
            best = key
    return None if best is None else ".".join(map(str, best))


def roll_text(text: str, new: str) -> str:
    """Replace the newest pin (the last version line) with `new`; the floor stays.

    With one version line (floor == newest pin), `new` is appended instead.
    Comments and blank lines are kept.
    """
    lines = text.splitlines(keepends=True)
    idx = [i for i, raw in enumerate(lines) if raw.split("#", 1)[0].strip()]
    if not idx:
        raise RollError(f"{VERSIONS_REL} lists no versions")
    if len(idx) == 1:
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        return "".join(lines) + new + "\n"
    i = idx[-1]
    body, sep, comment = lines[i].partition("#")
    old = body.strip()
    lines[i] = body.replace(old, new, 1) + sep + comment
    return "".join(lines)


def wording_files(root: Path) -> list[str]:
    """PIN_WORDING_FILES, then each tools/shared/facts/*.md but outside-services.md."""
    facts = sorted(p.name for p in (root / FACTS_REL).glob("*.md") if p.name not in FACTS_SKIP)
    return [*PIN_WORDING_FILES, *(f"{FACTS_REL}/{name}" for name in facts)]


def pin_mentions(root: Path, old: str) -> list[str]:
    found = []
    for rel in wording_files(root):
        path = root / rel
        if not path.is_file():
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if old in line:
                found.append(f"{rel}:{n}")
    return found


def pr_title(new: str) -> str:
    return f"Roll the newest pin to RPCN {new}"


def pr_body(old: str, new: str, floor: str, files: list[str], mentions: list[str],
            dry_run: bool = False) -> str:
    if dry_run:
        did = (f"Dry run: nothing has happened yet. The job would replace `{old}` with `{new}` in "
               f"`{VERSIONS_REL}` (the floor `{floor}` stays), fetch and check the binary, and run "
               "`tools/gen_refs.py` (the index, `REFS_VERSION`, the SKILL.md `rpcn-refs-version` stamps "
               "and the skills sync). The job never merges.")
        changed = "Files the job would change:"
    else:
        did = (f"It replaced `{old}` with `{new}` in `{VERSIONS_REL}` (the floor `{floor}` stays), "
               "fetched and checked the binary, and ran `tools/gen_refs.py` (the index, `REFS_VERSION`, "
               "the SKILL.md `rpcn-refs-version` stamps and the skills sync). The job never merges.")
        changed = "Changed by the job:"
    lines = [
        f"The weekly pin-roll job found Redpanda Connect **v{new}**, newer than the newest pin **{old}**.",
        "",
        did,
        "",
        changed,
        "",
        *[f"- `{f}`" for f in files],
        "",
        "## Left to the maintainer",
        "",
        "- [ ] Run `uv run tools/run_evals.py` locally on this branch and push the passing record "
        "(`evals/results/<date>-<hash>.json`), since the skills changed (AD-14; decision 2026-11-28). "
        "A pull request opened with `GITHUB_TOKEN` starts no CI run: that push starts it.",
        f"- [ ] Re-prove the `SOURCES.md` rows that cite `v{old}` on `v{new}` (`RPCN_TEST_BINARIES=<{floor}>:<{new}> "
        "uv run --with pytest pytest tools/shared/rpcn_check/tests`), and change a row only when its proof passes. "
        "A fact that changed is reported, not papered over.",
        f"- [ ] Re-prove each fact in `{FACTS_REL}/` on `v{new}` and move its 'Applies to' upper end to `{new}`; "
        "CI fails until every fact reaches the pin.",
        f"- [ ] Update the tested-pin wording (`{old}` -> `{new}`) in `tools/shared/rpcn_check/SCHEMA.md` "
        "and `skills/rpcn-author/references/questions.md`, then `uv run tools/sync_shared.py`. "
        "Leave example values (header examples, test fixtures) alone.",
        "- [ ] Merge only when CI is green.",
    ]
    if mentions:
        shown = mentions[:MAX_MENTIONS]
        lines += ["", f"Lines naming `{old}` in those files (some may be examples):", ""]
        lines += [f"- `{m}`" for m in shown]
        if len(mentions) > len(shown):
            lines.append(f"- ... and {len(mentions) - len(shown)} more")
    return "\n".join(lines) + "\n"


# ---- the run ----------------------------------------------------------------

def _git_ok(runner: Runner, args: list[str], what: str) -> Proc:
    p = runner(args)
    if p.returncode != 0:
        raise RollError(f"{what} failed (exit {p.returncode}): {(p.stderr or p.stdout).strip()[-400:]}")
    return p


def already_proposed(runner: Runner, branch: str) -> str | None:
    """A reason string when the branch or an open pull request for it exists."""
    p = _git_ok(runner, ["git", "ls-remote", "--heads", "origin", f"refs/heads/{branch}"],
                "git ls-remote")
    if p.stdout.strip():
        return f"branch {branch} already exists on origin"
    p = _git_ok(runner, ["gh", "pr", "list", "--head", branch, "--state", "open", "--json", "number,url"],
                "gh pr list")
    try:
        prs = json.loads(p.stdout or "[]")
    except json.JSONDecodeError as exc:
        raise RollError(f"gh pr list printed invalid JSON: {exc}") from exc
    if isinstance(prs, list) and prs:
        first = prs[0] if isinstance(prs[0], dict) else {}
        return f"an open pull request for {branch} already exists ({first.get('url', 'see gh pr list')})"
    return None


def run(
    root: Path = DEFAULT_ROOT,
    *,
    dry_run: bool = False,
    base: str = "main",
    query: Callable[[], object] | None = None,
    fetcher: Callable[[str], Path] = fetch_binary,
    regen: Callable[[Path], tuple[dict, int]] = regenerate,
    runner: Runner | None = None,
) -> tuple[dict, int]:
    if query is None:
        token = os.environ.get("GITHUB_TOKEN")
        query = lambda: query_releases(token)  # noqa: E731
    if runner is None:
        runner = make_runner(root)
    result: dict = {
        "ok": False, "state": "failed", "message": "", "pins": [], "release": None,
        "branch": None, "new_pins": None, "files": [], "pr_url": None,
        "title": None, "body": None, "errors": [],
    }

    def fail(msg: str) -> tuple[dict, int]:
        result["state"], result["ok"] = "failed", False
        result["errors"].append(msg)
        result["message"] = msg
        return result, 1

    versions_path = root / VERSIONS_REL
    try:
        original = versions_path.read_text(encoding="utf-8")
        pins = fetch_rpcn.read_versions(versions_path)
        result["pins"] = pins
        floor, old = pins[0], pins[-1]
        new = newest_published(query())
        result["release"] = new
        up_to_date = new is None or vkey(new) <= vkey(old)
    except (OSError, fetch_rpcn.FetchError, RollError) as exc:
        return fail(str(exc))

    if up_to_date:
        result.update(ok=True, state="up-to-date",
                      message=f"up to date: the newest pin {old} is at or above the newest published "
                              f"release ({new or 'none found'})")
        return result, 0

    branch = f"{BRANCH_PREFIX}{new}"
    result["branch"] = branch
    try:
        new_text = roll_text(original, new)
        result["new_pins"] = [ln.split("#", 1)[0].strip() for ln in new_text.splitlines()
                              if ln.split("#", 1)[0].strip()]
        reason = already_proposed(runner, branch)
    except RollError as exc:
        return fail(str(exc))
    if reason:
        result.update(ok=True, state="already-proposed", message=f"already proposed: {reason}; nothing pushed")
        return result, 0

    title = pr_title(new)
    result["title"] = title
    if dry_run:
        planned = [VERSIONS_REL, gen_refs.INDEX_REL, gen_refs.RPCN_CHECK_REL,
                   "skills/*/SKILL.md (rpcn-refs-version stamps)", "skills/* (sync_shared copies)"]
        result["files"] = planned
        result["body"] = pr_body(old, new, floor, planned, pin_mentions(root, old), dry_run=True)
        result.update(ok=True, state="planned",
                      message=f"dry run: would roll {old} -> {new} on {branch} and open a pull request "
                              f"into {base}; nothing changed")
        return result, 0

    # Real roll. A dirty tree would leak unrelated edits into the commit, and the
    # branch must be cut from an up-to-date base.
    try:
        p = _git_ok(runner, ["git", "status", "--porcelain", "--untracked-files=no"], "git status")
        if p.stdout.strip():
            raise RollError("the working tree has uncommitted changes; run from a clean checkout")
        head_ref = _git_ok(runner, ["git", "rev-parse", "--abbrev-ref", "HEAD"], "git rev-parse").stdout.strip()
        if head_ref != base:
            raise RollError(f"HEAD is {head_ref!r}, not {base!r}; check out {base} and re-run")
        _git_ok(runner, ["git", "fetch", "origin", base], "git fetch")
        head = _git_ok(runner, ["git", "rev-parse", "HEAD"], "git rev-parse").stdout.strip()
        remote = _git_ok(runner, ["git", "rev-parse", f"origin/{base}"], "git rev-parse").stdout.strip()
        if head != remote:
            raise RollError(f"HEAD ({head[:12]}) is not origin/{base} ({remote[:12]}); "
                            f"pull or reset {base} and re-run")
        fetcher(new)
    except RollError as exc:
        return fail(str(exc))
    except (OSError, tarfile.TarError, fetch_rpcn.FetchError) as exc:
        return fail(f"fetch or check of {new} failed: {exc}; nothing changed, no branch pushed")

    def restore(written: list[str], on_branch: bool) -> str:
        """Put the tree back as it was found (it was clean); a note on what failed, or ''."""
        notes = []
        steps = [["git", "checkout", "-f", base]] if on_branch else [["git", "checkout", "--", "."]]
        if written:
            steps.append(["git", "clean", "-f", "--", *written])  # only the untracked ones go
        if on_branch:
            steps.append(["git", "branch", "-D", branch])
        for args in steps:
            p = runner(args)
            if p.returncode != 0:
                notes.append(f"`{' '.join(args)}` failed: {(p.stderr or p.stdout).strip()[-200:]}")
        if versions_path.read_text(encoding="utf-8") != original:
            versions_path.write_text(original, encoding="utf-8")
        return f" Cleanup incomplete: {'; '.join(notes)}." if notes else " The tree was restored."

    gen: dict = {}
    try:
        versions_path.write_text(new_text, encoding="utf-8")
        gen, code = regen(root)
    except Exception as exc:  # restore the tree, then report
        written = [f["path"] for f in gen.get("files", []) if f.get("state") == "written"]
        return fail(f"gen_refs failed: {exc}; no branch pushed." + restore(written, False))
    written = [f["path"] for f in gen.get("files", []) if f.get("state") == "written"]
    if code != 0:
        errs = "; ".join(gen.get("errors", [])) or f"exit {code}"
        return fail(f"gen_refs exited {code}: {errs}; no branch pushed." + restore(written, False))

    files = [VERSIONS_REL] + written
    result["files"] = files
    body = pr_body(old, new, floor, files, pin_mentions(root, old))
    result["body"] = body

    try:
        _git_ok(runner, ["git", "checkout", "-b", branch], "git checkout -b")
    except RollError as exc:
        return fail(f"{exc}; no pull request opened." + restore(files, False))
    try:
        _git_ok(runner, ["git", "add", "--", *files], "git add")
        _git_ok(runner, ["git", "commit", "-m", f"chore: roll the newest pin to {new} (pin-roll job)\n\n"
                         f"{old} -> {new} in {VERSIONS_REL}; gen_refs regenerated the index, "
                         "REFS_VERSION, the SKILL.md rpcn-refs-version stamps and the skills' copies."], "git commit")
        _git_ok(runner, ["git", "push", "origin", f"HEAD:refs/heads/{branch}"], "git push")
    except RollError as exc:  # the branch was never pushed: drop it and go back to base
        return fail(f"{exc}; no pull request opened." + restore(files, True))

    p = runner(["gh", "pr", "create", "--base", base, "--head", branch, "--title", title, "--body", body])
    if p.returncode != 0:
        detail = (p.stderr or p.stdout).strip()[-400:]
        return fail(
            f"gh pr create was refused (exit {p.returncode}): {detail}. Branch {branch} stays pushed. "
            f"If Actions may not open pull requests, turn on {PR_SETTING}; then open the pull "
            f"request by hand (`gh pr create --head {branch}`), or delete the branch and re-run."
        )
    url = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else None
    result.update(ok=True, state="proposed", pr_url=url,
                  message=f"proposed: {old} -> {new} on {branch}" + (f", {url}" if url else ""))
    return result, 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Propose a pin roll for a newer RPCN release (R5).")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the plan and change nothing (no fetch, no write, no push)")
    parser.add_argument("--base", default="main", help="the pull request's base branch (default: main)")
    args = parser.parse_args(argv)
    result, code = run(dry_run=args.dry_run, base=args.base)
    print(json.dumps(result, indent=2))
    print(f"pin_roll: {result['message']}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
