"""Conventions this repo must not break, checked mechanically rather than by eye."""


import pytest

from recruitskill.redact import contains_contact_info
from recruitskill.skillfile import REPO_ROOT

EM_DASH = chr(0x2014)

SKIP_DIRS = {".venv", "__pycache__", ".pytest_cache", ".git", "cache", ".ruff_cache"}


def _tracked_files(suffixes):
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in suffixes:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        yield path


TEXT_FILES = sorted(_tracked_files({".md", ".py", ".json", ".sh", ".toml"}))


def test_the_file_scan_actually_finds_files():
    assert len(TEXT_FILES) > 15


def _is_recorded_model_output(path) -> bool:
    """Result records hold verbatim model output and are evidence, not prose.

    They are exempt from house style on purpose. Editing a stored response so a
    style check passes would turn evidence into fiction, and the live run's
    scorecards do contain em dashes the model wrote. The exemption is scoped to
    result JSON so it cannot quietly cover anything hand written.
    """
    return path.parent.name == "results" and path.suffix == ".json"


@pytest.mark.parametrize(
    "path", TEXT_FILES, ids=[str(p.relative_to(REPO_ROOT)) for p in TEXT_FILES]
)
def test_no_em_dashes_in_authored_text(path):
    if path.name == "test_repo_conventions.py":
        pytest.skip("this file names the character it is checking for")
    if _is_recorded_model_output(path):
        pytest.skip("recorded model output is evidence and is never edited for style")
    text = path.read_text(encoding="utf-8")
    assert EM_DASH not in text, f"em dash in {path.relative_to(REPO_ROOT)}"


def test_the_evidence_exemption_is_narrow():
    """Only result JSON is exempt. Prose in results/ is still authored text."""
    assert _is_recorded_model_output(REPO_ROOT / "results" / "eval_2026-07-26.json")
    assert not _is_recorded_model_output(REPO_ROOT / "results" / "README.md")
    assert not _is_recorded_model_output(REPO_ROOT / "README.md")
    assert not _is_recorded_model_output(REPO_ROOT / "data" / "golden" / "SN-001.json")


def test_recorded_model_output_is_preserved_verbatim():
    """The live record really does contain what the exemption exists for.

    If this ever fails, the record was probably edited. That is the failure this
    test is here to catch, not a style problem.
    """
    import json

    live = REPO_ROOT / "results" / "eval_2026-07-26.json"
    raw = live.read_text(encoding="utf-8")
    assert '"cases_run": 3' in raw
    record = json.loads(raw)
    assert record["usage"]["api_calls"] == 3
    assert record["structure"]["cases_fully_grounded"] == 3
    assert record["structure"]["ungrounded_quote_count"] == 0
    # The model wrote em dashes into its rationales. They stay. The file stores
    # them as backslash-u escapes, so the literal character only appears once the
    # JSON is decoded, which is also why a plain text scan of the file is clean.
    text = json.dumps(record["records"], ensure_ascii=False)
    assert EM_DASH in text, "expected verbatim model output to retain its em dashes"
    assert EM_DASH not in raw, "em dashes should be stored escaped, not raw"


DOC_FILES = sorted(_tracked_files({".md"}))


@pytest.mark.parametrize(
    "path", DOC_FILES, ids=[str(p.relative_to(REPO_ROOT)) for p in DOC_FILES]
)
def test_no_contact_details_in_prose_docs(path):
    """Synthetic notes are allowed to contain fake contact details.

    Everything else in the repo, the docs a reader lands on first, must not.
    """
    if path.parent.name == "notes":
        return
    assert not contains_contact_info(path.read_text(encoding="utf-8"))


# RFC 2606 and RFC 6761 reserve these for documentation. Anything using them is
# guaranteed not to resolve to a real mailbox or a real site.
RESERVED_SUFFIXES = (".example", "example.com", "example.org", "example.net", ".invalid", ".test")


def test_synthetic_notes_use_reserved_contact_domains():
    """Fake contact details must be unroutable, not merely invented."""
    for path in sorted((REPO_ROOT / "data" / "notes").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for token in text.split():
            bare = token.strip(".,;:)")
            if "@" in bare and "." in bare:
                assert bare.endswith(RESERVED_SUFFIXES), (
                    f"{path.name} uses a non reserved email domain: {bare}"
                )
            if bare.startswith("http"):
                host = bare.split("//", 1)[-1].split("/", 1)[0]
                assert host.endswith(RESERVED_SUFFIXES), (
                    f"{path.name} uses a non reserved host: {host}"
                )


def test_synthetic_notes_use_reserved_phone_numbers():
    """555-0100 through 555-0199 is the only range reserved for fiction.

    No escape clause. A number whose last seven digits are not 555 01xx is a
    number that could ring somebody, and it does not belong in a public repo.
    """
    import re

    found = 0
    for path in sorted((REPO_ROOT / "data" / "notes").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for match in re.findall(r"\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}|\b\d{3}[.-]\d{4}\b", text):
            found += 1
            digits = re.sub(r"\D", "", match)
            local = digits[-7:]
            assert local.startswith("555"), (
                f"{path.name}: {match} does not use the 555 exchange"
            )
            line = int(local[3:])
            assert 100 <= line <= 199, (
                f"{path.name}: {match} is outside the reserved 555-0100 to 555-0199 block"
            )
    assert found >= 2, "a vacuous pass would mean no phone numbers were checked"


def test_no_real_hiring_claim_language_in_the_docs():
    """Guard against the repo ever implying real recruiters used this."""
    banned = [
        "used by our recruiters",
        "used by real recruiters",
        "in production at",
        "deployed to recruiters",
    ]
    for path in DOC_FILES:
        low = path.read_text(encoding="utf-8").lower()
        for phrase in banned:
            assert phrase not in low, f"{path.name} contains {phrase!r}"


def test_required_top_level_docs_exist():
    for name in ("README.md", "TEACHING.md", "EVAL.md", "LICENSE"):
        assert (REPO_ROOT / name).exists(), f"missing {name}"
    assert (REPO_ROOT / "skills" / "screening-note-scorecard" / "SKILL.md").exists()
