from recruitskill import notes as notes_mod
from recruitskill.prompt import build_prompt
from recruitskill.skillfile import load_skill, rubric_dimensions


def test_prompt_embeds_the_skill_body_verbatim():
    skill = load_skill()
    p = build_prompt("some notes")
    assert skill.body.strip() in p


def test_prompt_contains_every_rubric_dimension():
    p = build_prompt("some notes")
    for dim in rubric_dimensions():
        assert dim in p


def test_prompt_contains_the_notes_and_the_metadata():
    note = notes_mod.load_note_by_id("SN-001")
    p = build_prompt(
        note.redacted_body,
        candidate_id=note.note_id,
        role=note.meta["role"],
        screen_date=note.meta["screen_date"],
    )
    assert "SN-001" in p
    assert "Forward Deployed Engineer" in p
    assert "2026-07-06" in p
    assert "carrier reference" in p


def test_prompt_never_carries_raw_contact_details():
    note = notes_mod.load_note_by_id("SN-001")
    p = build_prompt(note.redacted_body, candidate_id=note.note_id)
    assert "northwindfreight.example" not in p
    assert "555-0134" not in p
    assert "[EMAIL_REDACTED]" in p


def test_missing_metadata_becomes_unknown_not_a_guess():
    p = build_prompt("notes")
    assert 'candidate_id="unknown"' in p
    assert 'role="unknown"' in p


def test_the_rubric_is_not_duplicated_in_python_source():
    """The skill file must be the only place the rubric text lives.

    If someone pastes the rubric into the prompt builder, the two copies can
    drift and the shipped artifact stops being what the CLI actually runs.
    """
    import inspect

    from recruitskill import prompt as prompt_mod

    src = inspect.getsource(prompt_mod)
    for dim in rubric_dimensions():
        assert dim not in src, f"{dim} is hardcoded in prompt.py"
    assert "Score anchors" not in src
