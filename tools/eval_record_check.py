# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Fail unless one passing eval record covers the current skill content (R12, AD-14).

Computes the whole skills hash, each skill's hash and the descriptions hash
(see tools/eval_record.py), and looks among the records named for the whole
hash's 12-character prefix (`evals/results/<date>-<hash12>.json` or
`<date>-<hash12>-<mode>.json`; never a `.failed-` one) for one whose
`skills_hash` equals the full hash and whose `passed` is true, and that:

  - is schema 2, lists every current skill in `covers` at its current hash,
    and has the current `descriptions_hash`; or
  - is schema 1, which counts by that whole-hash match alone.

It trusts each record's coverage list: CI has no test project. A file
directly under `skills/` (in no skill folder) fails the check. Runs in CI; it
never runs an eval itself.

Prints one JSON object:
  {"ok": bool, "skills_hash": str, "record": <path>|null, "uncovered": [str],
   "reason": str}

Exit codes:
  0  a covering record was found
  1  none was found (the reason names each uncovered skill), or a file sits
     directly under skills/: run `uv run tools/run_evals.py`, then commit the record
  2  a record with this hash prefix is malformed (not JSON, or schema is not
     1 or 2, or a schema-2 field is missing), or the skills hash cannot be
     computed (git fails inside the checkout)

Run: uv run tools/eval_record_check.py [--root <dir>]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import eval_record

FIX = "run `uv run tools/run_evals.py`, then commit the record it writes to evals/results/"


def check(root: Path) -> tuple[int, dict]:
    try:
        files = eval_record.skill_files(root)
        full = eval_record.skills_hash(root, files)
        hashes = eval_record.skill_hashes(root, files)
        desc = eval_record.descriptions_hash(root, files)
    except eval_record.HashError as exc:
        return 2, {"ok": False, "skills_hash": None, "record": None, "uncovered": [],
                   "reason": f"cannot compute the skills hash: {exc}"}
    out = {"ok": False, "skills_hash": full, "record": None, "uncovered": [], "reason": ""}
    stray = eval_record.stray_skill_files(root, files)
    if stray:
        out["reason"] = (f"file(s) directly under skills/, in no skill folder: {', '.join(stray)}; "
                         "move each into a skill folder or remove it")
        return 1, out
    try:
        found, gaps = eval_record.find_covering(root, full, hashes, desc)
    except eval_record.RecordError as exc:
        out["reason"] = f"malformed record: {exc}"
        return 2, out
    if found is None:
        out["uncovered"] = gaps
        passing = eval_record.find_passing(root, full)
        candidates = eval_record.candidate_records(root, full)
        what = ("no record" if not candidates else "no passing record" if passing is None
                else f"the passing record {passing.relative_to(root).as_posix()} does not cover every skill")
        out["reason"] = (f"{what} for skills hash {full[:eval_record.PREFIX_LEN]}; "
                         f"uncovered: {', '.join(gaps) or 'none'}; {FIX}")
        return 1, out
    out["ok"] = True
    out["record"] = found.relative_to(root).as_posix()
    schema = eval_record.load_record(found).get("schema")
    out["reason"] = ("passing record covers every skill at its current hash" if schema == 2
                     else "passing schema-1 record matches the whole skills hash")
    return 0, out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=eval_record.REPO_ROOT,
                        help="repo root (default: this repo)")
    args = parser.parse_args(argv)
    code, out = check(args.root.resolve())
    print(json.dumps(out, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
