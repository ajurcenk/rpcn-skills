# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Generate the component index for the newest pin and the source index for
every pin, or check them (AD-5, AD-11, AD-16).

Reads the pinned Redpanda Connect binaries cached by tools/fetch_rpcn.py in
`.cache/rpcn/<v>/redpanda-connect`, with the versions taken from
tools/rpcn_versions.txt. The newest pin (the last line) gives the index; the
floor (the first line) gives the components removed since the floor. Each
binary is asked once: `list --format json-full`, reading each component's
`status` (stable, beta, experimental, deprecated, or what else the binary says).
Every other pin's binary is asked the same way, for the source index.

Writes four things:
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

  tools/shared/generated/source-index.json
      {"schema": 1, "generated_by": "tools/gen_refs.py",
       "pins": {"<v>": {"connect_tag": "v<v>", "benthos_version": "<b>",
                        "components": {category: {name: {"repo", "path"}}}}}}
      For each pin in tools/rpcn_versions.txt, every component that pin's
      `list` reports (Bloblang functions and methods excluded) mapped to the
      repo (`connect` or `benthos`) and the file that registers it:
      `service.(Must)?Register<Kind>("<name>", ...)` in a `*.go` file (not
      `_test.go`), or a `.tmpl.yaml` template by its `name:` and `type:`.
      Connect wins a clash. A Go file with a positive `//go:build` tag (`wasm`)
      is skipped, a negated one (`!wasm`) kept. Two known limits, neither on
      a pin: a `!` before a parenthesis negates nothing, so `!(wasm || js)`
      counts as positive and the file is skipped (when it is a component's
      only registering file, the run fails loudly with a source gap); and the
      constraints a file name implies (`_js.go`, `_windows.go`) are not
      applied, so such a variant is indexed like any file (when it and the
      normal file both register a component, the first path in sorted order
      wins, with no error); `config/template_examples` and
      the folders the Go tool ignores (testdata, vendor, `.`/`_` names) are
      never indexed. The sources are the codeload tarballs
      https://codeload.github.com/redpanda-data/{connect,benthos}/tar.gz/refs/tags/<tag>
      (connect at `v<pin>`, benthos at the version connect's go.mod requires),
      downloaded into a temporary folder and read in memory; or, offline, the
      checkouts or tarballs given with --source-dir. rpcn_check's `source`
      reads it (story 4 copies it into rpcn-explain). Exit 2 when a listed
      component has no registering file.

components.json serves the checks only (the validator, rpcn_check's
refs_version) and is never copied into a skill. Nobody edits either index by
hand.

Modes:
  generate (default)  write the files that differ, then sync. Exit 0. Needs
                      network for the source index unless --source-dir
                      covers every pin.
  --check             change nothing and fetch nothing; exit 1 when the
                      component index, the REFS_VERSION line or a SKILL.md
                      `rpcn-refs-version` stamp differs from a fresh run, or
                      the source index's pins differ from rpcn_versions.txt,
                      a pin's component names differ from that pin's `list`,
                      or an entry is malformed, naming each file.

Exit 2 for an environment error (a pinned binary missing or failing, an
unreadable versions file, no REFS_VERSION line, a source download or
--source-dir that fails, a listed component with no registering file, a SKILL.md whose frontmatter
has no `metadata:` block with a `plugin-version:` line, an invalid skill
manifest);
nothing is written then. The manifests are validated before any write; only a
copy that fails while being written (an OS error) can leave the two files
written and the skills unsynced, and re-running syncs them.

Prints one JSON object:
  {"ok": bool, "mode": "generate"|"check", "pin": str|null, "floor": str|null,
   "files": [{"path", "state"}], "errors": [str],
   "source_gaps": [{"pin": str, "missing": [str]}]}  (only on a source gap)
  where state is "written", "unchanged" (generate), "ok" or "differs" (check).

Run: uv run tools/gen_refs.py [--check] [--root <dir>]
         [--source-dir [<pin>:]connect=<path>,benthos=<path>]...
  --source-dir takes a checkout folder or a tarball with one top folder for
  each repo. Without `<pin>:` it serves every pin that has no option of its
  own; the benthos version then comes from that connect source's go.mod.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_rpcn  # noqa: E402
import sync_shared  # noqa: E402
import tool_common  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent / "shared" / "rpcn_check"))
import rpcn_check  # noqa: E402  (the source-registration rules, shared with `source`)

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
SKILL_STAMP_KEY = "rpcn-refs-version"


class GenError(Exception):
    """The environment cannot produce the index (exit 2)."""


class SourceGapError(GenError):
    """Listed components no registering file was found for: `gaps` is
    [{"pin", "missing": ["<category>/<name>", ...]}], one per pin with a gap."""

    def __init__(self, gaps: list[dict]) -> None:
        super().__init__("; ".join(
            f"pin {g['pin']}: no registering file for {len(g['missing'])} listed component(s): "
            f"{', '.join(g['missing'])}" for g in gaps))
        self.gaps = gaps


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
    block = tool_common.metadata_lines(rel, lines, GenError)
    stamps = [k for k in block.keys if k.key == SKILL_STAMP_KEY]
    if len(stamps) > 1:
        raise GenError(f"{rel} has more than one `{SKILL_STAMP_KEY}:` line")
    plugin = [k for k in block.keys if k.key == "plugin-version"]
    if stamps:
        stamp = stamps[0]
        eol = tool_common.eol_of(lines[stamp.line])
        lines[stamp.line] = skill_stamp_line(stamp.indent, pin) + eol
    elif plugin:
        last = plugin[-1]  # the last `plugin-version:` line, as before
        eol = tool_common.eol_of(lines[last.line]) or "\n"
        lines.insert(last.line + 1, skill_stamp_line(last.indent, pin) + eol)
    else:
        raise GenError(f"{rel} `metadata:` block has no `plugin-version:` line to put the stamp after")
    return "".join(lines)


def skill_md_files(root: Path) -> list[Path]:
    skills = root / "skills"
    return sorted(skills.glob("*/SKILL.md")) if skills.is_dir() else []


# --- the per-pin source index (AD-11, AD-16) -----------------------------------

SOURCE_INDEX_REL = "tools/shared/generated/source-index.json"
CODELOAD_URL = "https://codeload.github.com/redpanda-data/{repo}/tar.gz/refs/tags/{tag}"
CODELOAD_TIMEOUT_S = 300
CODELOAD_CAP_BYTES = 256 * 1024 * 1024
# `list` categories that are not components with a registering file (Deferred in AD-11).
UNINDEXED_CATEGORIES = {"bloblang-functions", "bloblang-methods"}
TEMPLATE_EXAMPLES_DIR = "config/template_examples/"
_BUILD_LINE_RE = re.compile(r"^//go:build[ \t]+(?P<expr>.+?)[ \t]*$")
_BUILD_TERM_RE = re.compile(r"(?P<neg>!?)[ \t]*(?P<tag>[A-Za-z0-9_.]+)")


def positive_build_tag(text: str) -> bool:
    """True when the file's `//go:build` line has a tag that is not negated.

    `//go:build wasm` is skipped (a build-tagged variant); `//go:build !wasm` is
    the normal build and stays. Only lines before the `package` clause count.
    """
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("package "):
            return False
        m = _BUILD_LINE_RE.match(stripped)
        if m:
            return any(not t.group("neg") for t in _BUILD_TERM_RE.finditer(m.group("expr")))
    return False


def _go_ignored(rel: str) -> bool:
    """Folders the Go tool ignores: testdata, vendor, and names starting with `.` or `_`."""
    return any(part in ("testdata", "vendor") or part[:1] in (".", "_") for part in rel.split("/")[:-1])


def _wanted(rel: str) -> bool:
    if _go_ignored(rel):
        return False
    if rel.endswith(".tmpl.yaml"):
        return not rel.startswith(TEMPLATE_EXAMPLES_DIR)
    return rel.endswith(".go") and not rel.endswith("_test.go")


def read_source(spec: Path) -> dict[str, bytes]:
    """{repo path: bytes} for go.mod, the `*.go` (not `_test.go`) and `*.tmpl.yaml`
    files of a checkout folder, or of a tarball with one top folder (as codeload
    serves it). Tarball members are read in memory, never extracted."""
    files: dict[str, bytes] = {}
    if spec.is_dir():
        for path in sorted(spec.rglob("*")):
            rel = path.relative_to(spec).as_posix()
            if path.is_file() and (rel == "go.mod" or _wanted(rel)):
                files[rel] = path.read_bytes()
        return files
    try:
        with tarfile.open(spec, "r:*") as tar:
            for member in tar:
                if not member.isfile():
                    continue
                parts = member.name.lstrip("./").split("/", 1)
                if len(parts) != 2:
                    continue
                rel = parts[1]
                if rel == "go.mod" or _wanted(rel):
                    fh = tar.extractfile(member)
                    if fh is not None:
                        files[rel] = fh.read()
    except (OSError, tarfile.TarError) as exc:
        raise GenError(f"cannot read the source {spec}: {exc}") from exc
    return files


def scan_registrations(files: dict[str, bytes]) -> dict[tuple[str, str], list[str]]:
    """{(category, name): [paths]} for every file that registers a component."""
    found: dict[tuple[str, str], list[str]] = {}
    for rel in sorted(files):
        if rel == "go.mod":
            continue
        text = files[rel].decode("utf-8", errors="replace")
        if rel.endswith(".go") and positive_build_tag(text):
            continue
        for reg in sorted(rpcn_check.file_registrations(rel, text)):
            found.setdefault(reg, []).append(rel)
    return found


def build_pin_entry(pin: str, listed: dict[str, dict[str, str]], connect: dict[str, bytes],
                    benthos: dict[str, bytes]) -> dict:
    """One pin of the source index; GenError naming every listed component with no entry."""
    go_mod = connect.get("go.mod")
    if go_mod is None:
        raise GenError(f"pin {pin}: the connect source has no go.mod")
    benthos_version = rpcn_check.benthos_version_from_go_mod(go_mod.decode("utf-8", errors="replace"))
    if benthos_version is None:
        raise GenError(f"pin {pin}: connect's go.mod requires no github.com/redpanda-data/benthos/v4 version")
    regs = {"connect": scan_registrations(connect), "benthos": scan_registrations(benthos)}
    components: dict[str, dict[str, dict[str, str]]] = {}
    missing = []
    for category in sorted(listed):
        if category in UNINDEXED_CATEGORIES:
            continue
        entries = components.setdefault(category, {})
        for name in sorted(listed[category]):
            for repo in ("connect", "benthos"):  # connect wins a clash
                paths = regs[repo].get((category, name))
                if paths:
                    entries[name] = {"repo": repo, "path": paths[0]}
                    break
            else:
                missing.append(f"{category}/{name}")
    if missing:
        raise SourceGapError([{"pin": pin, "missing": missing}])
    return {"connect_tag": f"v{pin}", "benthos_version": benthos_version, "components": components}


def render_source_index(pins: dict[str, dict]) -> bytes:
    index = {"schema": rpcn_check.SOURCE_INDEX_SCHEMA, "generated_by": "tools/gen_refs.py", "pins": pins}
    return (json.dumps(index, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def parse_source_dirs(values: list[str]) -> dict[str | None, dict[str, Path]]:
    """`[<pin>:]connect=<p>,benthos=<p>` options -> {pin or None: {repo: path}}."""
    parsed: dict[str | None, dict[str, Path]] = {}
    for value in values:
        pin, sep, rest = value.partition(":")
        if not sep or "=" in pin:
            pin, rest = None, value
        repos: dict[str, Path] = {}
        for part in rest.split(","):
            repo, eq, path = part.partition("=")
            if not eq or repo not in rpcn_check.SOURCE_REPOS or not path or repo in repos:
                raise GenError(f"--source-dir {value!r}: expected [<pin>:]connect=<path>,benthos=<path>")
            repos[repo] = Path(path).expanduser().resolve()
        if set(repos) != set(rpcn_check.SOURCE_REPOS):
            raise GenError(f"--source-dir {value!r}: give both connect= and benthos=")
        if pin in parsed:
            raise GenError(f"--source-dir given twice for {pin or 'every pin'}")
        parsed[pin] = repos
    return parsed


def _download(url: str, dest: Path) -> None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "rpcn-skills-gen-refs"})
        with urllib.request.urlopen(req, timeout=CODELOAD_TIMEOUT_S) as resp, dest.open("wb") as out:
            size = 0
            while chunk := resp.read(1 << 20):
                size += len(chunk)
                if size > CODELOAD_CAP_BYTES:
                    raise GenError(f"{url} is larger than {CODELOAD_CAP_BYTES >> 20} MiB")
                out.write(chunk)
    except (OSError, http.client.HTTPException, ValueError) as exc:
        raise GenError(f"download of {url} failed: {type(exc).__name__}: {exc}") from exc


def build_source_pins(versions: list[str], listed: dict[str, dict], source_dirs: dict) -> dict[str, dict]:
    """Every pin's index entry, from --source-dir paths or the codeload tarballs."""
    pins: dict[str, dict] = {}
    gaps: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="gen-refs-src-") as tmp:
        cache: dict[tuple[str, str], dict[str, bytes]] = {}

        def tarball(repo: str, tag: str) -> dict[str, bytes]:
            if (repo, tag) not in cache:
                dest = Path(tmp) / f"{repo}-{tag}.tar.gz"
                _download(CODELOAD_URL.format(repo=repo, tag=tag), dest)
                cache[(repo, tag)] = read_source(dest)
                dest.unlink()
            return cache[(repo, tag)]

        for pin in versions:
            given = source_dirs.get(pin) or source_dirs.get(None)
            if given:
                connect, benthos = read_source(given["connect"]), read_source(given["benthos"])
            else:
                connect = tarball("connect", f"v{pin}")
                go_mod = connect.get("go.mod", b"").decode("utf-8", errors="replace")
                benthos_version = rpcn_check.benthos_version_from_go_mod(go_mod)
                if benthos_version is None:
                    raise GenError(f"pin {pin}: connect's go.mod requires no github.com/redpanda-data/benthos/v4 version")
                benthos = tarball("benthos", f"v{benthos_version}")
            try:
                pins[pin] = build_pin_entry(pin, listed[pin], connect, benthos)
            except SourceGapError as exc:
                gaps.extend(exc.gaps)  # go on, so every pin's gap is named at once
    if gaps:
        raise SourceGapError(gaps)
    return pins


def check_source_index(raw: bytes | None, versions: list[str], listed: dict[str, dict]) -> list[str]:
    """Offline drift check of the committed index: its pins, each pin's component
    keys against that pin's `list`, and the shape of every entry. No fetch."""
    rel = SOURCE_INDEX_REL
    if raw is None:
        return [f"{rel} is missing; run `uv run tools/gen_refs.py` (it downloads the pins' source)"]
    try:
        index = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"{rel} is not valid JSON: {exc}"]
    if not isinstance(index, dict) or index.get("schema") != rpcn_check.SOURCE_INDEX_SCHEMA \
            or not isinstance(index.get("pins"), dict):
        return [f"{rel} is not a schema {rpcn_check.SOURCE_INDEX_SCHEMA} index with `pins`"]
    errors = []
    pins = index["pins"]
    if sorted(pins) != sorted(versions):
        errors.append(f"{rel} indexes pins {sorted(pins)}, but tools/rpcn_versions.txt lists {sorted(versions)}")
    for pin in versions:
        entry = pins.get(pin)
        if pin not in pins:
            continue  # reported above with the pin lists
        if not isinstance(entry, dict):
            errors.append(f"{rel} pin {pin}: malformed pin entry {entry!r}; run `uv run tools/gen_refs.py`")
            continue
        if entry.get("connect_tag") != f"v{pin}":
            errors.append(f"{rel} pin {pin}: connect_tag is {entry.get('connect_tag')!r}, not 'v{pin}'")
        if not rpcn_check.RELEASE_VERSION_RE.match(str(entry.get("benthos_version", ""))):
            errors.append(f"{rel} pin {pin}: benthos_version {entry.get('benthos_version')!r} is not X.Y.Z")
        components = entry.get("components") if isinstance(entry.get("components"), dict) else {}
        want = {c: set(n) for c, n in listed[pin].items() if c not in UNINDEXED_CATEGORIES}
        have = {c: set(v) if isinstance(v, dict) else set() for c, v in components.items()}
        for category in sorted(set(want) | set(have)):
            extra = sorted(have.get(category, set()) - want.get(category, set()))
            lacking = sorted(want.get(category, set()) - have.get(category, set()))
            if lacking:
                errors.append(f"{rel} pin {pin}: {category} not indexed: {', '.join(lacking)}")
            if extra:
                errors.append(f"{rel} pin {pin}: {category} indexed but not in `list`: {', '.join(extra)}")
        for category, names in components.items():
            for name, item in (names.items() if isinstance(names, dict) else []):
                path = item.get("path") if isinstance(item, dict) else None
                if not isinstance(item, dict) or item.get("repo") not in rpcn_check.SOURCE_REPOS \
                        or not isinstance(path, str) or not rpcn_check.valid_source_path(path) \
                        or not (path.endswith(".go") or path.endswith(".tmpl.yaml")) \
                        or path.endswith("_test.go") or path.startswith(TEMPLATE_EXAMPLES_DIR) \
                        or set(item) != {"repo", "path"}:
                    errors.append(f"{rel} pin {pin}: {category}/{name} has a malformed entry {item!r}")
    if not errors and raw != render_source_index(pins):
        errors.append(f"{rel} is not in gen_refs' canonical form (hand-edited?); run `uv run tools/gen_refs.py`")
    return errors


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


def run(root: Path, check: bool, source_dirs: dict | None = None) -> tuple[dict, int]:
    mode = "check" if check else "generate"
    result: dict = {"ok": False, "mode": mode, "pin": None, "floor": None, "files": [], "errors": []}
    source_errors: list[str] = []
    try:
        versions = fetch_rpcn.read_versions(root / "tools" / "rpcn_versions.txt")
        floor, pin = versions[0], versions[-1]
        result["pin"], result["floor"] = pin, floor
        listed: dict[str, dict] = {}
        for version in [pin, floor, *versions]:  # the newest pin first, so its error comes first
            if version not in listed:
                listed[version] = read_components(binary_path(root, version), version)
        newest, oldest = listed[pin], listed[floor]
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
        source_index = root / SOURCE_INDEX_REL
        if check:
            # No refetch: the pins, each pin's `list` and every entry's shape.
            committed = source_index.read_bytes() if source_index.is_file() else None
            source_errors = check_source_index(committed, versions, listed)
        else:
            wanted[SOURCE_INDEX_REL] = render_source_index(
                build_source_pins(versions, listed, source_dirs or {})
            )
        if not check:
            # Validate the manifests before writing, so a bad shared.txt writes nothing.
            planned, sync_code = sync_shared.run(root, True)
            if sync_code == 2:
                raise GenError("; ".join(f"sync_shared: {e}" for e in planned["errors"]))
    except (OSError, fetch_rpcn.FetchError, GenError) as exc:
        result["errors"].append(str(exc))
        if isinstance(exc, SourceGapError):
            result["source_gaps"] = exc.gaps
        return result, 2

    drift = False
    if check:
        drift = bool(source_errors)
        result["errors"].extend(source_errors)
        result["files"].append({"path": SOURCE_INDEX_REL, "state": "differs" if source_errors else "ok"})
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
        description="Generate the component index for the newest pin and the source index "
                    "for every pin, or check them (AD-11)."
    )
    parser.add_argument(
        "--check", action="store_true",
        help="change nothing and fetch nothing; exit 1 if an index, REFS_VERSION or a SKILL.md "
             "stamp is out of date",
    )
    parser.add_argument(
        "--root", type=Path, default=DEFAULT_ROOT,
        help="repo root holding tools/ and .cache/rpcn/ (default: this repo)",
    )
    parser.add_argument(
        "--source-dir", action="append", default=[], metavar="[<pin>:]connect=<p>,benthos=<p>",
        help="read the source index from these checkouts or tarballs instead of downloading "
             "(repeatable; without <pin>: it serves every pin that has none of its own)",
    )
    args = parser.parse_args(argv)
    if args.check and args.source_dir:
        parser.error("--source-dir builds the source index; --check never reads source")
    try:
        source_dirs = parse_source_dirs(args.source_dir)
    except GenError as exc:
        parser.error(str(exc))
    pinned = {p for p in source_dirs if p is not None}
    if pinned:
        try:
            versions = fetch_rpcn.read_versions(args.root.resolve() / "tools" / "rpcn_versions.txt")
        except (OSError, fetch_rpcn.FetchError):
            versions = None  # run() reports the unreadable versions file
        unknown = sorted(pinned - set(versions)) if versions is not None else []
        if unknown:
            parser.error(f"--source-dir names pin(s) not in tools/rpcn_versions.txt: {', '.join(unknown)}")
    result, code = run(args.root.resolve(), args.check, source_dirs)
    print(json.dumps(result, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
