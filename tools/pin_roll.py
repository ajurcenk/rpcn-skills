# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Propose a pin roll when Redpanda Connect publishes a newer release (AD-14, R5).

Run weekly by .github/workflows/pin-roll.yml, or by hand. Steps:

  1. Ask the GitHub API for redpanda-data/connect's releases and take the
     newest published one: drafts, prereleases and tags with a suffix
     (`v4.118.0-rc1`) never count. Sends GITHUB_TOKEN as a header when set.
  2. When it is not newer than the newest pin (the last line of
     tools/rpcn_versions.txt), print "up to date" and exit 0.
  3. When an open pull request for the `pin-roll/v<version>` branch is
     already there, say so and exit 0. When the branch is on origin with no
     open pull request (it was closed unmerged), fail with state
     `stale-branch`: the maintainer deletes the branch or reopens its pull
     request. The job never deletes a branch, which may hold their commits.
  4. Refuse unless the tracked tree is clean, HEAD is the base branch (main),
     and it equals origin/<base> after a `git fetch`. Then fetch and check the new binary (tools/fetch_rpcn.py), replace the newest
     pin in tools/rpcn_versions.txt (the floor, the first line, never
     changes), and run tools/gen_refs.py (index, source index, REFS_VERSION,
     the SKILL.md rpcn-refs-version stamps, skills sync); every file it writes
     is committed. A listed component with no registering file fails the roll
     with state `source-gap`.
     A failure from here until the push puts the tree back as it was found
     (tracked files restored, the local branch deleted, and every untracked
     file that was not there before gen_refs ran removed).
  5. Run tools/validate_skills.py on the rolled tree, in-process. Its result
     goes in the pull request body as information only and never changes
     the exit code: a fresh roll fails the facts' "Applies to" ranges until
     the maintainer re-proves them.
  6. Commit on a new `pin-roll/v<version>` branch, push it, and open a pull
     request whose body is the checklist of what the job cannot do (evals,
     SOURCES.md proofs, re-proving each fact in tools/shared/facts/ and
     moving its "Applies to" upper end, a source-index spot check,
     tested-pin wording, the local test project's checks) and the
     validator's result. It never merges, and
     never edits a fact.
  7. Close each open pull request whose head is exactly `pin-roll/v<X.Y.Z>`
     with X.Y.Z older than the new version, with a comment naming the new
     one. Its branch is kept. A refused close is reported in `message` and
     `errors`; the exit code stays 0 and the new pull request stays open.

`--dry-run` stops after step 3 and prints the plan (the new pins, the branch,
the pull request's title and body); it fetches, writes and pushes nothing.

The release query, the fetch, gen_refs and every git and `gh` call go through
seams (`run`'s keyword arguments) so tests replace them with fakes.

Exit 0: up to date, already proposed, planned (dry run) or proposed (even
when the validator found errors or an older roll could not be closed).
Exit 1: a stale branch (state `stale-branch`), a source-index gap (state
`source-gap`: a component a pin lists has no registering file in the connect
or benthos source, so gen_refs writes no index), or anything failed: the
query,
the fetch or check, gen_refs, git, or `gh pr create` (then the branch stays
pushed, and the message names the repository setting that lets Actions open
pull requests).

Prints one JSON object:
  {"ok": bool,
   "state": "up-to-date"|"already-proposed"|"stale-branch"|"source-gap"|"planned"|"proposed"|"failed",
   "message": str, "pins": [str], "release": str|null, "branch": str|null,
   "new_pins": [str]|null, "files": [str], "pr_url": str|null,
   "title": str|null, "body": str|null,
   "validator": {"ran": bool, "errors": [str], "reason": str}|null,
   "superseded": [int], "errors": [str],
   "source_gaps": [{"pin": str, "missing": [str]}]|null}

Run: uv run tools/pin_roll.py [--dry-run] [--base main] [--root DIR]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tarfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_rpcn  # noqa: E402
import gen_refs  # noqa: E402
import tool_common  # noqa: E402
from tool_common import Proc, Runner  # noqa: E402,F401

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
MAX_VALIDATOR_ERRORS = 80
# The sibling project that runs the end-to-end scenarios (AD-13).
TEST_PROJECT = "../rpcn-test-skills"

_TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


class RollError(Exception):
    pass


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


def validate_tree(root: Path) -> tuple[dict, int]:
    """tools/validate_skills.py's run(), in-process. Imported here so a missing
    dependency is reported in the pull request body instead of stopping the job."""
    import validate_skills
    return validate_skills.run(root)


def make_runner(root: Path) -> Runner:
    return tool_common.make_runner(root, 300)


# ---- pure parts -------------------------------------------------------------

def vkey(version: str) -> tuple[int, int, int]:
    return tool_common.parse_version(version, RollError)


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


def validator_summary(report: dict, code: int) -> dict:
    """{"ran", "errors", "reason"} from validate_skills.run's result.

    Exit 2 means the validator could not run; its setup errors are the reason.
    """
    if code == 2 or report.get("errors"):
        return {"ran": False, "errors": [],
                "reason": "; ".join(str(e) for e in report.get("errors", [])) or f"exit {code}"}
    errors = []
    for skill in report.get("skills", []):
        for e in skill.get("errors", []):
            errors.append(f"{skill.get('skill')}: [{e.get('rule')}] {e.get('message')}")
    for where in ("evals", "repo"):
        for e in report.get(where, []):
            errors.append(f"{where}: [{e.get('rule')}] {e.get('message')}")
    if code != 0 and not errors:
        errors.append(f"the validator exited {code} with no error listed")
    return {"ran": True, "errors": errors, "reason": ""}


def validator_section(validation: dict) -> list[str]:
    lines = ["", "## Validator on the rolled tree", "",
             "Information only: the job's result does not depend on it. After a roll, each fact's "
             "'Applies to' range fails until it is re-proved and moved (see the checklist).", ""]
    if not validation["ran"]:
        lines.append(f"`tools/validate_skills.py` could not run on the rolled tree: {validation['reason']}")
        return lines
    errors = validation["errors"]
    if not errors:
        lines.append("`tools/validate_skills.py` passed on the rolled tree.")
        return lines
    shown = errors[:MAX_VALIDATOR_ERRORS]
    lines += [f"`tools/validate_skills.py` found {len(errors)} error(s) on the rolled tree:", ""]
    lines += [f"- {e}" for e in shown]
    if len(errors) > len(shown):
        lines.append(f"- ... and {len(errors) - len(shown)} more")
    return lines


def pr_body(old: str, new: str, floor: str, files: list[str], mentions: list[str],
            dry_run: bool = False, validation: dict | None = None) -> str:
    if dry_run:
        did = (f"Dry run: nothing has happened yet. The job would replace `{old}` with `{new}` in "
               f"`{VERSIONS_REL}` (the floor `{floor}` stays), fetch and check the binary, and run "
               "`tools/gen_refs.py` (the index, the source index `source-index.json`, `REFS_VERSION`, the "
               "SKILL.md `rpcn-refs-version` stamps and the skills sync). The job never merges.")
        changed = "Files the job would change:"
    else:
        did = (f"It replaced `{old}` with `{new}` in `{VERSIONS_REL}` (the floor `{floor}` stays), "
               "fetched and checked the binary, and ran `tools/gen_refs.py` (the index, the source index "
               "`source-index.json`, `REFS_VERSION`, the SKILL.md `rpcn-refs-version` stamps and the "
               "skills sync). The job never merges.")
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
        f"- [ ] Spot-check `{gen_refs.SOURCE_INDEX_REL}` on `v{new}` (the job already failed any roll with a "
        "component that has no registering file): fetch a component whose file moved with "
        f"`RPCN_BINARY=<{new}> uv run tools/shared/rpcn_check/rpcn_check.py source <category> <name>`.",
        f"- [ ] Update the tested-pin wording (`{old}` -> `{new}`) in `tools/shared/rpcn_check/SCHEMA.md` "
        "and `skills/rpcn-author/references/questions.md`, then `uv run tools/sync_shared.py`. "
        "Leave example values (header examples, test fixtures) alone.",
        f"- [ ] Update the local test project's checks that name `v{old}` or `{old}` "
        f"(`{TEST_PROJECT}`, such as the `newer_binary` scenarios) to `{new}`, then run its tests "
        "(`uv run tests/test_run_scenarios.py`) before the eval record.",
        "- [ ] Merge only when CI is green.",
    ]
    if mentions:
        shown = mentions[:MAX_MENTIONS]
        lines += ["", f"Lines naming `{old}` in those files (some may be examples):", ""]
        lines += [f"- `{m}`" for m in shown]
        if len(mentions) > len(shown):
            lines.append(f"- ... and {len(mentions) - len(shown)} more")
    if validation is not None:
        lines += validator_section(validation)
    return "\n".join(lines) + "\n"


# ---- the run ----------------------------------------------------------------

def _git_ok(runner: Runner, args: list[str], what: str) -> Proc:
    p = runner(args)
    if p.returncode != 0:
        raise RollError(f"{what} failed (exit {p.returncode}): {(p.stderr or p.stdout).strip()[-400:]}")
    return p


def _json_list(p: Proc, what: str) -> list:
    try:
        data = json.loads(p.stdout or "[]")
    except json.JSONDecodeError as exc:
        raise RollError(f"{what} printed invalid JSON: {exc}") from exc
    if not isinstance(data, list):
        raise RollError(f"{what} printed JSON that is not a list")
    return data


def existing_proposal(runner: Runner, branch: str) -> tuple[str, str] | None:
    """("already-proposed", reason) when an open pull request for the branch exists,
    ("stale-branch", reason) when only the branch is on origin, else None. Read-only."""
    p = _git_ok(runner, ["git", "ls-remote", "--heads", "origin", f"refs/heads/{branch}"],
                "git ls-remote")
    branch_exists = bool(p.stdout.strip())
    p = _git_ok(runner, ["gh", "pr", "list", "--head", branch, "--state", "open", "--json", "number,url"],
                "gh pr list")
    prs = _json_list(p, "gh pr list")
    if prs:
        first = prs[0] if isinstance(prs[0], dict) else {}
        return ("already-proposed",
                f"an open pull request for {branch} already exists ({first.get('url', 'see gh pr list')})")
    if branch_exists:
        return ("stale-branch",
                f"branch {branch} is on origin with no open pull request (closed unmerged?). "
                f"Delete it (`git push origin --delete {branch}`) or reopen its pull request, then re-run; "
                "the job never deletes a branch, which may hold maintainer commits. Nothing pushed or closed")
    return None


def older_rolls(prs: list, new: str) -> list[dict]:
    """The open pull requests whose head is exactly `pin-roll/v<X.Y.Z>`, X.Y.Z older than new,
    on this repository: a fork's branch of the same name (`isCrossRepository` not false) is skipped."""
    found = []
    for pr in prs:
        if not isinstance(pr, dict) or pr.get("isCrossRepository") is not False:
            continue
        head = pr.get("headRefName")
        if not isinstance(head, str) or not head.startswith(BRANCH_PREFIX):
            continue
        try:
            older = vkey(head[len(BRANCH_PREFIX):]) < vkey(new)
        except RollError:
            continue
        if older and isinstance(pr.get("number"), int) and not isinstance(pr.get("number"), bool):
            found.append(pr)
    return found


def supersede(runner: Runner, new: str, url: str | None, branch: str) -> tuple[list[int], list[str]]:
    """Close older open rolls with a comment naming the new one; never delete a branch.

    Returns (closed numbers, problems). Problems never fail the job."""
    p = runner(["gh", "pr", "list", "--state", "open", "--limit", "200",
                "--json", "number,headRefName,url,isCrossRepository"])
    if p.returncode != 0:
        return [], [f"gh pr list (older rolls) failed (exit {p.returncode}): "
                    f"{(p.stderr or p.stdout).strip()[-200:]}; no older roll closed"]
    try:
        prs = _json_list(p, "gh pr list (older rolls)")
    except RollError as exc:
        return [], [f"{exc}; no older roll closed"]
    closed, problems = [], []
    comment = f"Superseded by {url or branch} (v{new})."
    for pr in older_rolls(prs, new):
        n = pr["number"]
        c = runner(["gh", "pr", "close", str(n), "--comment", comment])
        if c.returncode != 0:
            problems.append(f"gh pr close {n} ({pr.get('headRefName')}) was refused (exit {c.returncode}): "
                            f"{(c.stderr or c.stdout).strip()[-200:]}; close it by hand")
        else:
            closed.append(n)
    return closed, problems


def run(
    root: Path = DEFAULT_ROOT,
    *,
    dry_run: bool = False,
    base: str = "main",
    query: Callable[[], object] | None = None,
    fetcher: Callable[[str], Path] = fetch_binary,
    regen: Callable[[Path], tuple[dict, int]] = regenerate,
    validator: Callable[[Path], tuple[dict, int]] = validate_tree,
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
        "title": None, "body": None, "validator": None, "superseded": [], "errors": [], "source_gaps": None,
    }

    def fail(msg: str) -> tuple[dict, int]:
        result["state"], result["ok"] = "failed", False
        result["errors"].append(msg)
        result["message"] = msg
        return result, 1

    # The real fetcher writes into this repo's .cache/rpcn, where gen_refs on
    # another tree would never look: a real roll runs on this repo only.
    if not dry_run and fetcher is fetch_binary and Path(root).resolve() != DEFAULT_ROOT:
        return fail("`--root` other than this repo is only for `--dry-run`")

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
        existing = existing_proposal(runner, branch)
    except RollError as exc:
        return fail(str(exc))
    if existing and existing[0] == "already-proposed":
        result.update(ok=True, state="already-proposed",
                      message=f"already proposed: {existing[1]}; nothing pushed")
        return result, 0
    if existing:
        msg = f"stale branch: {existing[1]}"
        result.update(ok=False, state="stale-branch", message=msg)
        result["errors"].append(msg)
        return result, 1

    title = pr_title(new)
    result["title"] = title
    if dry_run:
        planned = [VERSIONS_REL, gen_refs.INDEX_REL, gen_refs.SOURCE_INDEX_REL, gen_refs.RPCN_CHECK_REL,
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

    def untracked() -> set[str]:
        p = _git_ok(runner, ["git", "ls-files", "-z", "--others", "--exclude-standard"], "git ls-files")
        return {f for f in p.stdout.split("\0") if f}

    # The untracked files before gen_refs runs: a failure removes only the new ones.
    try:
        before_untracked = untracked()
    except RollError as exc:
        return fail(f"{exc}; nothing changed, no branch pushed")

    def restore(written: list[str], on_branch: bool) -> str:
        """Put the tree back as it was found (it was clean); a note on what was removed or failed."""
        notes = []

        def step(args: list[str]) -> bool:
            p = runner(args)
            if p.returncode != 0:
                notes.append(f"`{' '.join(args)}` failed: {(p.stderr or p.stdout).strip()[-200:]}")
            return p.returncode == 0

        step(["git", "checkout", "-f", base] if on_branch else ["git", "checkout", "--", "."])
        try:
            new_files = sorted(untracked() - before_untracked)
        except RollError as exc:
            notes.append(str(exc))
            new_files = []
        # Only files that were not untracked before the run go: a pre-existing
        # untracked file gen_refs overwrote is the maintainer's, and stays.
        targets = sorted((set(new_files) | set(written)) - before_untracked)
        cleaned = step(["git", "clean", "-f", "--", *targets]) if targets else True
        if on_branch:
            step(["git", "branch", "-D", branch])
        if versions_path.read_text(encoding="utf-8") != original:
            versions_path.write_text(original, encoding="utf-8")
        removed = f" Removed the new files: {', '.join(new_files)}." if new_files and cleaned else ""
        if notes:
            return f" Cleanup incomplete: {'; '.join(notes)}.{removed}"
        return f" The tree was restored.{removed}"

    gen: dict = {}
    try:
        versions_path.write_text(new_text, encoding="utf-8")
        gen, code = regen(root)
    except Exception as exc:  # restore the tree, then report
        written = [f["path"] for f in gen.get("files", []) if f.get("state") == "written"]
        return fail(f"gen_refs failed: {exc}; no branch pushed." + restore(written, False))
    written = [f["path"] for f in gen.get("files", []) if f.get("state") == "written"]
    if code != 0:
        gaps = gen.get("source_gaps")
        if gaps:
            result["source_gaps"] = gaps
            named = "; ".join(f"{g['pin']}: {', '.join(g['missing'])}" for g in gaps)
            out = fail(f"source index gap: no registering file in the connect or benthos source for "
                       f"{named}. Check the registration rules (file_registrations in "
                       "tools/shared/rpcn_check/rpcn_check.py, and the build-tag skip in tools/gen_refs.py) "
                       "against that tag; no branch pushed." + restore(written, False))
            result["state"] = "source-gap"
            return out
        errs = "; ".join(gen.get("errors", [])) or f"exit {code}"
        return fail(f"gen_refs exited {code}: {errs}; no branch pushed." + restore(written, False))

    files = [VERSIONS_REL] + written
    result["files"] = files
    try:
        report, vcode = validator(root)
        validation = validator_summary(report, vcode)
    except Exception as exc:  # information only: a crash is reported, never fatal
        validation = {"ran": False, "errors": [], "reason": f"{type(exc).__name__}: {exc}"}
    result["validator"] = validation
    body = pr_body(old, new, floor, files, pin_mentions(root, old), validation=validation)
    result["body"] = body

    try:
        _git_ok(runner, ["git", "checkout", "-b", branch], "git checkout -b")
    except RollError as exc:
        return fail(f"{exc}; no pull request opened." + restore(files, False))
    try:
        _git_ok(runner, ["git", "add", "--", *files], "git add")
        _git_ok(runner, ["git", "commit", "-m", f"chore: roll the newest pin to {new} (pin-roll job)\n\n"
                         f"{old} -> {new} in {VERSIONS_REL}; gen_refs regenerated the index, "
                         "the source index source-index.json, REFS_VERSION, the SKILL.md rpcn-refs-version stamps and the skills' copies."], "git commit")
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
    message = f"proposed: {old} -> {new} on {branch}" + (f", {url}" if url else "")
    closed, problems = supersede(runner, new, url, branch)
    result["superseded"] = closed
    if closed:
        message += f"; closed the older roll(s) {', '.join(f'#{n}' for n in closed)} (branches kept)"
    if problems:
        result["errors"].extend(problems)
        message += "; " + "; ".join(problems)
    result.update(ok=True, state="proposed", pr_url=url, message=message)
    return result, 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Propose a pin roll for a newer RPCN release (R5).")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the plan and change nothing (no fetch, no write, no push)")
    parser.add_argument("--base", default="main", help="the pull request's base branch (default: main)")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="repo root (default: this repo); another tree is only for --dry-run")
    args = parser.parse_args(argv)
    result, code = run(args.root.resolve(), dry_run=args.dry_run, base=args.base)
    print(json.dumps(result, indent=2))
    print(f"pin_roll: {result['message']}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
