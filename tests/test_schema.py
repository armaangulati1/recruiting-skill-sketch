import copy
import json

import pytest

from recruitskill import notes as notes_mod, schema

GOLDEN = json.loads((notes_mod.GOLDEN_DIR / "SN-001.json").read_text())


def card():
    return copy.deepcopy(GOLDEN)


def test_a_golden_scorecard_validates():
    assert schema.validate_scorecard(card()) == []


def test_missing_top_level_key_fails():
    c = card()
    del c["unknowns"]
    assert any("missing top level keys" in e for e in schema.validate_scorecard(c))


def test_unexpected_top_level_key_fails():
    c = card()
    c["overall_score"] = 4
    assert any("unexpected top level keys" in e for e in schema.validate_scorecard(c))


def test_dimension_order_must_match_the_rubric():
    c = card()
    c["dimensions"][0], c["dimensions"][1] = c["dimensions"][1], c["dimensions"][0]
    assert any("in that order" in e for e in schema.validate_scorecard(c))


def test_dropping_a_dimension_fails():
    c = card()
    c["dimensions"].pop()
    assert schema.validate_scorecard(c)


@pytest.mark.parametrize("bad", [0, 5, "3", 3.0, True])
def test_out_of_range_or_wrong_typed_scores_fail(bad):
    c = card()
    c["dimensions"][0]["score"] = bad
    assert any("score must be" in e for e in schema.validate_scorecard(c))


def test_score_without_evidence_fails():
    c = card()
    c["dimensions"][0]["evidence"] = []
    assert any("no evidence quote" in e for e in schema.validate_scorecard(c))


def test_null_score_with_evidence_fails():
    c = card()
    c["dimensions"][0]["score"] = None
    assert any("null score but cites evidence" in e for e in schema.validate_scorecard(c))


def test_null_score_with_no_evidence_is_valid():
    c = card()
    c["dimensions"][4]["score"] = None
    c["dimensions"][4]["evidence"] = []
    assert schema.validate_scorecard(c) == []


def test_bad_confidence_fails():
    c = card()
    c["dimensions"][0]["confidence"] = "very high"
    assert any("confidence must be" in e for e in schema.validate_scorecard(c))


def test_bad_recommendation_fails():
    c = card()
    c["overall_recommendation"] = "yes"
    assert any("overall_recommendation must be" in e for e in schema.validate_scorecard(c))


def test_unknown_flag_fails():
    c = card()
    c["flags"] = ["vibes_positive"]
    assert any("unknown flags" in e for e in schema.validate_scorecard(c))


def test_duplicate_flags_fail():
    c = card()
    c["flags"] = ["partial_screen", "partial_screen"]
    assert any("duplicates" in e for e in schema.validate_scorecard(c))


def test_bad_date_format_fails():
    c = card()
    c["screen_date"] = "July 6 2026"
    assert any("screen_date" in e for e in schema.validate_scorecard(c))


def test_evidence_object_with_extra_keys_fails():
    c = card()
    c["dimensions"][0]["evidence"][0]["line"] = 12
    assert any("only a 'quote' key" in e for e in schema.validate_scorecard(c))


def test_non_object_input_fails_cleanly():
    assert schema.validate_scorecard(["not", "an", "object"]) == [
        "top level value is not a JSON object"
    ]


def test_parse_scorecard_accepts_a_fenced_block():
    fenced = "```json\n" + json.dumps(GOLDEN) + "\n```"
    assert schema.parse_scorecard(fenced)["candidate_id"] == "SN-001"
    assert not schema.emitted_bare_json(fenced)
    assert schema.emitted_bare_json(json.dumps(GOLDEN))


def test_groundedness_accepts_verbatim_quotes_across_line_wraps():
    note = notes_mod.load_note_by_id("SN-001")
    assert schema.check_groundedness(card(), note.redacted_body) == []


def test_groundedness_catches_an_invented_quote():
    note = notes_mod.load_note_by_id("SN-001")
    c = card()
    c["dimensions"][0]["evidence"][0]["quote"] = "I rewrote the whole system in a weekend"
    errs = schema.check_groundedness(c, note.redacted_body)
    assert len(errs) == 1
    assert "not found verbatim" in errs[0]


def test_groundedness_catches_a_paraphrase():
    note = notes_mod.load_note_by_id("SN-001")
    c = card()
    c["dimensions"][2]["evidence"][0]["quote"] = (
        "she pulled fifty examples and had the ops lead choose a definition"
    )
    assert schema.check_groundedness(c, note.redacted_body)


@pytest.mark.parametrize(
    "scores,expected",
    [
        ([4, 4, 4, 4, 4], "advance"),
        ([3, 3, 3, None, None], "advance"),
        ([4, 4, 4, 4, 1], "no_advance"),
        ([2, 2, 2, 4, 4], "no_advance"),
        ([3, None, None, None, None], "hold"),
        ([None, None, None, None, None], "hold"),
        ([3, 3, 2, None, None], "hold"),
    ],
)
def test_recommendation_rule(scores, expected):
    c = card()
    for dim, s in zip(c["dimensions"], scores, strict=True):
        dim["score"] = s
    assert schema.expected_recommendation(c) == expected


def test_recommendation_rule_violation_is_reported():
    c = card()
    c["overall_recommendation"] = "no_advance"
    errs = schema.check_recommendation_rule(c)
    assert len(errs) == 1
    assert "advance" in errs[0]
