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
               matches. A fenced or YAML-file key is judged in the category
               of its nearest section key above it (SECTION_CATEGORIES, such
               as `output:` or `cache_resources:`), so it matches only if the
               name is deprecated or removed there; a key with no section
               above it, and a code span, match in any category. The message
               names the category ("uses `sql` as an output"). Only the
               component categories are read (inputs, outputs, processors,
               caches, rate-limits, buffers, metrics, tracers, scanners);
               Bloblang functions and methods are not.
               Fences nest as in CommonMark; in a `diff` fence only added
               and context lines count. A reference that is not `.md` is
               read as all code. Generated files and SOURCES.md are not
               scanned. In a facts copy (a reference the skill's shared.txt
               copies from facts/), a `- **Proof:**` line is not scanned
               either: the facts rule checks the components it names.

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
               The file is copied from tools/shared/failure-modes/: the
               skill's shared.txt has a `failure-modes/<file>.md
               references/failure-modes.md` line (AD-2, AD-11), so no skill
               keeps a hand-written one.

The `deprecated` rule also scans every eval prompt, evals/*/prompt.md. Those
failures belong to no skill, so they go in the top-level `evals` list, each
naming the prompt's path from the repo root.

The `stamps` rule also reads tools/shared/rpcn_check/rpcn_check.py as text:
its `PLUGIN_VERSION` must equal plugin.json's `version`, and its
`REFS_VERSION` the index's `pin`. Those failures belong to no skill, so they
go in the top-level `repo` list, each naming the file.

Two more repo-level rules also go in the `repo` list:

  shared-folders  every folder in tools/shared/ is one of rpcn_check,
               formats, generated, failure-modes and facts (AD-2), so a
               facts file can't live outside facts/.
  facts        each tools/shared/facts/<topic>.md, except
               outside-services.md, has the AD-11 facts-only shape: a
               `# <Title>` line and a sentence, then entries, each a
               `### <id>` (kebab-case, unique across the facts files) whose
               bullets are exactly, in order, `- **Claim:**`,
               `- **Applies to:**` (an X.Y.Z–X.Y.Z range, low first, whose
               upper end equals the index's `pin`, so a pin roll fails until
               each fact is re-proved on the new pin), `- **Proof:**` and
               `- **Sources:**`. `##` headings may group entries. The Proof
               is `binary test: <test name>`, where the name is
               `<Class>.<method>` for a class in
               tools/shared/rpcn_check/tests/*.py that defines that method,
               or a bare `<function>` some test file defines (read with
               `ast`, not collected), or `source reading of
               `<component>`[, …]: <repo> <path>[, …]` with repo `connect`
               or `benthos`, where every component is listed in
               outside-services.md (AD-15). A facts file names no `rpcn-`
               skill. outside-services.md is a list, one
               `- `<component>` (<category>)` line each, with no repeats.
               A facts file lives only in tools/shared/facts/ (AD-11): a
               subfolder of facts/ fails, and so does any other .md under
               tools/shared/, or a skill reference its shared.txt doesn't
               copy from facts/, that has a `- **Claim:**` bullet under a
               `### ` heading. Each citation (`<file>.md`, `<id>`) in
               skills/*/references/*.md names a facts file and one of its
               ids.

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
import ast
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
# A config section key, mapped to the category of the components under it
# (ticket 10): the deprecated scan judges a fenced YAML key by its nearest one.
SECTION_CATEGORIES = {
    "processors": "processors", "processor_resources": "processors",
    "input": "inputs", "inputs": "inputs", "input_resources": "inputs",
    "output": "outputs", "outputs": "outputs", "output_resources": "outputs",
    "cache_resources": "caches",
    "rate_limit_resources": "rate-limits",
    "buffer": "buffers",
    "metrics": "metrics",
    "tracer": "tracers",
    "scanner": "scanners",
}
# How a message names one component of a category: "as an output".
CATEGORY_NOUNS = {
    "inputs": "an input", "outputs": "an output", "processors": "a processor",
    "caches": "a cache", "rate-limits": "a rate limit", "buffers": "a buffer",
    "metrics": "a metrics exporter", "tracers": "a tracer", "scanners": "a scanner",
}
# A facts entry's Proof bullet (AD-11) names the components it was read for,
# such as the `sql` cache, which the facts rule checks against
# outside-services.md; the deprecated scan skips it.
FACT_PROOF_LINE_RE = re.compile(r"^- \*\*Proof:\*\* ")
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


def load_deprecated(root: Path) -> dict[str, dict[str, str]]:
    """Map each blocked component name to {category: status} for the
    categories it is deprecated or removed in; other categories are fine."""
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

    found: dict[str, dict[str, str]] = {}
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
                found.setdefault(name, {})[category] = "deprecated"
        for name in gone:
            found.setdefault(name, {}).setdefault(category, f"removed since {floor}")
    return dict(sorted(found.items()))


def deprecated_why(statuses: dict[str, str]) -> str:
    """'deprecated (outputs, processors)': each status with its categories."""
    by_status: dict[str, list[str]] = {}
    for category, status in statuses.items():
        by_status.setdefault(status, []).append(category)
    return "; ".join(f"{status} ({', '.join(cats)})" for status, cats in by_status.items())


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
    text: str, blocked: dict[str, dict[str, str]], *, all_code: bool = False,
    skip_proof: bool = False,
) -> list[tuple[int, str, str | None]]:
    """(line number, name, category) for each blocked name used as a component.

    A YAML key in fenced code (or an all-code file) is judged by the nearest
    section key above it at a smaller indent in the same fence or file, such
    as `output:` or `cache_resources:` (SECTION_CATEGORIES): it is a hit only
    if the name is deprecated or removed in that category. A key with no
    section above it, and a code span, are hits in any category (category
    None). Indentation is read line by line; there is no YAML parser.

    Fences follow CommonMark: a fence closes only on the same character, at
    least as long, with no info string, so shorter fences inside are code. In
    a `diff` fence the one-character prefix is dropped, and removed lines and
    headers are skipped. With all_code, every line is fenced code. With
    skip_proof (a facts copy), a facts entry's Proof line is skipped, and an
    outside-services line (`- `x` (cache)`) is judged in the category it names.
    """
    hits: list[tuple[int, str, str | None]] = []
    fence: tuple[str, int, bool] | None = None  # (char, length, is diff)
    # The YAML keys above this line that are still open: (key column, the
    # category it is a section for, or None). Reset when a fence opens or closes.
    sections: list[tuple[int, str | None]] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if all_code:
            code: str | None = line
        else:
            m = FENCE_OPEN_RE.match(line)
            if fence is None:
                if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
                    info = m.group(2).split()
                    fence = (m.group(1)[0], len(m.group(1)), bool(info) and info[0] == "diff")
                    sections = []
                    continue
            elif (
                m and m.group(1)[0] == fence[0] and len(m.group(1)) >= fence[1]
                and not m.group(2).strip()
            ):
                fence = None
                sections = []
                continue
            code = line if fence is not None else None
            if fence is not None and fence[2]:
                if code.startswith(("---", "+++", "@@", "-")) or not code:
                    code = ""
                elif code[0] in "+ ":
                    code = code[1:]
        if code is not None:
            k = YAML_KEY_RE.match(code)
            if k:
                key, column = k.group(1), k.start(1)  # a list item's key: after the dash
                while sections and sections[-1][0] >= column:
                    sections.pop()
                category = next((c for _, c in reversed(sections) if c is not None), None)
                if key in blocked and (category is None or category in blocked[key]):
                    hits.append((lineno, key, category))
                sections.append((column, SECTION_CATEGORIES.get(key)))
            continue
        if skip_proof and FACT_PROOF_LINE_RE.match(line):
            continue  # a facts entry's Proof, checked by the facts rule
        o = OUTSIDE_LINE_RE.match(line) if skip_proof else None
        if o:
            # an outside-services line names its category: `sql` (cache)
            if o.group(1) in blocked and f"{o.group(2)}s" in blocked[o.group(1)]:
                hits.append((lineno, o.group(1), f"{o.group(2)}s"))
            continue
        seen: set[str] = set()
        for span in CODE_SPAN_RE.finditer(line):
            content = span.group(2).strip()
            name = content[:-1] if content.endswith(":") else content
            if name in blocked and name not in seen:
                seen.add(name)
                hits.append((lineno, name, None))
    return hits


def deprecated_messages(
    path: Path, label: str, blocked: dict[str, dict[str, str]], *, skip_proof: bool = False,
) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []  # not a text file
    all_code = path.suffix != ".md"
    return [
        f"{label}:{lineno} uses `{name}` as "
        f"{CATEGORY_NOUNS[category] if category else 'a component'}, "
        f"which is {deprecated_why(blocked[name])}"
        for lineno, name, category in deprecated_uses(
            text, blocked, all_code=all_code, skip_proof=skip_proof,
        )
    ]


def check_deprecated(r: Report, skill_dir: Path, blocked: dict[str, dict[str, str]]) -> None:
    files = [skill_dir / "SKILL.md"]
    copies = facts_copies(skill_dir)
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
        for message in deprecated_messages(path, rel.as_posix(), blocked,
                                           skip_proof=rel.as_posix() in copies):
            r.error("deprecated", message)


def check_eval_prompts(root: Path, blocked: dict[str, dict[str, str]]) -> list[dict]:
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
MANIFEST = "shared.txt"
FM_SHARED_DIR = "failure-modes"
FM_LABELS = ("Symptom", "Cause", "Fix", "Source", "Fixed in")
FM_BULLET_RE = re.compile(r"^- \*\*([^*]+):\*\*\s*(.*)$")
FM_SOURCE_RE = re.compile(r"https://github\.com/redpanda-data/connect/issues/[1-9][0-9]*")
FM_FIXED_RE = re.compile(r"(?:[0-9]+\.[0-9]+\.[0-9]+|open)")


def failure_mode_entries(text: str) -> list[tuple[str, list[tuple[str, str]]]]:
    """Each `## ` section outside fences, as (title, [(label, value)]) for its
    top-level bullets. A line that is not a bullet is a continuation."""
    return heading_entries(text, 2)


def heading_entries(text: str, level: int) -> list[tuple[str, list[tuple[str, str]]]]:
    """Each heading of `level` outside fences, as (title, [(label, value)]) for
    its top-level bullets. A line that is not a bullet is a continuation; a
    heading of a higher rank (fewer `#`) ends the entry."""
    entries: list[tuple[str, list[tuple[str, str]]]] = []
    current = False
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
            if len(h.group(1)) == level:
                entries.append((h.group(2).strip(), []))
                current = True
            elif len(h.group(1)) < level:
                current = False
            continue
        if not current or not line.startswith("- "):
            continue
        b = FM_BULLET_RE.match(line)
        entries[-1][1].append((b.group(1).strip(), b.group(2).strip()) if b else (line[2:].strip(), ""))
    return entries


def shared_copies(skill_dir: Path) -> dict[str, str]:
    """dest -> source for each mapping in the skill's shared.txt (AD-2)."""
    manifest = skill_dir / MANIFEST
    if not manifest.is_file():
        return {}
    copies: dict[str, str] = {}
    for raw in manifest.read_text(encoding="utf-8").splitlines():
        parts = raw.split("#", 1)[0].split()
        if len(parts) == 2 and ".." not in PurePosixPath(parts[0]).parts:
            copies[parts[1]] = parts[0]
    return copies


def copied_from(skill_dir: Path, folder: str) -> set[str]:
    """The skill's dests that shared.txt copies from tools/shared/<folder>/."""
    return {dest for dest, src in shared_copies(skill_dir).items()
            if PurePosixPath(src).parts[:1] == (folder,)}


def facts_copies(skill_dir: Path) -> set[str]:
    return copied_from(skill_dir, "facts")


def failure_modes_shared(skill_dir: Path) -> bool:
    """Whether the skill's shared.txt copies its failure-modes.md from
    tools/shared/failure-modes/ (AD-2, AD-11)."""
    return FAILURE_MODES in copied_from(skill_dir, FM_SHARED_DIR)


def check_failure_modes(r: Report, skill_dir: Path) -> None:
    path = skill_dir / FAILURE_MODES
    if not path.is_file():
        r.error("failure-modes", f"the skill has no {FAILURE_MODES}")
        return
    if not failure_modes_shared(skill_dir):
        r.error("failure-modes", f"{r.skill}: {FAILURE_MODES} is not copied from "
                f"tools/shared/{FM_SHARED_DIR}/: its {MANIFEST} has no "
                f"'{FM_SHARED_DIR}/<file>.md {FAILURE_MODES}' line, and no skill keeps "
                "a hand-written failure-modes file (AD-11)")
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


SHARED = Path("tools") / "shared"
SHARED_FOLDERS = ("rpcn_check", "formats", "generated", "failure-modes", "facts")
FACTS = SHARED / "facts"
OUTSIDE_SERVICES = "outside-services.md"
FACT_LABELS = ("Claim", "Applies to", "Proof", "Sources")
FACT_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FACT_RANGE_RE = re.compile(r"^([0-9]+)\.([0-9]+)\.([0-9]+)\u2013([0-9]+)\.([0-9]+)\.([0-9]+)$")
FACT_BINARY_RE = re.compile(r"^binary test: ([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)$")
FACT_SOURCE_RE = re.compile(r"^source reading of ((?:`[^`\s]+`)(?:, `[^`\s]+`)*): (.+)$")
FACT_REPO_PATH_RE = re.compile(r"^(connect|benthos) ([^\s,]+)$")
SKILL_NAME_RE = re.compile(r"(?<![\w-])rpcn-[a-z0-9]")
OUTSIDE_LINE_RE = re.compile(r"^- `([a-z0-9_]+)` \(([a-z_-]+)\)$")


def check_shared_folders(root: Path) -> list[dict]:
    """Every folder in tools/shared/ is one AD-2 names (AD-2, AD-11)."""
    shared = root / SHARED
    if not shared.is_dir():
        return []
    return [
        {"rule": "shared-folders", "message":
         f"{(SHARED / p.name).as_posix()}/ is not one of {', '.join(SHARED_FOLDERS)}: "
         "shared sources live only in those folders, and facts only in facts/ (AD-2, AD-11)"}
        for p in sorted(shared.iterdir())
        if p.is_dir() and p.name not in SHARED_FOLDERS and p.name not in STRAY_DIRS
    ]


def load_outside_services(root: Path, failures: list[dict]) -> set[str]:
    """The components tools/shared/facts/outside-services.md lists."""
    path = root / FACTS / OUTSIDE_SERVICES
    where = (FACTS / OUTSIDE_SERVICES).as_posix()
    if not path.is_file():
        return set()
    names: set[str] = set()
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.startswith("- "):
            continue
        m = OUTSIDE_LINE_RE.match(line)
        if not m:
            failures.append({"rule": "facts", "message":
                             f"{where}:{lineno}: {line!r} is not a '- `<component>` (<category>)' line"})
        elif m.group(1) in names:
            failures.append({"rule": "facts", "message":
                             f"{where}:{lineno}: `{m.group(1)}` is listed twice"})
        else:
            names.add(m.group(1))
    return names


RPCN_CHECK_TESTS = SHARED / "rpcn_check" / "tests"


def load_test_names(root: Path) -> set[str]:
    """Every test name in tools/shared/rpcn_check/tests/*.py, read from source.

    Only names starting with `test`: each class's test methods as
    `<Class>.<method>`, and every test function or method as its bare name,
    so a helper or `setUp` proves nothing. A missing tests folder means no
    test exists.
    """
    folder = root / RPCN_CHECK_TESTS
    names: set[str] = set()
    if not folder.is_dir():
        return names
    for path in sorted(folder.glob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=str(path))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if (isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                            and item.name.startswith("test")):
                        names.add(f"{node.name}.{item.name}")
            elif (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                  and node.name.startswith("test")):
                names.add(node.name)
    return names


def check_fact_proof(where: str, proof: str, outside: set[str], tests: set[str]) -> list[str]:
    b = FACT_BINARY_RE.match(proof)
    if b:
        if b.group(1) in tests:
            return []
        return [f"{where} has a 'Proof' naming binary test {b.group(1)!r}, which no test in "
                f"{RPCN_CHECK_TESTS.as_posix()}/ defines"]
    m = FACT_SOURCE_RE.match(proof)
    if not m:
        return [f"{where} has a 'Proof' that is neither 'binary test: <test name>' nor "
                f"'source reading of `<component>`[, …]: <repo> <path>[, …]': {proof!r}"]
    problems = []
    for component in re.findall(r"`([^`]+)`", m.group(1)):
        if component not in outside:
            problems.append(
                f"{where} has a source-reading 'Proof' for `{component}`, which is not on "
                f"{(FACTS / OUTSIDE_SERVICES).as_posix()}: prove it by a binary test (AD-15)")
    for pair in m.group(2).split(","):
        if not FACT_REPO_PATH_RE.match(pair.strip()):
            problems.append(f"{where} has a 'Proof' source {pair.strip()!r} that is not "
                            "'connect <path>' or 'benthos <path>'")
    return problems


def has_fact_entry(text: str) -> bool:
    return any("Claim" in [label for label, _ in bullets] for _, bullets in heading_entries(text, 3))


CITATION_RE = re.compile(r"\(`([A-Za-z0-9_.-]+\.md)`,\s+`([a-z0-9-]+)`\)")


def check_facts(root: Path, pin: str) -> list[dict]:
    """The facts files' shape, where facts may live, and the skills' citations."""
    failures = check_facts_files(root, pin)

    def fail(message: str) -> None:
        failures.append({"rule": "facts", "message": message})

    folder = root / FACTS
    shared = root / SHARED
    if folder.is_dir():
        for p in sorted(folder.iterdir()):
            if p.is_dir() and p.name not in STRAY_DIRS:
                fail(f"{(FACTS / p.name).as_posix()}/ is a subfolder: a facts file lives only "
                     f"in {FACTS.as_posix()}/ itself (AD-11)")
    if shared.is_dir():
        for p in sorted(shared.rglob("*.md")):
            if p.parent == folder or not p.is_file():
                continue
            if has_fact_entry(p.read_text(encoding="utf-8", errors="replace")):
                fail(f"{p.relative_to(root).as_posix()} has a facts entry: a facts file lives "
                     f"only in {FACTS.as_posix()}/ (AD-11)")

    ids: dict[str, set[str]] = {}
    if folder.is_dir():
        for p in folder.glob("*.md"):
            if p.name != OUTSIDE_SERVICES:
                ids[p.name] = {i for i, _ in heading_entries(p.read_text(encoding="utf-8"), 3)}
    skills_dir = root / "skills"
    for skill_dir in sorted(p for p in skills_dir.iterdir() if p.is_dir()) if skills_dir.is_dir() else []:
        copies = facts_copies(skill_dir)
        for ref in sorted((skill_dir / "references").glob("*.md")):
            rel = ref.relative_to(skill_dir).as_posix()
            label = ref.relative_to(root).as_posix()
            text = ref.read_text(encoding="utf-8", errors="replace")
            if rel not in copies and has_fact_entry(text):
                fail(f"{label} has a facts entry but is not copied from {FACTS.as_posix()}/: "
                     f"a facts file lives only in {FACTS.as_posix()}/ (AD-11)")
            for name, fact_id in CITATION_RE.findall(text):
                if name not in ids:
                    fail(f"{label} cites `{fact_id}` in `{name}`, which is not a facts file "
                             f"in {FACTS.as_posix()}/")
                elif fact_id not in ids[name]:
                    fail(f"{label} cites `{fact_id}`, which {FACTS.as_posix()}/{name} has no entry for")
    return failures


def check_facts_files(root: Path, pin: str) -> list[dict]:
    """Each tools/shared/facts/<topic>.md has the AD-11 facts-only shape.

    Each range's upper end must equal `pin`, the index's.
    """
    folder = root / FACTS
    if not folder.is_dir():
        return []
    failures: list[dict] = []
    outside = load_outside_services(root, failures)
    tests = load_test_names(root)
    seen: dict[str, str] = {}
    for path in sorted(folder.glob("*.md")):
        if path.name == OUTSIDE_SERVICES:
            continue
        where = (FACTS / path.name).as_posix()

        def fail(message: str) -> None:
            failures.append({"rule": "facts", "message": message})

        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        if not lines or not re.match(r"^# \S", lines[0]):
            fail(f"{where} does not start with a '# <Title>' line")
        elif not any(line.strip() for line in
                     next((lines[1:i] for i, ln in enumerate(lines) if i and ln.startswith("#")), lines[1:])):
            fail(f"{where} has no sentence after its title")
        for lineno, line in enumerate(lines, start=1):
            m = SKILL_NAME_RE.search(line)
            if m:
                fail(f"{where}:{lineno} names a skill ({line[m.start():].split()[0].strip('`.,;:()')}): "
                     "a facts file holds facts only, and directions live in the skill (AD-11)")
                break
        entries = heading_entries(text, 3)
        if not entries:
            fail(f"{where} has no entry (a '### <id>' section)")
        for fact_id, bullets in entries:
            at = f"{where} entry {fact_id!r}"
            if not FACT_ID_RE.match(fact_id):
                fail(f"{at} has an id that is not kebab-case")
            if fact_id in seen:
                fail(f"{at} has an id already used in {seen[fact_id]}")
            else:
                seen[fact_id] = where
            labels = [label for label, _ in bullets]
            if labels != list(FACT_LABELS):
                missing = [x for x in FACT_LABELS if x not in labels]
                extra = [x for x in labels if x not in FACT_LABELS]
                if missing:
                    fail(f"{at} has no '{missing[0]}' bullet")
                elif extra:
                    fail(f"{at} has a bullet '{extra[0]}' that is not one of "
                         f"{', '.join(FACT_LABELS)}")
                else:
                    fail(f"{at} has its bullets out of order or repeated: {', '.join(labels)}; "
                         f"they must be {', '.join(FACT_LABELS)}")
                continue
            values = dict(bullets)
            for label in ("Claim", "Sources"):
                if not values[label]:
                    fail(f"{at} has an empty '{label}' bullet")
            r = FACT_RANGE_RE.match(values["Applies to"])
            if not r or tuple(map(int, r.groups()[:3])) > tuple(map(int, r.groups()[3:])):
                fail(f"{at} has an 'Applies to' that is not an X.Y.Z\u2013X.Y.Z range: "
                     f"{values['Applies to']!r}")
            elif ".".join(r.groups()[3:]) != pin:
                upper = ".".join(r.groups()[3:])
                fail(f"{at} has an 'Applies to' upper end {upper}, but the index pin is {pin}: "
                     f"re-prove the fact on {pin} and move its upper end to {pin}")
            for message in check_fact_proof(at, values["Proof"], outside, tests):
                fail(message)
    return failures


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
    blocked: dict[str, dict[str, str]], stamps: Stamps,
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
    blocked: dict[str, dict[str, str]] = {}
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
    repo = check_rpcn_check(root, stamps) + check_shared_folders(root) + check_facts(root, stamps.pin)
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
