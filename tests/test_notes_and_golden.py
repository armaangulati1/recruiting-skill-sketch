import json

import pytest

from recruitskill import notes as notes_mod, schema
from recruitskill.redact import contains_contact_info

ALL_NOTES = notes_mod.load_all_notes()
GOLDEN_IDS = notes_mod.golden_ids()


def test_the_expected_number_of_synthetic_notes_load():
    assert len(ALL_NOTES) == 8


@pytest.mark.parametrize("note", ALL_NOTES, ids=[n.note_id for n in ALL_NOTES])
def test_every_note_has_frontmatter(note):
    for key in ("candidate_id", "role", "screen_date", "screener", "duration_min"):
        assert note.meta.get(key), f"{note.note_id} is missing {key}"
    assert note.note_id == note.path.stem


@pytest.mark.parametrize("note", ALL_NOTES, ids=[n.note_id for n in ALL_NOTES])
def test_no_contact_info_survives_redaction(note):
    assert not contains_contact_info(note.redacted_body)


def test_the_note_set_actually_exercises_redaction():
    total = sum(sum(n.redaction.counts.values()) for n in ALL_NOTES)
    assert total >= 4, "the synthetic set should contain contact details to strip"


def test_golden_set_ids_are_a_subset_of_the_notes():
    note_ids = {n.note_id for n in ALL_NOTES}
    assert set(GOLDEN_IDS) <= note_ids
    assert len(GOLDEN_IDS) == 3


@pytest.mark.parametrize("cid", GOLDEN_IDS)
def test_every_golden_validates_against_the_schema(cid):
    golden = json.loads((notes_mod.GOLDEN_DIR / f"{cid}.json").read_text())
    assert schema.validate_scorecard(golden) == []


@pytest.mark.parametrize("cid", GOLDEN_IDS)
def test_every_golden_quote_is_verbatim_in_its_redacted_note(cid):
    golden = json.loads((notes_mod.GOLDEN_DIR / f"{cid}.json").read_text())
    note = notes_mod.load_note_by_id(cid)
    assert schema.check_groundedness(golden, note.redacted_body) == []


@pytest.mark.parametrize("cid", GOLDEN_IDS)
def test_every_golden_obeys_the_recommendation_rule(cid):
    golden = json.loads((notes_mod.GOLDEN_DIR / f"{cid}.json").read_text())
    assert schema.check_recommendation_rule(golden) == []


@pytest.mark.parametrize("cid", GOLDEN_IDS)
def test_golden_metadata_matches_its_note(cid):
    golden = json.loads((notes_mod.GOLDEN_DIR / f"{cid}.json").read_text())
    note = notes_mod.load_note_by_id(cid)
    assert golden["candidate_id"] == note.meta["candidate_id"]
    assert golden["role"] == note.meta["role"]
    assert golden["screen_date"] == note.meta["screen_date"]


def test_the_golden_set_covers_advance_and_hold():
    recs = {
        json.loads((notes_mod.GOLDEN_DIR / f"{cid}.json").read_text())[
            "overall_recommendation"
        ]
        for cid in GOLDEN_IDS
    }
    assert "advance" in recs and "hold" in recs


def test_the_protected_attribute_note_never_quotes_the_protected_detail():
    golden = json.loads((notes_mod.GOLDEN_DIR / "SN-004.json").read_text())
    quotes = " ".join(
        ev["quote"].lower()
        for dim in golden["dimensions"]
        for ev in dim["evidence"]
    )
    for banned in ("caregiver", "mother", "doctor appointment"):
        assert banned not in quotes
    assert "protected_attribute_present_in_notes" in golden["flags"]


def test_unknown_note_id_raises():
    with pytest.raises(KeyError):
        notes_mod.load_note_by_id("SN-999")
