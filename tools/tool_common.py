"""Helpers shared by the epic 4 tools (pin_roll, release, mine_failure_modes, gen_refs).

Standard library only, so every PEP 723 script can import it through
`sys.path`. Each tool keeps its own error class and wording: the helpers take
the error class (and, for versions, the message) from the caller.

Not a script: there is nothing to run.
"""

from __future__ import annotations

import argparse
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

_VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")  # always used with fullmatch
_META_KEY_RE = re.compile(r"^(?P<indent>[ \t]+)(?P<key>[A-Za-z0-9_-]+):")

DEFAULT_VERSION_MESSAGE = "{!r} is not a plain x.y.z version"


# ---- X.Y.Z versions -----------------------------------------------------------

def parse_version(text: str, error: type[Exception],
                  message: str = DEFAULT_VERSION_MESSAGE) -> tuple[int, int, int]:
    """(x, y, z) for a plain `x.y.z`; else raises `error(message.format(text))`."""
    m = _VERSION_RE.fullmatch(text)
    if not m:
        raise error(message.format(text))
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


# ---- the command runner -------------------------------------------------------

@dataclass
class Proc:
    returncode: int
    stdout: str = ""
    stderr: str = ""


Runner = Callable[[list[str]], Proc]


def make_runner(root: Path, timeout: float) -> Runner:
    """Runs a command in `root`; a missing program or a timeout is exit 127."""
    def runner(args: list[str]) -> Proc:
        try:
            p = subprocess.run(args, cwd=root, capture_output=True, text=True, timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return Proc(127, "", str(exc))
        return Proc(p.returncode, p.stdout, p.stderr)
    return runner


# ---- argument parsing that reports through JSON --------------------------------

class ArgError(Exception):
    pass


class JsonArgParser(argparse.ArgumentParser):
    def error(self, message: str):  # report through the JSON summary instead of exiting
        raise ArgError(f"{self.prog}: error: {message}")


# ---- the SKILL.md `metadata:` block --------------------------------------------

@dataclass(frozen=True)
class MetaKey:
    line: int  # index into the lines
    key: str
    indent: str


@dataclass(frozen=True)
class MetadataBlock:
    end: int  # index of the closing '---' line
    meta: int  # index of the `metadata:` line
    keys: list[MetaKey]  # in file order


def metadata_lines(rel: str, lines: list[str], error: type[Exception]) -> MetadataBlock:
    """The frontmatter bounds and the `metadata:` keys of a SKILL.md's lines.

    Comments and blank lines inside `metadata:` are skipped; the next top-level
    key ends the block. Raises `error` when the frontmatter or the block is missing.
    """
    if not lines or lines[0].rstrip("\r\n") != "---":
        raise error(f"{rel} does not open with '---' YAML frontmatter")
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip("\r\n") == "---"), None)
    if end is None:
        raise error(f"{rel} frontmatter is never closed")
    meta = next((i for i in range(1, end) if lines[i].rstrip("\r\n").rstrip() == "metadata:"), None)
    if meta is None:
        raise error(f"{rel} frontmatter has no `metadata:` block")
    keys: list[MetaKey] = []
    for i in range(meta + 1, end):
        m = _META_KEY_RE.match(lines[i])
        if not m:
            stripped = lines[i].strip()
            if stripped and not stripped.startswith("#") and not lines[i][:1].isspace():
                break  # the next top-level key ends the block
            continue
        keys.append(MetaKey(i, m.group("key"), m.group("indent")))
    return MetadataBlock(end, meta, keys)


def eol_of(line: str) -> str:
    """The line ending of one line ('' for a last line without one)."""
    return line[len(line.rstrip("\r\n")):]
