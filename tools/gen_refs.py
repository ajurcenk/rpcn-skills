# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Generate the component index for the newest pin, or check it (AD-5, AD-11).

Reads the pinned Redpanda Connect binaries cached by tools/fetch_rpcn.py in
`.cache/rpcn/<v>/redpanda-connect`, with the versions taken from
tools/rpcn_versions.txt. The newest pin (the last line) gives the index; the
floor (the first line) gives the components removed since the floor. Each
binary is asked once: `list --format json-full`, reading each component's
`status` (stable, beta, experimental, deprecated, or what else the binary says).

Writes three things:
  tools/shared/generated/components.json
      {"schema": 1, "generated_by": "tools/gen_refs.py",
       "pin": "<newest>", "floor": "<floor>",
       "components": {category: {name: status}},
       "removed_since_floor": {category: [name, ...]}}
      Sorted keys and names, indent 2, a trailing newline; no timestamps or
      paths, so two runs on the same pins give the same bytes.
  the `REFS_VERSION = ...` line of tools/shared/rpcn_check/rpcn_check.py,
      set to the newest pin; then the skills' copies are re-synced
      (tools/sync_shared.py).
  the `rpcn-refs-version: "<pin>"` line in the `metadata:` block of each
      skills/*/SKILL.md frontmatter, set to the newest pin (R3, AD-12). When
      the line is absent it is added directly after `plugin-version:`; every
      other byte of the file stays as it is. gen_refs owns this stamp; the
      release tool stamps only `plugin-version`.

The index serves the checks only (the validator, rpcn_check's refs_version).
It is never copied into a skill, and nobody edits it by hand.

Modes:
  generate (default)  write the files that differ, then sync. Exit 0.
  --check             change nothing; exit 1 when the index, the
                      REFS_VERSION line or a SKILL.md `rpcn-refs-version`
                      stamp differs from a fresh run, naming each file.

Exit 2 for an environment error (a pinned binary missing or failing, an
unreadable versions file, no REFS_VERSION line, a SKILL.md whose frontmatter
has no `metadata:` block with a `plugin-version:` line, an invalid skill
manifest);
nothing is written then. The manifests are validated before any write; only a
copy that fails while being written (an OS error) can leave the two files
written and the skills unsynced, and re-running syncs them.

Prints one JSON object:
  {"ok": bool, "mode": "generate"|"check", "pin": str|null, "floor": str|null,
   "files": [{"path", "state"}], "errors": [str]}
  where state is "written", "unchanged" (generate), "ok" or "differs" (check).

Run: uv run tools/gen_refs.py [--check] [--root <dir>]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_rpcn  # noqa: E402
import sync_shared  # noqa: E402

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
INDEX_REL = "tools/shared/generated/components.json"
RPCN_CHECK_REL = "tools/shared/rpcn_check/rpcn_check.py"
INDEX_SCHEMA = 1
LIST_TIMEOUT_S = 120
FETCH_HINT = "run `uv run tools/fetch_rpcn.py`"
# Top-level json-full keys that are not component categories.
NON_CATEGORIES = {"version", "date", "docs_format", "config"}

_REFS_LINE_RE = re.compile(r"^REFS_VERSION\b.*$", re.MULTILINE)
# Inside a SKILL.md `metadata:` block: an indented key line.
_META_KEY_RE = re.compile(r"^(?P<indent>[ \t]+)(?P<key>[A-Za-z0-9_-]+):")
SKILL_STAMP_KEY = "rpcn-refs-version"


class GenError(Exception):
    """The environment cannot produce the index (exit 2)."""


def refs_line(pin: str) -> str:
    return f'REFS_VERSION: str | None = "{pin}"  # the newest pin, written by tools/gen_refs.py'


def binary_path(root: Path, version: str) -> Path:
    return root / ".cache" / "rpcn" / version / fetch_rpcn.BINARY_NAME


def read_components(binary: Path, version: str) -> dict[str, dict[str, str]]:
    """{category: {name: status}} from one `list --format json-full` call."""
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise GenError(f"pinned binary {version} missing at {binary}; {FETCH_HINT}")
    try:
        proc = subprocess.run(
            [str(binary), "list", "--format", "json-full"],
            capture_output=True, text=True, timeout=LIST_TIMEOUT_S, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GenError(f"{binary} list failed: {exc}; {FETCH_HINT}") from exc
    if proc.returncode != 0:
        raise GenError(f"{binary} list exited {proc.returncode}: {proc.stderr.strip()[-300:]}")
    try:
        parsed = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise GenError(f"{binary} list printed invalid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise GenError(f"{binary} list printed JSON that is not an object")
    got = str(parsed.get("version", "")).removeprefix("v")
    if got != version:
        raise GenError(f"{binary} reports version {got!r}, expected {version!r}; {FETCH_HINT}")

    categories: dict[str, dict[str, str]] = {}
    for category, items in parsed.items():
        if category in NON_CATEGORIES or not isinstance(items, list):
            continue
        entries = {}
        for item in items:
            if isinstance(item, dict) and isinstance(item.get("name"), str):
                entries[item["name"]] = str(item.get("status") or "")
        categories[category] = entries
    if not categories:
        raise GenError(f"{binary} list printed no component categories")
    return categories


def build_index(pin: str, floor: str, newest: dict, oldest: dict) -> dict:
    removed = {
        category: sorted(set(oldest.get(category, {})) - set(newest.get(category, {})))
        for category in sorted(set(oldest) | set(newest))
    }
    return {
        "schema": INDEX_SCHEMA,
        "generated_by": "tools/gen_refs.py",
        "pin": pin,
        "floor": floor,
        "components": newest,
        "removed_since_floor": removed,
    }


def render_index(index: dict) -> bytes:
    return (json.dumps(index, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def render_rpcn_check(current: str, pin: str) -> str:
    if len(_REFS_LINE_RE.findall(current)) != 1:
        raise GenError(f"{RPCN_CHECK_REL} must hold exactly one `REFS_VERSION` line")
    return _REFS_LINE_RE.sub(lambda _m: refs_line(pin), current)


def skill_stamp_line(indent: str, pin: str) -> str:
    return f'{indent}{SKILL_STAMP_KEY}: "{pin}"'


def render_skill_md(rel: str, current: str, pin: str) -> str:
    """The SKILL.md with its `rpcn-refs-version` stamp set to the pin.

    Only that one line changes, or is added after `plugin-version:`.
    """
    lines = current.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        raise GenError(f"{rel} does not open with '---' YAML frontmatter")
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip("\r\n") == "---"), None)
    if end is None:
        raise GenError(f"{rel} frontmatter is never closed")
    meta = next((i for i in range(1, end) if lines[i].rstrip("\r\n").rstrip() == "metadata:"), None)
    if meta is None:
        raise GenError(f"{rel} frontmatter has no `metadata:` block")
    stamp_at = plugin_at = None
    indent = ""
    for i in range(meta + 1, end):
        m = _META_KEY_RE.match(lines[i])
        if not m:
            stripped = lines[i].strip()
            if stripped and not stripped.startswith("#") and not lines[i][:1].isspace():
                break  # the next top-level key ends the block
            continue
        if m.group("key") == SKILL_STAMP_KEY:
            if stamp_at is not None:
                raise GenError(f"{rel} has more than one `{SKILL_STAMP_KEY}:` line")
            stamp_at = i
        elif m.group("key") == "plugin-version":
            plugin_at, indent = i, m.group("indent")
    if stamp_at is not None:
        line = lines[stamp_at]
        eol = line[len(line.rstrip("\r\n")):]
        lines[stamp_at] = skill_stamp_line(_META_KEY_RE.match(line).group("indent"), pin) + eol
    elif plugin_at is not None:
        line = lines[plugin_at]
        eol = line[len(line.rstrip("\r\n")):] or "\n"
        lines.insert(plugin_at + 1, skill_stamp_line(indent, pin) + eol)
    else:
        raise GenError(f"{rel} `metadata:` block has no `plugin-version:` line to put the stamp after")
    return "".join(lines)


def skill_md_files(root: Path) -> list[Path]:
    skills = root / "skills"
    return sorted(skills.glob("*/SKILL.md")) if skills.is_dir() else []


def _write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def run(root: Path, check: bool) -> tuple[dict, int]:
    mode = "check" if check else "generate"
    result: dict = {"ok": False, "mode": mode, "pin": None, "floor": None, "files": [], "errors": []}
    try:
        versions = fetch_rpcn.read_versions(root / "tools" / "rpcn_versions.txt")
        floor, pin = versions[0], versions[-1]
        result["pin"], result["floor"] = pin, floor
        newest = read_components(binary_path(root, pin), pin)
        oldest = newest if floor == pin else read_components(binary_path(root, floor), floor)
        rpcn_check = root / RPCN_CHECK_REL
        try:
            current_check = rpcn_check.read_text(encoding="utf-8")
        except OSError as exc:
            raise GenError(f"cannot read {RPCN_CHECK_REL}: {exc}") from exc
        wanted = {
            INDEX_REL: render_index(build_index(pin, floor, newest, oldest)),
            RPCN_CHECK_REL: render_rpcn_check(current_check, pin).encode("utf-8"),
        }
        for skill_md in skill_md_files(root):
            rel = skill_md.relative_to(root).as_posix()
            try:
                current_md = skill_md.read_bytes().decode("utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                raise GenError(f"cannot read {rel}: {exc}") from exc
            wanted[rel] = render_skill_md(rel, current_md, pin).encode("utf-8")
        if not check:
            # Validate the manifests before writing, so a bad shared.txt writes nothing.
            planned, sync_code = sync_shared.run(root, True)
            if sync_code == 2:
                raise GenError("; ".join(f"sync_shared: {e}" for e in planned["errors"]))
    except (OSError, fetch_rpcn.FetchError, GenError) as exc:
        result["errors"].append(str(exc))
        return result, 2

    drift = False
    for rel, data in wanted.items():
        path = root / rel
        same = path.is_file() and path.read_bytes() == data
        if check:
            state = "ok" if same else "differs"
            if not same:
                drift = True
                result["errors"].append(f"{rel} is out of date; run `uv run tools/gen_refs.py`")
        elif same:
            state = "unchanged"
        else:
            _write_atomic(path, data)
            state = "written"
        result["files"].append({"path": rel, "state": state})

    if not check:
        synced, code = sync_shared.run(root, False)
        if code != 0:
            result["errors"].extend(f"sync_shared: {e}" for e in synced["errors"])
            return result, 2
        result["files"].extend(
            {"path": f"skills/{c['skill']}/{c['dest']}", "state": "written"}
            for c in synced["copies"] if c["state"] == "written"
        )

    result["ok"] = not drift
    return result, 1 if drift else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate the component index for the newest pin, or check it (AD-11)."
    )
    parser.add_argument(
        "--check", action="store_true",
        help="change nothing; exit 1 if the index, REFS_VERSION or a SKILL.md stamp is out of date",
    )
    parser.add_argument(
        "--root", type=Path, default=DEFAULT_ROOT,
        help="repo root holding tools/ and .cache/rpcn/ (default: this repo)",
    )
    args = parser.parse_args(argv)
    result, code = run(args.root.resolve(), args.check)
    print(json.dumps(result, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
