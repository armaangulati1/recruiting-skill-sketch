import copy
import json

from recruitskill import evaluate, notes as notes_mod

GOLDEN = json.loads((notes_mod.GOLDEN_DIR / "SN-007.json").read_text())


def test_identical_scorecards_agree_everywhere():
    ag = evaluate.compare(GOLDEN, copy.deepcopy(GOLDEN))
    assert ag.recommendation_match
    assert ag.exact_count == 5
    assert ag.within_one_count == 5
    assert ag.total == 5


def test_one_off_score_is_within_one_but_not_exact():
    got = copy.deepcopy(GOLDEN)
    got["dimensions"][1]["score"] = 3
    ag = evaluate.compare(GOLDEN, got)
    assert ag.exact_count == 4
    assert ag.within_one_count == 5


def test_two_off_score_is_neither():
    got = copy.deepcopy(GOLDEN)
    got["dimensions"][1]["score"] = 2
    ag = evaluate.compare(GOLDEN, got)
    assert ag.exact_count == 4
    assert ag.within_one_count == 4


def test_null_against_a_number_is_a_mismatch_not_a_near_miss():
    got = copy.deepcopy(GOLDEN)
    got["dimensions"][4]["score"] = 3
    ag = evaluate.compare(GOLDEN, got)
    assert ag.exact_count == 4
    assert ag.within_one_count == 4


def test_null_against_null_counts_as_agreement():
    ag = evaluate.compare(GOLDEN, copy.deepcopy(GOLDEN))
    practical = [d for d in ag.dimensions if d.name == "practical_fit"][0]
    assert practical.both_null
    assert practical.exact


def test_recommendation_mismatch_is_reported():
    got = copy.deepcopy(GOLDEN)
    got["overall_recommendation"] = "hold"
    ag = evaluate.compare(GOLDEN, got)
    assert not ag.recommendation_match
    assert ag.golden_recommendation == "advance"
    assert ag.got_recommendation == "hold"


def test_a_dimension_missing_from_the_output_never_counts_as_agreement():
    """Omitting practical_fit must not be credited as agreeing with a null."""
    got = copy.deepcopy(GOLDEN)
    got["dimensions"] = got["dimensions"][:2]
    ag = evaluate.compare(GOLDEN, got)
    assert ag.total == 5
    assert ag.exact_count == 2
    assert ag.within_one_count == 2
    practical = [d for d in ag.dimensions if d.name == "practical_fit"][0]
    assert practical.missing_from_output
    assert not practical.both_null
    assert not practical.exact


def test_summary_counts_missing_dimensions():
    got = copy.deepcopy(GOLDEN)
    got["dimensions"] = got["dimensions"][:4]
    s = evaluate.summarize([evaluate.compare(GOLDEN, got)])
    assert s["dimensions_missing_from_output"] == 1


def test_summary_reports_raw_counts_and_no_percentages():
    ags = [evaluate.compare(GOLDEN, copy.deepcopy(GOLDEN)) for _ in range(3)]
    s = evaluate.summarize(ags)
    assert s == {
        "n_cases": 3,
        "recommendation_matches": 3,
        "dimension_cells": 15,
        "exact_score_matches": 15,
        "within_one_score_matches": 15,
        "dimensions_missing_from_output": 0,
    }
    assert not any("pct" in k or "percent" in k or "rate" in k for k in s)
