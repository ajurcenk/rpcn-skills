# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Check every skill folder against the base shape rules (AD-9, AD-10).

Each folder `skills/<skill>/` is checked, and each failure names its rule:

  name         the frontmatter `name` equals the folder name, which is
               `rpcn-<job>`: lower-case letters, digits and single hyphens,
               at most 64 characters
  clash        the name, or its part after `rpcn-`, is in tools/clash-list.txt
               (names lower-cased, `:` and `_` read as `-`)
  retired      the name is listed in retired.toml
  frontmatter  SKILL.md opens with YAML frontmatter that parses, has `name`
               and `description`, and uses only the spec keys
  description  at most 1,024 characters, has `Use when the user says "…"`
               with a quoted phrase, and every `use rpcn-<x>` names a skill
               that exists
  size         warning only: estimated tokens (characters / 4) above 1,200
  file-refs    every `references/…` and `scripts/…` path SKILL.md names
               exists, and references are one level deep; a reference file
               SKILL.md never names is a warning
  next         a `## Next` heading, with no `## Step` heading after it
  stray-files  no `__pycache__/`, `*.pyc` or `.DS_Store` inside the skill
  deprecated   no component that tools/shared/generated/components.json marks
               `deprecated`, or lists in `removed_since_floor`, is used as a
               component in SKILL.md or a file under references/ (AD-11).
               Used as a component means a code span that is exactly the
               name or `<name>:`, or, in fenced code, a line whose YAML key
               is the name (`<indent>[- ]<name>:`). Plain prose never
               matches. Only the component categories are read (inputs,
               outputs, processors, caches, rate-limits, buffers, metrics,
               tracers, scanners); Bloblang functions and methods are not.
               Fences nest as in CommonMark; in a `diff` fence only added
               and context lines count. A reference that is not `.md` is
               read as all code. Generated files and SOURCES.md are not
               scanned.

  stamps       the frontmatter's `metadata.plugin-version` equals `version` in
               .claude-plugin/plugin.json, and `metadata.rpcn-refs-version`
               equals the index's `pin` (R3, AD-12). A missing stamp fails.
               tools/gen_refs.py writes rpcn-refs-version; the release tool
               writes plugin-version.
  failure-modes  references/failure-modes.md exists and has at least one
               entry (R7, AD-11). An entry is a `## <title>` section whose
               bullets are exactly, in order: `- **Symptom:**`,
               `- **Cause:**`, `- **Fix:**`, `- **Source:**` with a
               https://github.com/redpanda-data/connect/issues/<n> URL, and
               `- **Fixed in:**` with an X.Y.Z version or `open`.
               Symptom, Cause and Fix have text. The file's first line is
               `# Failure modes`, with a sentence before the first `##`.
               Each failure names the entry and the missing or bad bullet.

The `deprecated` rule also scans every eval prompt, evals/*/prompt.md. Those
failures belong to no skill, so they go in the top-level `evals` list, each
naming the prompt's path from the repo root.

The `stamps` rule also reads tools/shared/rpcn_check/rpcn_check.py as text:
its `PLUGIN_VERSION` must equal plugin.json's `version`, and its
`REFS_VERSION` the index's `pin`. Those failures belong to no skill, so they
go in the top-level `repo` list, each naming the file.

Prints one JSON object:
  {"ok": bool,
   "skills": [{"skill", "errors": [{"rule", "message"}],
               "warnings": [{"rule", "message"}]}],
   "evals": [{"rule", "message"}],
   "repo": [{"rule", "message"}],
   "errors": [str]}

Exit 0 when no skill, eval prompt or repo stamp breaks a rule (warnings
allowed), 1 when one does, and 2 when the validator can't run:
tools/clash-list.txt, retired.toml, .claude-plugin/plugin.json or
tools/shared/generated/components.json is missing or malformed, or skills/
is absent.

Run: uv run tools/validate_skills.py [--root <dir>]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path, PurePosixPath

import yaml

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
CLASH_LIST = Path("tools") / "clash-list.txt"
RETIRED = Path("retired.toml")
COMPONENTS = Path("tools") / "shared" / "generated" / "components.json"
COMPONENT_CATEGORIES = (
    "inputs", "outputs", "processors", "caches", "rate-limits", "buffers",
    "metrics", "tracers", "scanners",
)
NOT_SCANNED = {"SOURCES.md"}
PLUGIN_JSON = Path(".claude-plugin") / "plugin.json"
RPCN_CHECK = Path("tools") / "shared" / "rpcn_check" / "rpcn_check.py"
# A module-level constant assigned a string (an optional annotation allowed).
CONSTANT_RE = r'^{name}\b[^=\n]*=\s*(?:"([^"\n]*)"|\'([^\'\n]*)\'|(\S+))'

PREFIX = "rpcn-"
MAX_NAME = 64
NAME_RE = re.compile(r"^rpcn-[a-z0-9]+(?:-[a-z0-9]+)*$")
SPEC_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
MAX_DESCRIPTION = 1024
MAX_TOKENS = 1200
CLASH_ENTRY_RE = re.compile(r"^[A-Za-z0-9:_-]+$")

USE_WHEN_RE = re.compile(r'Use when the user says\s+"[^"]+"')
SIBLING_RE = re.compile(r"\buse\s+(rpcn-[a-z0-9-]*[a-z0-9])", re.IGNORECASE)
# A path at the start of a word, or right after ${CLAUDE_SKILL_DIR}/; never a
# segment inside a longer path or URL.
REF_RE = re.compile(
    r"(?:(?<![\w./-])|(?<=\$\{CLAUDE_SKILL_DIR\}/))"
    r"((?:references|scripts)/[^\s`'\"()\[\],;:]*)"
)
FENCE_RE = re.compile(r"^\s*(```|~~~)")
# CommonMark fence: up to 3 spaces of indent (more inside list items here),
# 3 or more of one character, then the info string.
FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
# A code span on one line: a run of backticks, its content, the same run.
CODE_SPAN_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
# In fenced code: a YAML key, optionally a list item's (`- name:`).
YAML_KEY_RE = re.compile(r"^\s*(?:-\s+)?([A-Za-z0-9_-]+):(?:\s|$)")
STRAY_DIRS = {"__pycache__"}
STRAY_FILES = {".DS_Store"}
STRAY_SUFFIXES = {".pyc"}


class SetupError(Exception):
    pass


def normalize(name: str) -> str:
    return name.lower().replace(":", "-").replace("_", "-")


def load_clash_list(root: Path) -> set[str]:
    path = root / CLASH_LIST
    if not path.is_file():
        raise SetupError(f"clash list {CLASH_LIST.as_posix()} is missing")
    names: set[str] = set()
    for lineno, raw in enumerate(path.read_text().splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if not CLASH_ENTRY_RE.match(line):
            raise SetupError(
                f"{CLASH_LIST.as_posix()}:{lineno}: malformed entry {raw.strip()!r}, "
                "expected one name per line (letters, digits, '-', '_', ':')"
            )
        names.add(normalize(line))
    if not names:
        raise SetupError(f"clash list {CLASH_LIST.as_posix()} lists no names")
    return names


def load_retired(root: Path) -> set[str]:
    path = root / RETIRED
    if not path.is_file():
        raise SetupError(f"retired list {RETIRED.as_posix()} is missing")
    try:
        data = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as exc:
        raise SetupError(f"{RETIRED.as_posix()}: not valid TOML: {exc}") from exc
    extra = sorted(set(data) - {"retired"})
    if extra:
        raise SetupError(f"{RETIRED.as_posix()}: unknown top-level key(s) {extra}")
    entries = data.get("retired", [])
    if not isinstance(entries, list):
        raise SetupError(f"{RETIRED.as_posix()}: 'retired' must be an array of tables ([[retired]])")
    names: set[str] = set()
    for i, entry in enumerate(entries, start=1):
        where = f"{RETIRED.as_posix()}: [[retired]] #{i}"
        if not isinstance(entry, dict):
            raise SetupError(f"{where} is not a table")
        if not isinstance(entry.get("name"), str) or not entry["name"].strip():
            raise SetupError(f"{where} has no string 'name'")
        for key in ("replaced_by", "version"):
            if key in entry and not isinstance(entry[key], str):
                raise SetupError(f"{where}: '{key}' must be a string")
        unknown = sorted(set(entry) - {"name", "replaced_by", "version"})
        if unknown:
            raise SetupError(f"{where}: unknown key(s) {unknown}")
        names.add(normalize(entry["name"].strip()))
    return names


def load_deprecated(root: Path) -> dict[str, str]:
    """Map each blocked component name to why: its categories and status."""
    path = root / COMPONENTS
    where = COMPONENTS.as_posix()
    if not path.is_file():
        raise SetupError(f"component index {where} is missing (run tools/gen_refs.py)")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SetupError(f"{where}: cannot be read: {exc}") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SetupError(f"{where}: not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SetupError(f"{where}: not a JSON object")
    components = data.get("components")
    removed = data.get("removed_since_floor")
    floor = data.get("floor")
    if not isinstance(components, dict):
        raise SetupError(f"{where}: 'components' must be an object")
    if not isinstance(removed, dict):
        raise SetupError(f"{where}: 'removed_since_floor' must be an object")
    if not isinstance(floor, str) or not floor:
        raise SetupError(f"{where}: 'floor' must be a version string")

    # name -> {status text: [categories]}
    found: dict[str, dict[str, list[str]]] = {}
    for category in COMPONENT_CATEGORIES:
        statuses = components.get(category, {})
        if not isinstance(statuses, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in statuses.items()
        ):
            raise SetupError(f"{where}: components.{category} must map names to statuses")
        gone = removed.get(category, [])
        if not isinstance(gone, list) or not all(isinstance(n, str) for n in gone):
            raise SetupError(f"{where}: removed_since_floor.{category} must be a list of names")
        for name, status in statuses.items():
            if status == "deprecated":
                found.setdefault(name, {}).setdefault("deprecated", []).append(category)
        for name in gone:
            found.setdefault(name, {}).setdefault(f"removed since {floor}", []).append(category)
    return {
        name: "; ".join(f"{status} ({', '.join(cats)})" for status, cats in why.items())
        for name, why in sorted(found.items())
    }


class Stamps:
    """The values every stamp must equal: plugin.json's version, the index's pin."""

    def __init__(self, plugin_version: str, pin: str) -> None:
        self.plugin_version = plugin_version
        self.pin = pin


def load_plugin_version(root: Path) -> str:
    path = root / PLUGIN_JSON
    where = PLUGIN_JSON.as_posix()
    if not path.is_file():
        raise SetupError(f"plugin manifest {where} is missing")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SetupError(f"{where}: not readable JSON: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("version"), str) or not data["version"]:
        raise SetupError(f"{where}: 'version' must be a non-empty string")
    return data["version"]


def load_pin(root: Path) -> str:
    """The index's `pin`. Run after load_deprecated succeeds, which checks the file."""
    data = json.loads((root / COMPONENTS).read_text(encoding="utf-8"))
    where = COMPONENTS.as_posix()
    if not isinstance(data.get("pin"), str) or not data["pin"]:
        raise SetupError(f"{where}: 'pin' must be a version string")
    return data["pin"]


def check_stamps(r: Report, data: dict, stamps: Stamps) -> None:
    metadata = data.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}
    for field, expected, source in (
        ("plugin-version", stamps.plugin_version, f"{PLUGIN_JSON.as_posix()} version"),
        ("rpcn-refs-version", stamps.pin, f"{COMPONENTS.as_posix()} pin"),
    ):
        if field not in metadata:
            r.error(
                "stamps",
                f"{r.skill}: SKILL.md metadata has no {field!r}; expected {expected!r} ({source})",
            )
        elif metadata[field] != expected:
            r.error(
                "stamps",
                f"{r.skill}: SKILL.md metadata {field!r} is {metadata[field]!r}; "
                f"expected {expected!r} ({source})",
            )


def check_rpcn_check(root: Path, stamps: Stamps) -> list[dict]:
    where = RPCN_CHECK.as_posix()
    try:
        text = (root / RPCN_CHECK).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [{"rule": "stamps", "message": f"{where}: cannot be read ({exc}); "
                 "PLUGIN_VERSION and REFS_VERSION are unchecked"}]
    failures = []
    for name, expected, source in (
        ("PLUGIN_VERSION", stamps.plugin_version, f"{PLUGIN_JSON.as_posix()} version"),
        ("REFS_VERSION", stamps.pin, f"{COMPONENTS.as_posix()} pin"),
    ):
        found = re.findall(CONSTANT_RE.format(name=name), text, re.MULTILINE)
        if not found:
            failures.append({"rule": "stamps", "message":
                             f"{where}: no {name} line; expected {expected!r} ({source})"})
            continue
        if len(found) > 1:
            failures.append({"rule": "stamps", "message":
                             f"{where}: {len(found)} {name} lines; expected one, set to {expected!r}"})
            continue
        double, single, bare = found[0]
        value = bare or double or single
        if bare:
            failures.append({"rule": "stamps", "message":
                             f"{where}: {name} is {value}, not a string; expected {expected!r} ({source})"})
        elif value != expected:
            failures.append({"rule": "stamps", "message":
                             f"{where}: {name} is {value!r}; expected {expected!r} ({source})"})
    return failures


def deprecated_uses(
    text: str, blocked: dict[str, str], *, all_code: bool = False,
) -> list[tuple[int, str]]:
    """(line number, name) for each blocked name used as a component.

    Fences follow CommonMark: a fence closes only on the same character, at
    least as long, with no info string, so shorter fences inside are code. In
    a `diff` fence the one-character prefix is dropped, and removed lines and
    headers are skipped. With all_code, every line is fenced code.
    """
    hits: list[tuple[int, str]] = []
    fence: tuple[str, int, bool] | None = None  # (char, length, is diff)
    for lineno, line in enumerate(text.splitlines(), start=1):
        if all_code:
            code: str | None = line
        else:
            m = FENCE_OPEN_RE.match(line)
            if fence is None:
                if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
                    info = m.group(2).split()
                    fence = (m.group(1)[0], len(m.group(1)), bool(info) and info[0] == "diff")
                    continue
            elif (
                m and m.group(1)[0] == fence[0] and len(m.group(1)) >= fence[1]
                and not m.group(2).strip()
            ):
                fence = None
                continue
            code = line if fence is not None else None
            if fence is not None and fence[2]:
                if code.startswith(("---", "+++", "@@", "-")) or not code:
                    code = ""
                elif code[0] in "+ ":
                    code = code[1:]
        if code is not None:
            k = YAML_KEY_RE.match(code)
            if k and k.group(1) in blocked:
                hits.append((lineno, k.group(1)))
            continue
        seen: set[str] = set()
        for span in CODE_SPAN_RE.finditer(line):
            content = span.group(2).strip()
            name = content[:-1] if content.endswith(":") else content
            if name in blocked and name not in seen:
                seen.add(name)
                hits.append((lineno, name))
    return hits


def deprecated_messages(path: Path, label: str, blocked: dict[str, str]) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []  # not a text file
    all_code = path.suffix != ".md"
    return [
        f"{label}:{lineno} uses `{name}` as a component, which is {blocked[name]}"
        for lineno, name in deprecated_uses(text, blocked, all_code=all_code)
    ]


def check_deprecated(r: Report, skill_dir: Path, blocked: dict[str, str]) -> None:
    files = [skill_dir / "SKILL.md"]
    refs_dir = skill_dir / "references"
    if refs_dir.is_dir():
        files += sorted(p for p in refs_dir.rglob("*") if p.is_file())
    for path in files:
        rel = path.relative_to(skill_dir)
        if (
            not path.is_file()
            or path.name in NOT_SCANNED | STRAY_FILES
            or path.suffix in STRAY_SUFFIXES
            or "generated" in rel.parts
            or STRAY_DIRS & set(rel.parts)
        ):
            continue
        for message in deprecated_messages(path, rel.as_posix(), blocked):
            r.error("deprecated", message)


def check_eval_prompts(root: Path, blocked: dict[str, str]) -> list[dict]:
    return [
        {"rule": "deprecated", "message": message}
        for path in sorted((root / "evals").glob("*/prompt.md"))
        for message in deprecated_messages(path, path.relative_to(root).as_posix(), blocked)
    ]


def split_frontmatter(text: str) -> tuple[str | None, str]:
    """Return (frontmatter, body); frontmatter is None when there is none."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        return None, text
    for i in range(1, len(lines)):
        if lines[i].rstrip("\r\n") == "---":
            return "".join(lines[1:i]), "".join(lines[i + 1:])
    return None, text


def headings(body: str) -> list[tuple[int, str]]:
    """Markdown headings outside fenced code blocks, as (level, text)."""
    found: list[tuple[int, str]] = []
    fence: str | None = None
    for line in body.splitlines():
        m = FENCE_RE.match(line)
        if m:
            if fence is None:
                fence = m.group(1)
            elif m.group(1) == fence:
                fence = None
            continue
        if fence is not None:
            continue
        h = HEADING_RE.match(line)
        if h:
            found.append((len(h.group(1)), h.group(2)))
    return found


class Report:
    def __init__(self, skill: str) -> None:
        self.skill = skill
        self.errors: list[dict] = []
        self.warnings: list[dict] = []

    def error(self, rule: str, message: str) -> None:
        self.errors.append({"rule": rule, "message": message})

    def warn(self, rule: str, message: str) -> None:
        self.warnings.append({"rule": rule, "message": message})

    def as_dict(self) -> dict:
        return {"skill": self.skill, "errors": self.errors, "warnings": self.warnings}


def check_name(r: Report, folder: str, clash: set[str], retired: set[str]) -> None:
    if not folder.startswith(PREFIX):
        r.error("name", f"name {folder!r} does not start with {PREFIX!r}")
    elif folder != folder.lower():
        r.error("name", f"name {folder!r} has upper-case letters")
    elif len(folder) > MAX_NAME:
        r.error("name", f"name {folder!r} is {len(folder)} characters, over {MAX_NAME}")
    elif not NAME_RE.match(folder):
        r.error(
            "name",
            f"name {folder!r} must be 'rpcn-<job>': lower-case letters, digits "
            "and single hyphens",
        )

    full = normalize(folder)
    candidates = [full]
    if full.startswith(PREFIX) and len(full) > len(PREFIX):
        candidates.append(full[len(PREFIX):])
    for candidate in candidates:
        if candidate in clash:
            r.error(
                "clash",
                f"name {folder!r} clashes with {candidate!r} in {CLASH_LIST.as_posix()}",
            )
            break

    if full in retired:
        r.error("retired", f"name {folder!r} is retired in {RETIRED.as_posix()} and can't be reused")


def check_frontmatter(r: Report, folder: str, text: str) -> dict | None:
    raw, _ = split_frontmatter(text)
    if raw is None:
        if text.splitlines()[:1] == ["---"]:
            r.error("frontmatter", "SKILL.md frontmatter opens with '---' but is never closed")
        else:
            r.error("frontmatter", "SKILL.md does not open with '---' YAML frontmatter")
        return None
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        r.error("frontmatter", f"frontmatter is not valid YAML: {exc}".replace("\n", " "))
        return None
    if not isinstance(data, dict):
        r.error("frontmatter", "frontmatter is not a YAML mapping")
        return None
    for key in ("name", "description"):
        if key not in data:
            r.error("frontmatter", f"frontmatter has no {key!r}")
        elif not isinstance(data[key], str) or not data[key].strip():
            r.error("frontmatter", f"frontmatter {key!r} must be a non-empty string")
    extra = sorted(str(k) for k in set(data) - SPEC_KEYS)
    if extra:
        r.error(
            "frontmatter",
            f"frontmatter key(s) {extra} are outside the spec set {sorted(SPEC_KEYS)}",
        )
    name = data.get("name")
    if isinstance(name, str) and name != folder:
        r.error("name", f"frontmatter name {name!r} does not match folder {folder!r}")
    return data


def check_description(r: Report, description: str, skills: set[str]) -> None:
    if len(description) > MAX_DESCRIPTION:
        r.error(
            "description",
            f"description is {len(description)} characters, over {MAX_DESCRIPTION}",
        )
    if not USE_WHEN_RE.search(description):
        r.error(
            "description",
            'description has no \'Use when the user says "…"\' with a quoted phrase',
        )
    for m in SIBLING_RE.finditer(description):
        sibling = m.group(1).lower()
        if sibling not in skills:
            r.error("description", f"description says 'use {sibling}', but no skill {sibling!r} exists")


def check_size(r: Report, text: str) -> None:
    tokens = len(text) // 4
    if tokens > MAX_TOKENS:
        r.warn(
            "size",
            f"SKILL.md is about {tokens} tokens ({len(text)} characters / 4), "
            f"over {MAX_TOKENS}",
        )


def check_file_refs(r: Report, skill_dir: Path, text: str) -> None:
    named: set[str] = set()
    for m in REF_RE.finditer(text):
        ref = m.group(1).split("#", 1)[0].rstrip(".")
        if any(c in ref for c in "<>*{}$") or ref.endswith("/"):
            continue  # a pattern or a folder, not a file
        if ref in named:
            continue
        named.add(ref)
        parts = PurePosixPath(ref).parts
        if ".." in parts:
            r.error("file-refs", f"SKILL.md names {ref!r}, which leaves the skill folder")
            continue
        if parts[0] == "references" and len(parts) > 2:
            r.error("file-refs", f"SKILL.md names {ref!r}: references must be one level deep")
            continue
        if not (skill_dir / ref).is_file():
            r.error("file-refs", f"SKILL.md names {ref!r}, which does not exist")

    refs_dir = skill_dir / "references"
    if refs_dir.is_dir():
        for path in sorted(refs_dir.rglob("*")):
            rel = path.relative_to(skill_dir).as_posix()
            if path.is_dir():
                if path.name not in STRAY_DIRS:
                    r.error("file-refs", f"{rel}/ is nested: references must be one level deep")
                continue
            if path.name in STRAY_FILES or path.suffix in STRAY_SUFFIXES:
                continue  # reported by stray-files
            if path.parent != refs_dir:
                continue  # its folder is already reported
            if rel not in named:
                r.warn("file-refs", f"{rel} is never named in SKILL.md")


FAILURE_MODES = "references/failure-modes.md"
FM_LABELS = ("Symptom", "Cause", "Fix", "Source", "Fixed in")
FM_BULLET_RE = re.compile(r"^- \*\*([^*]+):\*\*\s*(.*)$")
FM_SOURCE_RE = re.compile(r"https://github\.com/redpanda-data/connect/issues/[1-9][0-9]*")
FM_FIXED_RE = re.compile(r"(?:[0-9]+\.[0-9]+\.[0-9]+|open)")


def failure_mode_entries(text: str) -> list[tuple[str, list[tuple[str, str]]]]:
    """Each `## ` section outside fences, as (title, [(label, value)]) for its
    top-level bullets. A line that is not a bullet is a continuation."""
    entries: list[tuple[str, list[tuple[str, str]]]] = []
    fence: str | None = None
    for line in text.splitlines():
        m = FENCE_RE.match(line)
        if m:
            if fence is None:
                fence = m.group(1)
            elif m.group(1) == fence:
                fence = None
            continue
        if fence is not None:
            continue
        h = HEADING_RE.match(line)
        if h:
            if len(h.group(1)) == 2:
                entries.append((h.group(2).strip(), []))
            continue
        if not entries or not line.startswith("- "):
            continue
        b = FM_BULLET_RE.match(line)
        entries[-1][1].append((b.group(1).strip(), b.group(2).strip()) if b else (line[2:].strip(), ""))
    return entries


def check_failure_modes(r: Report, skill_dir: Path) -> None:
    path = skill_dir / FAILURE_MODES
    if not path.is_file():
        r.error("failure-modes", f"the skill has no {FAILURE_MODES}")
        return
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "# Failure modes":
        r.error("failure-modes", f"{FAILURE_MODES} does not start with '# Failure modes'")
    else:
        intro = []
        for line in lines[1:]:
            if line.startswith("## "):
                break
            intro.append(line.strip())
        if not any(intro):
            r.error("failure-modes", f"{FAILURE_MODES} has no sentence before its first entry")
    entries = failure_mode_entries(text)
    if not entries:
        r.error("failure-modes", f"{FAILURE_MODES} has no entry (a '## <title>' section)")
        return
    for title, bullets in entries:
        where = f"{FAILURE_MODES} entry {title!r}"
        labels = [label for label, _ in bullets]
        if labels != list(FM_LABELS):
            missing = [x for x in FM_LABELS if x not in labels]
            extra = [x for x in labels if x not in FM_LABELS]
            if missing:
                r.error("failure-modes", f"{where} has no '{missing[0]}' bullet")
            elif extra:
                r.error("failure-modes", f"{where} has a bullet '{extra[0]}' that is not one of the five")
            else:
                r.error("failure-modes", f"{where} has its bullets out of order: {', '.join(labels)}; "
                        f"they must be {', '.join(FM_LABELS)}")
            continue
        values = dict(bullets)
        for label in ("Symptom", "Cause", "Fix"):
            if not values[label]:
                r.error("failure-modes", f"{where} has an empty '{label}' bullet")
        if not FM_SOURCE_RE.fullmatch(values["Source"]):
            r.error("failure-modes", f"{where} has a 'Source' that is not a "
                    f"https://github.com/redpanda-data/connect/issues/<n> URL: {values['Source']!r}")
        if not FM_FIXED_RE.fullmatch(values["Fixed in"]):
            r.error("failure-modes", f"{where} has a 'Fixed in' that is not X.Y.Z or 'open': "
                    f"{values['Fixed in']!r}")


def check_next(r: Report, body: str) -> None:
    heads = headings(body)
    next_at = next(
        (i for i, (level, text) in enumerate(heads) if level == 2 and re.match(r"Next\b", text)),
        None,
    )
    if next_at is None:
        r.error("next", "SKILL.md has no '## Next' heading")
        return
    for level, text in heads[next_at + 1:]:
        if level == 2 and re.match(r"Step\b", text):
            r.error("next", f"'## {text}' comes after '## Next': Next must be the last step")


def check_stray(r: Report, skill_dir: Path) -> None:
    for path in sorted(skill_dir.rglob("*")):
        rel = path.relative_to(skill_dir).as_posix()
        if path.is_dir() and path.name in STRAY_DIRS:
            r.error("stray-files", f"{rel}/ must not be in the skill")
        elif path.is_file() and (path.name in STRAY_FILES or path.suffix in STRAY_SUFFIXES):
            if "__pycache__" in path.relative_to(skill_dir).parts[:-1]:
                continue  # its folder is already reported
            r.error("stray-files", f"{rel} must not be in the skill")


def check_skill(
    skill_dir: Path, clash: set[str], retired: set[str], skills: set[str],
    blocked: dict[str, str], stamps: Stamps,
) -> Report:
    folder = skill_dir.name
    r = Report(folder)
    check_name(r, folder, clash, retired)
    check_stray(r, skill_dir)

    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        r.error("frontmatter", "the skill has no SKILL.md")
        return r
    text = skill_md.read_text(encoding="utf-8")
    _, body = split_frontmatter(text)

    data = check_frontmatter(r, folder, text)
    if data is not None and isinstance(data.get("description"), str):
        check_description(r, data["description"], skills)
    if data is not None:
        check_stamps(r, data, stamps)
    check_size(r, text)
    check_file_refs(r, skill_dir, body)
    check_next(r, body)
    check_deprecated(r, skill_dir, blocked)
    check_failure_modes(r, skill_dir)
    return r


def run(root: Path) -> tuple[dict, int]:
    errors: list[str] = []
    clash: set[str] = set()
    retired: set[str] = set()
    blocked: dict[str, str] = {}
    stamps = Stamps("", "")
    blocked_loaded = False
    for loader in (load_clash_list, load_retired, load_deprecated, load_pin, load_plugin_version):
        if loader is load_pin and not blocked_loaded:
            continue  # the index already gave its one setup error
        try:
            result = loader(root)
        except SetupError as exc:
            errors.append(str(exc))
            continue
        if loader is load_clash_list:
            clash = result
        elif loader is load_retired:
            retired = result
        elif loader is load_deprecated:
            blocked = result
            blocked_loaded = True
        elif loader is load_pin:
            stamps.pin = result
        else:
            stamps.plugin_version = result

    skills_dir = root / "skills"
    if not skills_dir.is_dir():
        errors.append(f"no skills folder at {skills_dir}")
    if errors:
        return {"ok": False, "skills": [], "evals": [], "repo": [], "errors": errors}, 2

    skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir())
    names = {p.name for p in skill_dirs}
    reports = [check_skill(p, clash, retired, names, blocked, stamps) for p in skill_dirs]
    evals = check_eval_prompts(root, blocked)
    repo = check_rpcn_check(root, stamps)
    failed = any(r.errors for r in reports) or bool(evals) or bool(repo)
    result = {
        "ok": not failed, "skills": [r.as_dict() for r in reports], "evals": evals,
        "repo": repo, "errors": [],
    }
    return result, 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check every skills/*/ folder against the base rules (AD-9, AD-10)."
    )
    parser.add_argument(
        "--root", type=Path, default=DEFAULT_ROOT,
        help="repo root holding skills/, tools/clash-list.txt, retired.toml, "
        ".claude-plugin/plugin.json, tools/shared/generated/components.json and "
        "tools/shared/rpcn_check/rpcn_check.py "
        "(default: this repo)",
    )
    args = parser.parse_args(argv)
    result, code = run(args.root.resolve())
    print(json.dumps(result, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
