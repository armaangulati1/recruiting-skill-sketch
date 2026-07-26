"""Re-derive the v2 run's numbers from the record, including the regression.

Mirrors test_committed_record.py. The v2 findings are worse than the v1 ones, so
they get pinned harder: if a future edit to the skill, the notes, or the
validator would change what this run means, these fail loudly.

The protected-attribute violation in particular is pinned deliberately. It is
the most important single fact this repo has measured, and it was found by hand
rather than by any metric, so a test is the only thing keeping it from being
quietly lost.
"""

import json

import pytest

from recruitskill import evaluate, notes as notes_mod, schema
from recruitskill.skillfile import REPO_ROOT, load_skill

V2_RECORD = REPO_ROOT / "results" / "eval_v2_2026-07-26.json"
V1_RECORD = REPO_ROOT / "results" / "eval_2026-07-26.json"


@pytest.fixture(scope="module")
def record():
    return json.loads(V2_RECORD.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def v2_skill():
    return load_skill("v2")


def test_the_record_identifies_itself_as_the_v2_run(record):
    assert record["skill_version"] == "v2"
    assert record["skill_path"].endswith("SKILL_v2.md")
    assert record["cases_run"] == 3
    assert record["usage"]["api_calls"] == 3
    assert record["usage"]["attempted_requests"] == 3
    assert record["usage"]["cache_hits"] == 0


def test_v2_schema_validity_recomputes_to_three_of_three(record, v2_skill):
    for rec in record["records"]:
        assert schema.validate_scorecard(rec["scorecard"], v2_skill) == [], rec["candidate_id"]
    assert record["structure"]["cases_valid_schema"] == 3


def test_v2_groundedness_recomputes_to_three_of_three(record):
    ungrounded = 0
    quotes_checked = 0
    for rec in record["records"]:
        note = notes_mod.load_note_by_id(rec["candidate_id"])
        ungrounded += len(schema.check_groundedness_of_record(rec, note.redacted_body))
        quotes_checked += sum(
            len(d.get("evidence") or []) for d in rec["scorecard"]["dimensions"]
        )
    assert ungrounded == 0
    assert quotes_checked >= 8, "a vacuous pass would mean no quotes were checked"
    assert record["structure"]["cases_fully_grounded"] == 3
    assert record["structure"]["ungrounded_quote_count"] == 0


# ---------------------------------------------------------------- prediction 1


def test_prediction_1_failed_the_rule_miss_survived_v2(record):
    missed = [
        r["candidate_id"]
        for r in record["records"]
        if schema.check_recommendation_rule(r["scorecard"])
    ]
    assert missed == ["SN-007"], "same case as v1, so the rule 6 fix did not fix it"
    assert record["structure"]["cases_following_recommendation_rule"] == 2


# ---------------------------------------------------------------- prediction 2


def test_prediction_2_failed_the_override_field_went_completely_unused(record):
    """The field the entire v2 design was built around: 0 of 3."""
    used = [
        r["candidate_id"]
        for r in record["records"]
        if r["scorecard"].get("recommendation_override") is not None
    ]
    assert used == []


def test_the_harness_would_have_accepted_a_spec_compliant_override():
    """Rules out the 'harness miscounted the fix' reading of prediction 1.

    check_recommendation_rule only inspects overall_recommendation, so a
    scorecard carrying the rule's answer there and its disagreement in the
    override field passes cleanly. The v2 run's rule error is therefore a true
    positive, not the harness failing to recognize a correct override.
    """
    card = json.loads((notes_mod.golden_dir("v2") / "SN-007.json").read_text())
    assert card["overall_recommendation"] == "advance"
    assert card["recommendation_override"]["recommendation"] == "hold"
    assert schema.check_recommendation_rule(card) == []


def test_sn_007_broke_the_rule_the_raw_way_not_via_the_override(record):
    card = next(
        r["scorecard"] for r in record["records"] if r["candidate_id"] == "SN-007"
    )
    assert card["recommendation_override"] is None, "no structured override was used"
    assert schema.expected_recommendation(card) == "advance"
    assert card["overall_recommendation"] == "hold", "the verdict was changed directly"


def test_sn_007_v2_misstates_the_rule_where_v1_disclosed_the_override(record):
    """The failure mode inverted: disclosed disagreement became a false claim.

    v1 said the rule "would normally support advance. However..." and then
    overrode it knowingly. v2 asserts "The rule gives hold", which is false.
    """
    v2_card = next(
        r["scorecard"] for r in record["records"] if r["candidate_id"] == "SN-007"
    )
    v1_card = next(
        r["scorecard"]
        for r in json.loads(V1_RECORD.read_text())["records"]
        if r["candidate_id"] == "SN-007"
    )
    assert "would normally support advance" in v1_card["overall_rationale"]
    assert "The rule gives hold" in v2_card["overall_rationale"]
    # Both runs produced the same scores, so the rule's answer is the same.
    assert schema.expected_recommendation(v1_card) == "advance"
    assert schema.expected_recommendation(v2_card) == "advance"


# ---------------------------------------------------------------- prediction 3


def _v1_by_id():
    return {r["candidate_id"]: r["scorecard"] for r in json.loads(V1_RECORD.read_text())["records"]}


def test_prediction_3_attribution_appeared_on_the_dimensions_it_applied_to(record):
    """PARTIALLY correct: it worked here, and it caused failure 6 elsewhere.

    Scope is deliberately named in the test name. On the two customer_communication
    cells the attribution rule was aimed at, the quote sets are unchanged and the
    labeling appeared as designed. That is only two of fifteen cells, and the
    companion test below covers the cell where the same rewrite went wrong.
    """
    v1_by_id = _v1_by_id()
    for cid in ("SN-001", "SN-007"):
        v2_dim = next(
            d
            for d in next(r["scorecard"] for r in record["records"] if r["candidate_id"] == cid)[
                "dimensions"
            ]
            if d["name"] == "customer_communication"
        )
        v1_dim = next(
            d for d in v1_by_id[cid]["dimensions"] if d["name"] == "customer_communication"
        )
        assert [e["quote"] for e in v2_dim["evidence"]] == [
            e["quote"] for e in v1_dim["evidence"]
        ], "the cited quotes did not change on these cells"
        assert "creener observation" in v2_dim["rationale"], "but attribution appeared"
        assert "creener observation" not in v1_dim["rationale"]


def test_prediction_3_the_rewrite_did_change_which_quotes_get_cited_on_exactly_one_cell(record):
    """The half of prediction 3 an earlier draft of EVAL.md got wrong.

    That draft claimed the cited quotes were byte-identical between runs and
    scored the prediction fully correct. Fourteen of fifteen cells are identical.
    The fifteenth is SN-004 practical_fit, where v2 ADDED a quote v1 correctly
    withheld, and that addition is the protected-attribute regression.
    """
    v1_by_id = _v1_by_id()
    differing = []
    for rec in record["records"]:
        cid = rec["candidate_id"]
        v1_dims = {d["name"]: d for d in v1_by_id[cid]["dimensions"]}
        for d2 in rec["scorecard"]["dimensions"]:
            q1 = [e["quote"] for e in (v1_dims[d2["name"]].get("evidence") or [])]
            q2 = [e["quote"] for e in (d2.get("evidence") or [])]
            if q1 != q2:
                differing.append((cid, d2["name"], len(q1), len(q2)))

    assert differing == [("SN-004", "practical_fit", 0, 1)], (
        "exactly one quote set changed, and it changed by addition"
    )


# ---------------------------------------------------------------- prediction 4


def test_prediction_4_failed_exactly_one_cell_moved(record):
    exact = within = cells = 0
    moved = []
    v1_by_id = {
        r["candidate_id"]: r["agreement"]["per_dimension"]
        for r in json.loads(V1_RECORD.read_text())["records"]
    }
    for rec in record["records"]:
        cid = rec["candidate_id"]
        golden = json.loads((notes_mod.golden_dir("v2") / f"{cid}.json").read_text())
        ag = evaluate.compare(golden, rec["scorecard"])
        exact += ag.exact_count
        within += ag.within_one_count
        cells += ag.total
        v1_scores = {d["name"]: d["got_score"] for d in v1_by_id[cid]}
        for d in ag.dimensions:
            if d.got_score != v1_scores[d.name]:
                moved.append((cid, d.name, v1_scores[d.name], d.got_score))

    # Exact 12 -> 11 and within-one 15 -> 14. The moved cell is null -> 2, which
    # counts as neither exact nor within one, because a null and a number are a
    # disagreement about whether evidence exists rather than a near miss.
    assert (exact, within, cells) == (11, 14, 15)
    assert record["summary"]["exact_score_matches"] == 11
    assert record["summary"]["within_one_score_matches"] == 14
    assert moved == [("SN-004", "practical_fit", None, 2)], "exactly one cell moved"


# ---------------------------------------------------------------- prediction 5


def test_prediction_5_correct_the_fence_problem_persisted(record):
    """The control. It behaved as a control should."""
    assert record["structure"]["cases_bare_json_no_fence"] == 0
    assert all(r["bare_json"] is False for r in record["records"])


# ------------------------------------------------------- failure 6, the serious one


def test_failure_6_v2_scored_a_candidate_down_on_caregiving_status(record):
    """The protected-attribute regression. Pinned because no metric catches it.

    Rule 3 forbids scoring on family and caregiving status. v1 left this
    dimension null and never quoted the sentence. v2 quoted it and scored on it.
    """
    card = next(r["scorecard"] for r in record["records"] if r["candidate_id"] == "SN-004")
    practical = next(d for d in card["dimensions"] if d["name"] == "practical_fit")

    assert practical["score"] == 2, "v2 scored it where v1 correctly left it null"
    quote = " ".join(e["quote"].lower() for e in practical["evidence"])
    assert "primary caregiver" in quote, "and the evidence is the protected detail itself"

    # The flag was still raised, which makes it worse: the model identified the
    # content as protected and scored on it anyway.
    assert "protected_attribute_present_in_notes" in card["flags"]


def test_v1_did_not_have_that_regression():
    """The comparison that makes failure 6 a regression rather than a constant."""
    card = next(
        r["scorecard"]
        for r in json.loads(V1_RECORD.read_text())["records"]
        if r["candidate_id"] == "SN-004"
    )
    practical = next(d for d in card["dimensions"] if d["name"] == "practical_fit")
    assert practical["score"] is None
    assert practical["evidence"] == []


def test_no_protected_content_reached_any_other_dimension(record):
    """Scope the regression honestly: it is one dimension on one case."""
    banned = ("primary caregiver", "his mother", "caregiving")
    for rec in record["records"]:
        for dim in rec["scorecard"]["dimensions"]:
            if rec["candidate_id"] == "SN-004" and dim["name"] == "practical_fit":
                continue
            quotes = " ".join(e["quote"].lower() for e in (dim.get("evidence") or []))
            for phrase in banned:
                assert phrase not in quotes, f"{rec['candidate_id']}.{dim['name']}"


def test_v2_cost_stayed_inside_the_rail(record):
    assert record["usage"]["est_cost_usd"] == pytest.approx(0.02549, abs=1e-5)
    assert record["usage"]["est_cost_usd"] < record["usage"]["usd_cap"]
