# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Cut a plugin release from a green main: stamp, then commit and tag (R6, AD-12, AD-14).

Two steps, with the maintainer's eval run between them, so the released bytes
are the evaluated bytes (decision 2026-12-04):

  prepare <version>
      Refuses unless the preconditions below hold and the tree is clean
      (untracked files included). Then writes <version> to
        .claude-plugin/plugin.json                    "version"
        skills/*/SKILL.md                             metadata `plugin-version:`
        tools/shared/rpcn_check/rpcn_check.py         `PLUGIN_VERSION`
      runs tools/sync_shared.py (the skills' rpcn_check.py copies) and the
      validator (tools/validate_skills.py). It commits nothing. A failing
      sync or validator puts back every file it wrote (exit 1). Its last
      line tells the maintainer to run `uv run tools/run_evals.py --full`.

  tag <version>
      Re-checks the preconditions. The tree's changes must be exactly what
      `prepare <version>` writes (each file compared with prepare's output
      from HEAD) plus one passing record under evals/results/ for the current
      skills hash; any other changed file is refused and named. That record
      must be a full one, of either schema (`mode` "full", or absent on a
      schema-1 record): when only a scoped record (`mode: scoped`, or a
      schema-1 `mode: retry`) passes, it is refused. Then commits
      them as one stamp commit and tags it `v<version>` (annotated). When
      tagging fails the commit stays, and the message says how to tag by hand.

Preconditions (both steps; each failure is reported with its reason, exit 1):
  - the branch is main;
  - HEAD equals origin/main after `git fetch --no-tags origin` (local tags stay as they are);
  - the newest run of the `ci.yml` workflow on main (`gh run list`) is for
    HEAD and concluded `success`;
  - <version> is X.Y.Z and newer than HEAD's plugin.json version;
  - no tag v<version> exists, locally or on origin.

Every stamp write is byte-preserving: only the `plugin-version:` line, the
`"version"` value and the `PLUGIN_VERSION` value change. `rpcn-refs-version`
and `REFS_VERSION` belong to tools/gen_refs.py and are never touched.
retired.toml is never touched; the validator still enforces it.

The tool never pushes, never runs tools/run_evals.py and never calls Claude.
The maintainer pushes main and the tag. git and `gh` go through a runner seam
(`run(..., runner=...)`) so tests replace `gh` with a fake.

Exit 0 done; 1 refused or failed; 2 setup error (git or gh missing, the root
not a git checkout's top level, bad arguments). Bad arguments still print the
JSON summary, with `step` and `version` null and the usage error in `errors`.

Prints one JSON object:
  {"ok": bool, "step": "prepare"|"tag"|null, "version": str|null, "files": [str],
   "commit": str|null, "tag": str|null, "message": str, "errors": [str]}

Run: uv run tools/release.py prepare <version>
     uv run tools/release.py tag <version>
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_record  # noqa: E402
import sync_shared  # noqa: E402
import validate_skills  # noqa: E402
import tool_common  # noqa: E402
from tool_common import Proc, Runner  # noqa: E402,F401

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_JSON_REL = ".claude-plugin/plugin.json"
RPCN_CHECK_REL = "tools/shared/rpcn_check/rpcn_check.py"
RPCN_CHECK_SOURCE = "rpcn_check/rpcn_check.py"  # as sync_shared manifests name it
RESULTS_REL = "evals/results/"
BASE = "main"
CI_WORKFLOW = "ci.yml"
STAMP_KEY = "plugin-version"

_VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")  # always used with fullmatch
_PLUGIN_VERSION_RE = re.compile(
    r"^(?P<head>PLUGIN_VERSION\b[^=\n]*=\s*)(?P<q>[\"'])[^\"'\n]*(?P=q)", re.MULTILINE
)
_JSON_VERSION_RE = re.compile(r'^(?P<head>[ \t]*"version"[ \t]*:[ \t]*)"[^"\n]*"', re.MULTILINE)


class ReleaseError(Exception):
    """The release is refused or failed (exit 1)."""


class SetupError(Exception):
    """The tool cannot run here (exit 2)."""


# ---- pure parts -------------------------------------------------------------

def make_runner(root: Path) -> Runner:
    return tool_common.make_runner(root, 300)


def vkey(version: str) -> tuple[int, int, int]:
    return tool_common.parse_version(version, ReleaseError, "version {!r} is not X.Y.Z")


def render_plugin_json(current: str, version: str) -> str:
    matches = _JSON_VERSION_RE.findall(current)
    if len(matches) != 1:
        raise ReleaseError(f"{PLUGIN_JSON_REL} must hold exactly one \"version\" line")
    out = _JSON_VERSION_RE.sub(lambda m: f'{m.group("head")}"{version}"', current)
    try:
        if json.loads(out).get("version") != version:
            raise ReleaseError(f"{PLUGIN_JSON_REL}: the \"version\" line is not the top-level version")
    except json.JSONDecodeError as exc:
        raise ReleaseError(f"{PLUGIN_JSON_REL}: not JSON after the stamp: {exc}") from exc
    return out


def render_rpcn_check(current: str, version: str) -> str:
    if len(_PLUGIN_VERSION_RE.findall(current)) != 1:
        raise ReleaseError(f"{RPCN_CHECK_REL} must hold exactly one string `PLUGIN_VERSION` line")
    return _PLUGIN_VERSION_RE.sub(lambda m: f'{m.group("head")}{m.group("q")}{version}{m.group("q")}',
                                  current)


def render_skill_md(rel: str, current: str, version: str) -> str:
    """The SKILL.md with its metadata `plugin-version` set; only that line changes.

    The block scan is tool_common.metadata_lines, shared with tools/gen_refs.py.
    The line must already be there.
    """
    lines = current.splitlines(keepends=True)
    block = tool_common.metadata_lines(rel, lines, ReleaseError)
    stamps = [k for k in block.keys if k.key == STAMP_KEY]
    if len(stamps) > 1:
        raise ReleaseError(f"{rel} has more than one `{STAMP_KEY}:` line")
    if not stamps:
        raise ReleaseError(f"{rel} `metadata:` block has no `{STAMP_KEY}:` line")
    stamp = stamps[0]
    eol = tool_common.eol_of(lines[stamp.line])
    lines[stamp.line] = f'{stamp.indent}{STAMP_KEY}: "{version}"' + eol
    return "".join(lines)


# ---- git helpers ------------------------------------------------------------

def _ok(runner: Runner, args: list[str], what: str | None = None) -> Proc:
    p = runner(args)
    if p.returncode != 0:
        what = what or " ".join(args[:3])
        raise ReleaseError(f"{what} failed (exit {p.returncode}): {(p.stderr or p.stdout).strip()[-400:]}")
    return p


def head_text_or_none(root: Path, rel: str) -> str | None:
    """HEAD's copy of `rel`, read as bytes and decoded as UTF-8 with no newline
    translation, so it compares byte for byte with what prepare reads from disk.
    None when HEAD has no such file."""
    try:
        p = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=root, capture_output=True,
                           timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ReleaseError(f"git show HEAD:{rel} failed: {exc}") from exc
    if p.returncode != 0:
        return None
    try:
        return p.stdout.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ReleaseError(f"HEAD:{rel} is not UTF-8: {exc}") from exc


def head_text(root: Path, rel: str) -> str:
    text = head_text_or_none(root, rel)
    if text is None:
        raise ReleaseError(f"git show HEAD:{rel} failed: HEAD has no {rel}")
    return text


def changed_paths(runner: Runner) -> list[str]:
    """Every changed, staged, deleted or untracked path (gitignored ones excluded)."""
    out = _ok(runner, ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
              "git status").stdout
    parts = out.split("\0")
    paths, i = [], 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if not entry:
            continue
        status, path = entry[:2], entry[3:]
        paths.append(path)
        if "R" in status or "C" in status:
            if i < len(parts) and parts[i]:
                paths.append(parts[i])  # the rename's source
            i += 1
    return sorted(set(paths))


def skill_md_rels(runner: Runner) -> list[str]:
    out = _ok(runner, ["git", "ls-files", "-z", "--", "skills/*/SKILL.md"], "git ls-files").stdout
    return sorted(p for p in out.split("\0") if p and p.count("/") == 2)


def rpcn_check_copies(root: Path) -> list[str]:
    """Repo-relative paths of the skills' copies of rpcn_check.py (from shared.txt)."""
    shared_dir, skills_dir = root / "tools" / "shared", root / "skills"
    copies = []
    if not skills_dir.is_dir():
        return copies
    for skill_dir in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
        if not (skill_dir / sync_shared.MANIFEST).is_file():
            continue
        mappings, errors = sync_shared.parse_manifest(skill_dir, shared_dir, root)
        if errors:
            raise ReleaseError("; ".join(f"sync_shared: {e}" for e in errors))
        copies += [m.dest_path.relative_to(root).as_posix() for m in mappings
                   if m.source == RPCN_CHECK_SOURCE]
    return copies


def planned_stamps(runner: Runner, version: str, read: Callable[[str], str]) -> dict[str, str]:
    """{path: text} for the three stamp kinds, rendered from what `read` gives."""
    planned = {
        PLUGIN_JSON_REL: render_plugin_json(read(PLUGIN_JSON_REL), version),
        RPCN_CHECK_REL: render_rpcn_check(read(RPCN_CHECK_REL), version),
    }
    for rel in skill_md_rels(runner):
        planned[rel] = render_skill_md(rel, read(rel), version)
    return planned


def disk_reader(root: Path) -> Callable[[str], str]:
    """Reads the working tree without newline translation (byte-preserving)."""
    def read(rel: str) -> str:
        try:
            return (root / rel).read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise ReleaseError(f"cannot read {rel}: {exc}") from exc
    return read


# ---- preconditions ----------------------------------------------------------

def check_tools(runner: Runner, root: Path) -> None:
    for tool in ("git", "gh"):
        p = runner([tool, "--version"])
        if p.returncode == 127:
            raise SetupError(f"`{tool}` cannot run: {(p.stderr or p.stdout).strip()[-200:]}")
    p = runner(["git", "rev-parse", "--show-toplevel"])
    if p.returncode != 0:
        raise SetupError(f"{root} is not a git checkout: {(p.stderr or p.stdout).strip()[-200:]}")
    top = p.stdout.strip()
    if Path(top).resolve() != root.resolve():
        raise SetupError(f"{root} is not a checkout's root: git reports the checkout root {top}")


def preconditions(runner: Runner, root: Path, version: str) -> tuple[list[str], str | None]:
    """(reasons refused, HEAD sha). Every check runs, so every reason is reported."""
    errors: list[str] = []
    head = None

    def attempt(fn: Callable[[], None]) -> None:
        try:
            fn()
        except ReleaseError as exc:
            errors.append(str(exc))

    def branch() -> None:
        ref = _ok(runner, ["git", "rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
        if ref != BASE:
            raise ReleaseError(f"the branch is {ref!r}, not {BASE!r}; check out {BASE}")

    def synced() -> None:
        nonlocal head
        head = _ok(runner, ["git", "rev-parse", "HEAD"]).stdout.strip()
        _ok(runner, ["git", "fetch", "--no-tags", "origin"], "git fetch origin")
        remote = _ok(runner, ["git", "rev-parse", f"origin/{BASE}"]).stdout.strip()
        if head != remote:
            raise ReleaseError(f"HEAD ({head[:12]}) is not origin/{BASE} ({remote[:12]}); "
                               f"push or pull {BASE} first")

    def ci() -> None:
        p = _ok(runner, ["gh", "run", "list", "--workflow", CI_WORKFLOW, "--branch", BASE, "--limit", "1",
                         "--json", "databaseId,headSha,status,conclusion,url"], "gh run list")
        try:
            runs = json.loads(p.stdout or "[]")
        except json.JSONDecodeError as exc:
            raise ReleaseError(f"gh run list printed invalid JSON: {exc}") from exc
        if not isinstance(runs, list) or not runs or not isinstance(runs[0], dict):
            raise ReleaseError(f"no {CI_WORKFLOW} run found on {BASE}")
        run = runs[0]
        where = run.get("url") or f"run {run.get('databaseId')}"
        sha = str(run.get("headSha", ""))
        if head is None or sha != head:
            raise ReleaseError(f"the newest {CI_WORKFLOW} run on {BASE} ({where}) is for {sha[:12]}, "
                               f"not HEAD ({(head or '?')[:12]}); wait for CI on HEAD")
        if run.get("status") != "completed":
            raise ReleaseError(f"the newest {CI_WORKFLOW} run on {BASE} ({where}) is still "
                               f"{run.get('status')}; wait for it to finish")
        if run.get("conclusion") != "success":
            raise ReleaseError(f"the newest {CI_WORKFLOW} run on {BASE} ({where}) concluded "
                               f"{run.get('conclusion')!r}, not 'success'")

    def newer() -> None:
        new = vkey(version)
        try:
            current = json.loads(head_text(root, PLUGIN_JSON_REL)).get("version")
        except json.JSONDecodeError as exc:
            raise ReleaseError(f"HEAD's {PLUGIN_JSON_REL} is not JSON: {exc}") from exc
        if not isinstance(current, str) or not _VERSION_RE.fullmatch(current):
            raise ReleaseError(f"HEAD's {PLUGIN_JSON_REL} version {current!r} is not X.Y.Z")
        if new <= vkey(current):
            raise ReleaseError(f"version {version} is not newer than {PLUGIN_JSON_REL}'s {current}")

    def untagged() -> None:
        tag = f"v{version}"
        local = _ok(runner, ["git", "tag", "--list", tag]).stdout.strip()
        if local:
            raise ReleaseError(f"tag {tag} already exists locally")
        remote = _ok(runner, ["git", "ls-remote", "--tags", "origin", f"refs/tags/{tag}"],
                     "git ls-remote").stdout.strip()
        if remote:
            raise ReleaseError(f"tag {tag} already exists on origin")

    for fn in (branch, synced, ci, newer, untagged):
        attempt(fn)
    return errors, head


# ---- the steps --------------------------------------------------------------

def _validate(root: Path) -> tuple[dict, int]:
    return validate_skills.run(root)


def _validator_errors(report: dict) -> list[str]:
    msgs = list(report.get("errors", []))
    for skill in report.get("skills", []):
        msgs += [f"{skill.get('skill')}: [{e['rule']}] {e['message']}" for e in skill.get("errors", [])]
    msgs += [f"[{e['rule']}] {e['message']}" for e in report.get("evals", []) + report.get("repo", [])]
    return msgs


def prepare(root: Path, version: str, runner: Runner, result: dict,
            validate: Callable[[Path], tuple[dict, int]]) -> int:
    dirty = changed_paths(runner)
    if dirty:
        shown = ", ".join(dirty[:20]) + (f" and {len(dirty) - 20} more" if len(dirty) > 20 else "")
        raise ReleaseError(f"the tree is not clean (untracked files count): {shown}")
    planned = planned_stamps(runner, version, disk_reader(root))  # the tree is clean: HEAD's bytes
    copies = rpcn_check_copies(root)

    originals: dict[str, bytes | None] = {}
    for rel in list(planned) + copies:
        path = root / rel
        originals[rel] = path.read_bytes() if path.is_file() else None

    def restore() -> str:
        notes = []
        for rel, data in originals.items():
            path = root / rel
            try:
                if data is None:
                    path.unlink(missing_ok=True)
                elif not path.is_file() or path.read_bytes() != data:
                    path.write_bytes(data)
            except OSError as exc:
                notes.append(f"{rel}: {exc}")
        return f" Restore incomplete: {'; '.join(notes)}." if notes else " Every file it wrote was restored."

    written: list[str] = []
    try:
        for rel, text in planned.items():
            data = text.encode("utf-8")
            if (root / rel).read_bytes() != data:
                (root / rel).write_bytes(data)
                written.append(rel)
        synced, code = sync_shared.run(root, False)
        if code != 0:
            raise ReleaseError("sync_shared failed: " + ("; ".join(synced.get("errors", [])) or f"exit {code}"))
        written += [f"skills/{c['skill']}/{c['dest']}" for c in synced["copies"] if c["state"] == "written"]
        report, vcode = validate(root)
        if vcode != 0:
            raise ReleaseError(f"the validator exited {vcode}: " + "; ".join(_validator_errors(report)[:20]))
    except Exception as exc:  # noqa: BLE001  restore the tree, then report
        result["errors"].append(str(exc))
        result["message"] = f"prepare {version} failed: {exc}." + restore()
        return 1
    result["files"] = sorted(set(written))
    result["ok"] = True
    result["message"] = (
        f"prepared {version}: {len(result['files'])} files stamped, the validator passes, nothing committed. "
        f"Next: run `uv run tools/run_evals.py --full`, then `uv run tools/release.py tag {version}`."
    )
    return 0


def find_passing_full(root: Path, full_hash: str) -> Path | None:
    """The newest passing full record (`mode` "full", or absent on schema 1;
    never "scoped" or "retry") for exactly this hash, or None; RecordError
    when a candidate is malformed."""
    found = None
    for path in eval_record.candidate_records(root, full_hash):
        data = eval_record.load_record(path)
        if data["skills_hash"] == full_hash and data["passed"] is True and data.get("mode", "full") == "full":
            found = path
    return found


def tag(root: Path, version: str, runner: Runner, result: dict,
        validate: Callable[[Path], tuple[dict, int]]) -> int:
    name = f"v{version}"
    planned = planned_stamps(runner, version, lambda rel: head_text(root, rel))
    src = planned[RPCN_CHECK_REL]
    for rel in rpcn_check_copies(root):
        planned[rel] = src
    expected = {rel: text for rel, text in planned.items() if head_text_or_none(root, rel) != text}

    changed = set(changed_paths(runner))
    problems: list[str] = []
    missing = sorted(set(expected) - changed)
    if missing:
        problems.append(f"files prepare {version} writes are unchanged: {', '.join(missing)}; "
                        f"run `uv run tools/release.py prepare {version}`")
    for rel in sorted(set(expected) & changed):
        path = root / rel
        if not path.is_file() or path.read_bytes() != expected[rel].encode("utf-8"):
            problems.append(f"{rel} differs from what prepare {version} writes")

    full = eval_record.skills_hash(root)
    try:
        passing = eval_record.find_passing(root, full)
        passing_full = find_passing_full(root, full)
    except eval_record.RecordError as exc:
        passing = passing_full = None
        problems.append(str(exc))
    found = passing.relative_to(root).as_posix() if passing else None
    record = passing_full.relative_to(root).as_posix() if passing_full else None
    if passing is not None and passing_full is None:
        # Only a scoped or retry record passes: it carries passes over; a release proves every run anew.
        mode = eval_record.load_record(passing).get("mode")
        problems.append(f"the passing record {found} for skills hash {full[:12]} is a {mode} record (mode: {mode}); "
                        "a release needs a full record: run `uv run tools/run_evals.py --full`")
        record = None
    elif record is None or record not in changed:
        problems.append(f"no new passing record under {RESULTS_REL} for skills hash {full[:12]} ({full}); "
                        "run `uv run tools/run_evals.py --full`")
        record = None
    # the record in use, or the refused scoped record (already named above)
    named = record or (found if passing_full is None else None)
    extra = sorted(changed - set(expected) - ({named} if named else set()))
    if extra:
        problems.append(f"changes other than the stamps and one record: {', '.join(extra)}")
    if problems:
        raise ReleaseError("; ".join(problems))

    report, vcode = validate(root)
    if vcode != 0:
        raise ReleaseError(f"the validator exited {vcode}: " + "; ".join(_validator_errors(report)[:20]))

    files = sorted(expected) + [record]
    result["files"] = files
    _ok(runner, ["git", "add", "--", *files], "git add")
    _ok(runner, ["git", "commit", "-m",
                 f"release: {name}\n\nStamp plugin-version {version} in plugin.json, every SKILL.md and "
                 f"rpcn_check.py (tools/release.py), with the eval record {record}."], "git commit")
    sha = _ok(runner, ["git", "rev-parse", "HEAD"]).stdout.strip()
    result["commit"] = sha
    p = runner(["git", "tag", "-a", name, "-m", f"rpcn-skills {name}", sha])
    if p.returncode != 0:
        detail = (p.stderr or p.stdout).strip()[-400:]
        result["errors"].append(f"git tag failed (exit {p.returncode}): {detail}")
        result["message"] = (f"committed {sha[:12]} but tagging failed: {detail}. The commit stays; tag it by "
                             f"hand: `git tag -a {name} -m 'rpcn-skills {name}' {sha}`, then push "
                             f"`git push origin {BASE} {name}`.")
        return 1
    result["tag"] = name
    result["ok"] = True
    result["message"] = (f"released {name}: stamp commit {sha[:12]}, tagged {name}; nothing pushed. "
                         f"Push with `git push origin {BASE} {name}`.")
    return 0


def run(
    root: Path,
    step: str,
    version: str,
    *,
    runner: Runner | None = None,
    validate: Callable[[Path], tuple[dict, int]] = _validate,
) -> tuple[dict, int]:
    if runner is None:
        runner = make_runner(root)
    result: dict = {"ok": False, "step": step, "version": version, "files": [], "commit": None,
                    "tag": None, "message": "", "errors": []}
    try:
        check_tools(runner, root)
    except SetupError as exc:
        result["errors"].append(str(exc))
        result["message"] = f"setup error: {exc}"
        return result, 2
    errors, _head = preconditions(runner, root, version)
    if errors:
        result["errors"] = errors
        result["message"] = f"{step} {version} refused: " + "; ".join(errors)
        return result, 1
    step_fn = prepare if step == "prepare" else tag
    try:
        return result, step_fn(root, version, runner, result, validate)
    except (ReleaseError, eval_record.HashError, OSError) as exc:
        result["errors"].append(str(exc))
        result["message"] = f"{step} {version} refused: {exc}"
        return result, 1


_ArgError = tool_common.ArgError
_Parser = tool_common.JsonArgParser


def main(argv: list[str] | None = None) -> int:
    parser = _Parser(description="Stamp and tag a plugin release from a green main (R6).")
    parser.add_argument("step", choices=("prepare", "tag"),
                        help="prepare: write the stamps; tag: commit them with the eval record and tag")
    parser.add_argument("version", help="the new plugin version, X.Y.Z")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="repo root (default: this repo)")
    try:
        args = parser.parse_args(argv)
    except _ArgError as exc:
        result = {"ok": False, "step": None, "version": None, "files": [], "commit": None, "tag": None,
                  "message": f"setup error: bad arguments: {exc}", "errors": [str(exc), parser.format_usage().strip()]}
        print(json.dumps(result, indent=2), flush=True)
        print(f"release: {result['message']}", file=sys.stderr)
        return 2
    result, code = run(args.root.resolve(), args.step, args.version)
    print(json.dumps(result, indent=2), flush=True)
    print(f"release: {result['message']}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
