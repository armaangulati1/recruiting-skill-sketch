"""Version 2 of the skill: the override field, and the defects it fixes."""

import copy
import json

import pytest

from recruitskill import notes as notes_mod, schema
from recruitskill.skillfile import (
    allowed_flags,
    load_skill,
    rubric_dimensions,
    skill_path,
    supports_override,
)

V1 = load_skill("v1")
V2 = load_skill("v2")


def flat(text: str) -> str:
    """Collapse line wraps so assertions are not hostage to reflow."""
    import re

    return re.sub(r"\s+", " ", text)


def test_both_versions_load_and_are_different_files():
    assert skill_path("v1").name == "SKILL.md"
    assert skill_path("v2").name == "SKILL_v2.md"
    assert V1.body != V2.body


def test_unknown_version_is_rejected():
    with pytest.raises(ValueError):
        skill_path("v3")


def test_only_v2_supports_the_override_field():
    assert not supports_override(V1)
    assert supports_override(V2)


def test_the_rubric_and_flags_are_unchanged_between_versions():
    """v2 changes the rules, not the measuring scale.

    If the rubric moved too, the two runs would not be comparable and the whole
    point of freezing v1 would be lost.
    """
    assert rubric_dimensions(V1) == rubric_dimensions(V2)
    assert allowed_flags(V1) == allowed_flags(V2)


def test_v2_fixes_the_worked_example_counting_error():
    defect = "Four dimensions at 3 or higher"
    assert defect in flat(V1.body), "v1 is frozen with the defect"
    assert defect not in flat(V2.body)
    assert "All five dimensions score 3 or higher" in flat(V2.body)


def test_the_changelog_is_not_inside_the_skill_body():
    """A changelog is noise in a prompt, and it would reintroduce the defect text.

    SKILL_v2.md is loaded into the model's context at scoring time. Version
    history belongs next to it, not in it.
    """
    from recruitskill.skillfile import SKILL_DIR

    changelog = (SKILL_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "Four dimensions at 3 or higher" in changelog, "the defect is documented"
    assert "Four dimensions at 3 or higher" not in flat(V2.body), "but never in the prompt"
    assert "CHANGELOG.md" in V2.body, "the skill points at it"


def test_v2_states_the_rule_is_unconditional():
    assert "ALWAYS carries the output of the recommendation rule" in flat(V2.body)
    assert "There is no exception to this" in flat(V2.body)


def test_v2_classifies_screener_observations_explicitly():
    """Finding 5: v1 never said which side of the line an observation fell on."""
    assert "Screener observation of candidate behavior" in flat(V2.body)
    assert "These are permissible evidence" in flat(V2.body)
    assert "Screener opinion or inference" in flat(V2.body)
    assert "Never evidence" in flat(V2.body)


def _v2_golden(cid):
    return json.loads((notes_mod.golden_dir("v2") / f"{cid}.json").read_text())


V2_IDS = notes_mod.golden_ids(notes_mod.golden_dir("v2"))


def test_the_two_golden_sets_cover_the_same_cases():
    assert notes_mod.golden_ids(notes_mod.golden_dir("v1")) == V2_IDS


@pytest.mark.parametrize("cid", V2_IDS)
def test_every_v2_golden_validates_under_v2(cid):
    assert schema.validate_scorecard(_v2_golden(cid), V2) == []


@pytest.mark.parametrize("cid", V2_IDS)
def test_every_v2_golden_is_grounded(cid):
    note = notes_mod.load_note_by_id(cid)
    assert schema.check_groundedness(_v2_golden(cid), note.redacted_body) == []


@pytest.mark.parametrize("cid", V2_IDS)
def test_every_v2_golden_obeys_the_rule_unconditionally(cid):
    """Under v2 this must hold even where the labeler disagrees with the rule."""
    assert schema.check_recommendation_rule(_v2_golden(cid)) == []


def test_a_v2_scorecard_is_invalid_under_v1():
    """The override key does not exist in v1, so v1 must reject it."""
    errors = schema.validate_scorecard(_v2_golden("SN-001"), V1)
    assert any("recommendation_override" in e for e in errors)


def test_a_v1_scorecard_is_invalid_under_v2():
    """v2 requires the field, with null meaning agreement."""
    v1_golden = json.loads((notes_mod.golden_dir("v1") / "SN-001.json").read_text())
    errors = schema.validate_scorecard(v1_golden, V2)
    assert any("recommendation_override" in e for e in errors)


def test_sn_007_is_the_case_that_uses_the_override():
    """The v1 failure, re-expressed the way v2 intends."""
    card = _v2_golden("SN-007")
    assert card["overall_recommendation"] == "advance", "the rule's answer, unchanged"
    assert card["recommendation_override"]["recommendation"] == "hold"
    assert "technical_depth" in card["recommendation_override"]["reason"]
    assert schema.check_recommendation_rule(card) == []


def test_the_other_two_cases_agree_with_the_rule():
    for cid in ("SN-001", "SN-004"):
        assert _v2_golden(cid)["recommendation_override"] is None


def test_an_override_matching_the_rule_is_rejected():
    card = copy.deepcopy(_v2_golden("SN-001"))
    card["recommendation_override"] = {
        "recommendation": card["overall_recommendation"],
        "reason": "I agree with the rule.",
    }
    errors = schema.validate_scorecard(card, V2)
    assert any("not an override" in e for e in errors)


def test_an_override_without_a_reason_is_rejected():
    card = copy.deepcopy(_v2_golden("SN-001"))
    card["recommendation_override"] = {"recommendation": "hold", "reason": "  "}
    assert any("reason" in e for e in schema.validate_scorecard(card, V2))


def test_an_override_with_a_bad_verdict_is_rejected():
    card = copy.deepcopy(_v2_golden("SN-001"))
    card["recommendation_override"] = {"recommendation": "maybe", "reason": "because"}
    assert any("recommendation must be one of" in e for e in schema.validate_scorecard(card, V2))


def test_an_override_with_extra_keys_is_rejected():
    card = copy.deepcopy(_v2_golden("SN-007"))
    card["recommendation_override"]["confidence"] = "high"
    assert any("exactly" in e for e in schema.validate_scorecard(card, V2))


def test_the_v2_prompt_carries_the_v2_body():
    from recruitskill.prompt import build_prompt

    p = build_prompt("notes", skill=V2)
    assert "recommendation_override" in p
    assert "Four dimensions at 3 or higher" not in flat(p)
