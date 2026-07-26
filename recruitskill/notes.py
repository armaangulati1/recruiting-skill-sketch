"""Load synthetic screening notes and their frontmatter."""

from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple

from .redact import RedactionResult, redact
from .skillfile import REPO_ROOT

NOTES_DIR = REPO_ROOT / "data" / "notes"
GOLDEN_DIR = REPO_ROOT / "data" / "golden"
GOLDEN_DIRS = {
    "v1": GOLDEN_DIR,
    "v2": REPO_ROOT / "data" / "golden_v2",
}


def golden_dir(version: str = "v1") -> Path:
    """Golden labels are per skill version, because the schema differs."""
    try:
        return GOLDEN_DIRS[version]
    except KeyError:
        raise ValueError(f"no golden set for skill version {version!r}") from None


class Note(NamedTuple):
    note_id: str
    meta: dict
    raw_body: str
    redacted_body: str
    redaction: RedactionResult
    path: Path


def _parse_frontmatter(raw: str) -> tuple[dict, str]:
    if not raw.startswith("---"):
        return {}, raw
    end = raw.find("\n---", 3)
    if end == -1:
        return {}, raw
    meta = {}
    for line in raw[3:end].splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line.strip())
        if m:
            meta[m.group(1)] = m.group(2).strip()
    return meta, raw[end + 4 :].lstrip("\n")


def load_note(path: Path) -> Note:
    meta, body = _parse_frontmatter(path.read_text(encoding="utf-8"))
    result = redact(body)
    return Note(
        note_id=meta.get("candidate_id", path.stem),
        meta=meta,
        raw_body=body,
        redacted_body=result.text,
        redaction=result,
        path=path,
    )


def load_all_notes(notes_dir: Path = NOTES_DIR) -> list[Note]:
    return [load_note(p) for p in sorted(notes_dir.glob("*.md"))]


def load_note_by_id(note_id: str, notes_dir: Path = NOTES_DIR) -> Note:
    for note in load_all_notes(notes_dir):
        if note.note_id == note_id:
            return note
    raise KeyError(f"no note with candidate_id {note_id!r} in {notes_dir}")


def golden_ids(directory: Path | None = None) -> list[str]:
    return [p.stem for p in sorted((directory or GOLDEN_DIR).glob("*.json"))]
