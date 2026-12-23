# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Shared helpers for eval records (R12, AD-13, AD-14): the skills hashes, and
finding and validating the records in `evals/results/`.

The whole skills hash is the sha256 over every file under `skills/`, in sorted
repo-relative POSIX path order. Each file contributes

    <path> NUL <sha256 of its bytes, hex> LF

Only files git tracks or could track count: `git ls-files --cached --others
--exclude-standard` (nothing gitignored), and never anything under a
`__pycache__/` folder. Outside a git checkout it falls back to walking
`skills/`, skipping `__pycache__/` and `*.pyc`; inside a checkout
(the root has `.git`) a failing git command raises HashError instead. The hash depends only on paths
and content, never on mtimes or where the repo is checked out.

A skill's hash (`skill_hash`) is the same formula over the same files, limited
to `skills/<skill>/`, with the same repo-relative paths. A file directly under
`skills/` belongs to no skill (`stray_skill_files`). The descriptions hash is
the sha256 of the JSON list of every skill's frontmatter `name` and
`description` (parsed as tools/validate_skills.py parses them), in skill-name
order. `hash_files` is the one loop all of them share; run_evals.py also uses
it for a scenario folder's hash in the test project.

Records: `<YYYY-MM-DD>-<hash12>-<mode>.json` (schema 2, mode `full` or
`scoped`), or the older `<YYYY-MM-DD>-<hash12>.json` (schema 1, any mode). A
failed run's record adds `.failed-<HHMMSS>` before `.json`, and no lookup here
counts it as a candidate.

Used by tools/run_evals.py, tools/eval_record_check.py and tools/release.py;
not run on its own.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

SCHEMA = 2  # what run_evals.py writes
SCHEMAS = (1, 2)  # what is read
SKILLS_DIR = "skills"
RESULTS_DIR = Path("evals") / "results"
PREFIX_LEN = 12
MODES = ("full", "scoped")  # written by run_evals.py; "retry" only on older records
REPO_ROOT = Path(__file__).resolve().parent.parent


class HashError(Exception):
    """The skills hash cannot be computed (a git checkout where git fails)."""


class RecordError(Exception):
    """A record file that is unreadable, not JSON, or the wrong shape."""


def _excluded(rel: str) -> bool:
    parts = rel.split("/")
    return "__pycache__" in parts or rel.endswith(".pyc")


def _git(root: Path, *args: str) -> bytes:
    try:
        out = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)
    except OSError as exc:
        raise HashError(f"{root} is a git checkout but git cannot run: {exc}") from exc
    if out.returncode != 0:
        err = out.stderr.decode("utf-8", "replace").strip()
        raise HashError(f"git {' '.join(args)} failed in {root}: {err}")
    return out.stdout


def _git_files(root: Path, sub: str) -> list[str] | None:
    """Tracked and trackable files under `sub`, or None when root is not a git checkout.

    Raises HashError when root is a checkout (it has `.git`) but git fails, so
    the file set never silently changes.
    """
    if not (root / ".git").exists():
        return None
    top = _git(root, "rev-parse", "--show-toplevel").decode("utf-8", "surrogateescape").strip()
    if Path(top).resolve() != root.resolve():
        raise HashError(f"{root} has .git but git reports the checkout root {top}")
    out = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", sub)
    names = {n.decode("utf-8", "surrogateescape") for n in out.split(b"\0") if n}
    # --cached also lists tracked files deleted from the working tree.
    return [n for n in names if (root / n).is_file()]


def _walk_files(root: Path, sub: str) -> list[str]:
    base = root / sub
    files = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            files.append((Path(dirpath) / name).relative_to(root).as_posix())
    return files


def tree_files(root: Path, sub: str) -> list[str]:
    """Sorted root-relative POSIX paths of every hashed file under `sub`
    (git-trackable, or a walk outside git; no __pycache__, no *.pyc)."""
    files = _git_files(root, sub)
    if files is None:
        files = _walk_files(root, sub)
    return sorted(f for f in files if not _excluded(f))


def hash_files(root: Path, files: list[str]) -> str:
    """sha256 over `<path> NUL <file sha256> LF` for each file, in the given order."""
    total = hashlib.sha256()
    for rel in files:
        digest = hashlib.sha256((root / rel).read_bytes()).hexdigest()
        total.update(rel.encode("utf-8", "surrogateescape") + b"\0" + digest.encode() + b"\n")
    return total.hexdigest()


def skill_files(root: Path = REPO_ROOT) -> list[str]:
    """Sorted repo-relative POSIX paths of every file the skills hash covers."""
    return tree_files(root, SKILLS_DIR)


def skills_hash(root: Path = REPO_ROOT, files: list[str] | None = None) -> str:
    """The full sha256 hex digest of the skills content (see the module docstring)."""
    return hash_files(root, skill_files(root) if files is None else files)


def _skill_of(rel: str) -> str | None:
    parts = rel.split("/")
    return parts[1] if len(parts) >= 3 else None


def skill_names(root: Path = REPO_ROOT, files: list[str] | None = None) -> list[str]:
    """The skills: every `skills/<skill>/` folder that holds a hashed file, sorted."""
    files = skill_files(root) if files is None else files
    return sorted({s for s in map(_skill_of, files) if s is not None})


def skill_hash(root: Path, skill: str, files: list[str] | None = None) -> str:
    """One skill's hash: the whole hash's formula over its files only."""
    files = skill_files(root) if files is None else files
    return hash_files(root, [f for f in files if _skill_of(f) == skill])


def skill_hashes(root: Path = REPO_ROOT, files: list[str] | None = None) -> dict[str, str]:
    """{skill: its hash} for every skill."""
    files = skill_files(root) if files is None else files
    return {s: skill_hash(root, s, files) for s in skill_names(root, files)}


def stray_skill_files(root: Path = REPO_ROOT, files: list[str] | None = None) -> list[str]:
    """Hashed files directly under skills/, in no skill folder (AD-13 Coverage)."""
    files = skill_files(root) if files is None else files
    return [f for f in files if f.count("/") == 1]


def descriptions_hash(root: Path = REPO_ROOT, files: list[str] | None = None) -> str:
    """sha256 of the JSON list of [skill, name, description] for every skill,
    in skill-name order; name and description come from SKILL.md's frontmatter,
    parsed as validate_skills.py parses it (None when absent or unparseable)."""
    import yaml  # noqa: PLC0415 - only the descriptions hash needs it
    import validate_skills  # noqa: PLC0415

    entries = []
    for skill in skill_names(root, files):
        name = desc = None
        try:
            raw, _ = validate_skills.split_frontmatter(
                (root / SKILLS_DIR / skill / "SKILL.md").read_text(encoding="utf-8"))
            data = yaml.safe_load(raw) if raw is not None else None
        except (OSError, UnicodeDecodeError, yaml.YAMLError):
            data = None
        if isinstance(data, dict):
            name, desc = data.get("name"), data.get("description")
        entries.append([skill, name, desc])
    text = json.dumps(entries, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def results_dir(root: Path = REPO_ROOT) -> Path:
    return root / RESULTS_DIR


def record_path(root: Path, date: str, full_hash: str, mode: str) -> Path:
    """`<date>-<hash12>-<mode>.json`, so a scoped and a full record of one day never collide."""
    return results_dir(root) / f"{date}-{full_hash[:PREFIX_LEN]}-{mode}.json"


def load_record(path: Path) -> dict:
    """Parse and validate one record (schema 1 or 2); raise RecordError naming the file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise RecordError(f"{path}: cannot read: {exc.strerror or exc}") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise RecordError(f"{path}: not JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise RecordError(f"{path}: not a JSON object")
    schema = data.get("schema")
    if type(schema) is not int or schema not in SCHEMAS:
        raise RecordError(f"{path}: schema is {schema!r}, expected one of {', '.join(map(str, SCHEMAS))}")
    if not isinstance(data.get("skills_hash"), str):
        raise RecordError(f"{path}: skills_hash missing or not a string")
    if type(data.get("passed")) is not bool:
        raise RecordError(f"{path}: passed missing or not true/false")
    if schema == 2:
        for key, kind, what in (("skill_hashes", dict, "an object"), ("covers", dict, "an object"),
                                ("descriptions_hash", str, "a string"), ("mode", str, "a string"),
                                ("scenarios", list, "a list")):
            if not isinstance(data.get(key), kind):
                raise RecordError(f"{path}: {key} missing or not {what} (schema 2)")
    return data


def _name_re(full_hash: str) -> re.Pattern:
    prefix = re.escape(full_hash[:PREFIX_LEN])
    return re.compile(rf"\d{{4}}-\d\d-\d\d-{prefix}(-[a-z]+)?\.json")


def candidate_records(root: Path, full_hash: str) -> list[Path]:
    """Record files for the hash's 12-character prefix, by the old name
    (`<date>-<hash12>.json`) or the new (`<date>-<hash12>-<mode>.json`);
    never a `.failed-` one. Sorted by name, so by date."""
    folder = results_dir(root)
    if not folder.is_dir():
        return []
    pattern = _name_re(full_hash)
    return sorted(p for p in folder.glob(f"*-{full_hash[:PREFIX_LEN]}*.json")
                  if p.is_file() and pattern.fullmatch(p.name))


def find_passing(root: Path, full_hash: str) -> Path | None:
    """The newest passing record for exactly this hash, or None.

    Raises RecordError when any candidate (same 12-character prefix) is malformed.
    """
    found = None
    for path in candidate_records(root, full_hash):
        data = load_record(path)
        if data["skills_hash"] == full_hash and data["passed"] is True:
            found = path  # sorted by name, so the last one is the newest date
    return found


def uncovered(data: dict, hashes: dict[str, str], desc_hash: str) -> list[str]:
    """What keeps a passing record with the current whole hash from covering
    every skill: each skill not covered at its current hash, and a stale
    descriptions hash. Empty for a schema-1 record (it counts by whole hash)."""
    if data.get("schema") == 1:
        return []
    covers = data.get("covers") if isinstance(data.get("covers"), dict) else {}
    out = [s for s in sorted(hashes) if covers.get(s) != hashes[s]]
    if data.get("descriptions_hash") != desc_hash:
        out.append("(descriptions hash)")
    return out


def find_covering(root: Path, full_hash: str, hashes: dict[str, str],
                  desc_hash: str) -> tuple[Path | None, list[str]]:
    """(the newest passing record for this whole hash that covers every skill
    at its current hash, or None; and, when None, what the newest passing
    candidate leaves uncovered, or every skill when none passes).

    Raises RecordError when any candidate is malformed."""
    found, gaps = None, None
    for path in candidate_records(root, full_hash):
        data = load_record(path)
        if data["skills_hash"] != full_hash or data["passed"] is not True:
            continue
        missing = uncovered(data, hashes, desc_hash)
        if missing:
            gaps = missing
        else:
            found = path
    if found is not None:
        return found, []
    return None, gaps if gaps is not None else sorted(hashes)
