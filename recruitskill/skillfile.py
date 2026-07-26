"""Read the Agent Skill file and expose its contents to the runtime.

This is the piece that makes the repo honest about what it is demonstrating. The
skill is not a prompt string buried in Python. It is a file in the Agent Skills
format that a Claude surface could load directly, and the CLI derives its rubric,
its allowed flags, and its prompt body from that same file. If someone edits
SKILL.md, the CLI changes with it and the tests notice.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "skills" / "screening-note-scorecard"
SKILL_PATH = SKILL_DIR / "SKILL.md"
SKILL_V2_PATH = SKILL_DIR / "SKILL_v2.md"

SKILL_VERSIONS = {"v1": SKILL_PATH, "v2": SKILL_V2_PATH}

# v1 produced the committed run in results/eval_2026-07-26.json. Editing it would
# desync the artifact from its own evidence, so the hash is pinned and a test
# fails if a byte moves. Improvements go in SKILL_v2.md.
SKILL_V1_SHA256 = "ae706f0c08b526ac8eaeffb0effb8cbd9532d247a04a8d573916e823d8661abb"


def skill_path(version: str = "v1") -> Path:
    try:
        return SKILL_VERSIONS[version]
    except KeyError:
        raise ValueError(
            f"unknown skill version {version!r}, expected one of {sorted(SKILL_VERSIONS)}"
        ) from None


class Skill(NamedTuple):
    name: str
    description: str
    body: str
    path: Path


def _split_frontmatter(raw: str) -> tuple[dict, str]:
    if not raw.startswith("---"):
        raise ValueError("SKILL.md must open with a YAML frontmatter block")
    end = raw.find("\n---", 3)
    if end == -1:
        raise ValueError("SKILL.md frontmatter block is not closed")
    head = raw[3:end]
    body = raw[end + 4 :].lstrip("\n")

    meta: dict = {}
    key = None
    for line in head.splitlines():
        if not line.strip():
            continue
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m:
            key = m.group(1)
            meta[key] = m.group(2).strip()
        elif key is not None:
            meta[key] = (meta[key] + " " + line.strip()).strip()
    return meta, body


def load_skill(path: Path | str = SKILL_PATH) -> Skill:
    """Load a skill by path, or by version string such as "v1" or "v2"."""
    if isinstance(path, str):
        path = skill_path(path)
    raw = path.read_text(encoding="utf-8")
    meta, body = _split_frontmatter(raw)
    for required in ("name", "description"):
        if not meta.get(required):
            raise ValueError(f"SKILL.md frontmatter is missing '{required}'")
    return Skill(name=meta["name"], description=meta["description"], body=body, path=path)


def rubric_dimensions(skill: Skill | None = None) -> list[str]:
    """Parse the ordered rubric keys out of the skill's rubric table."""
    skill = skill or load_skill()
    dims: list[str] = []
    in_table = False
    for line in skill.body.splitlines():
        stripped = line.strip()
        if stripped.startswith("| Key |"):
            in_table = True
            continue
        if in_table:
            if not stripped.startswith("|"):
                break
            cell = stripped.split("|")[1].strip()
            m = re.match(r"^`([a-z_]+)`$", cell)
            if m:
                dims.append(m.group(1))
    if not dims:
        raise ValueError("could not parse the rubric table out of SKILL.md")
    return dims


def allowed_flags(skill: Skill | None = None) -> set[str]:
    """Parse the allowed flag vocabulary out of the skill's flag list."""
    skill = skill or load_skill()
    section = skill.body.split("### Allowed flags", 1)
    if len(section) != 2:
        raise ValueError("SKILL.md is missing the 'Allowed flags' section")
    tail = section[1].split("\n## ", 1)[0]
    flags = re.findall(r"^-\s+`([a-z_]+)`", tail, flags=re.MULTILINE)
    if not flags:
        raise ValueError("could not parse any allowed flags out of SKILL.md")
    return set(flags)


def supports_override(skill: Skill | None = None) -> bool:
    """True if this skill version defines the recommendation_override field.

    Detected from the skill body rather than from a version number, so the
    schema follows whatever the shipped file actually says.
    """
    skill = skill or load_skill()
    return "recommendation_override" in skill.body


RECOMMENDATIONS = ("advance", "hold", "no_advance")
CONFIDENCES = ("high", "medium", "low")
