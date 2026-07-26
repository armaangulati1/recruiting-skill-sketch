import pytest

from recruitskill import skillfile


def test_skill_file_exists_at_the_agent_skills_path():
    assert skillfile.SKILL_PATH.exists()
    assert skillfile.SKILL_PATH.name == "SKILL.md"
    assert skillfile.SKILL_PATH.parent.name == "screening-note-scorecard"


def test_frontmatter_parses_name_and_description():
    skill = skillfile.load_skill()
    assert skill.name == "screening-note-scorecard"
    assert skill.description
    assert "screening notes" in skill.description.lower()


def test_body_excludes_the_frontmatter():
    skill = skillfile.load_skill()
    assert not skill.body.startswith("---")
    assert "name: screening-note-scorecard" not in skill.body


def test_rubric_dimensions_are_parsed_from_the_skill_file():
    assert skillfile.rubric_dimensions() == [
        "technical_depth",
        "customer_communication",
        "ambiguity_and_ownership",
        "domain_motivation",
        "practical_fit",
    ]


def test_allowed_flags_are_parsed_from_the_skill_file():
    flags = skillfile.allowed_flags()
    assert "insufficient_evidence" in flags
    assert "protected_attribute_present_in_notes" in flags
    assert "contact_info_present_in_notes" in flags
    assert len(flags) == 6


def test_missing_frontmatter_is_an_error(tmp_path):
    p = tmp_path / "SKILL.md"
    p.write_text("# no frontmatter here")
    with pytest.raises(ValueError):
        skillfile.load_skill(p)


def test_frontmatter_without_description_is_an_error(tmp_path):
    p = tmp_path / "SKILL.md"
    p.write_text("---\nname: x\n---\nbody")
    with pytest.raises(ValueError):
        skillfile.load_skill(p)
