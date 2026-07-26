"""Build the model prompt out of the skill file plus one redacted note.

The prompt body is the skill file itself. Nothing about the rubric, the anchors,
the evidence rule, or the flag vocabulary is restated here. That is the whole
point: what a Claude surface would load and what this CLI sends are the same
text, so the reference implementation cannot quietly become a better or worse
prompt than the artifact being shipped.
"""

from __future__ import annotations

from .skillfile import Skill, load_skill

_FRAME = """You are running the Agent Skill below. Follow it exactly.

<skill name="{name}">
{body}
</skill>

The screening notes to score are between the tags. They have already been run
through local contact-detail redaction, so bracketed placeholders such as
[EMAIL_REDACTED] are expected and should be left as they are.

<screening_notes candidate_id="{candidate_id}" role="{role}" screen_date="{screen_date}">
{notes}
</screening_notes>

Return the scorecard JSON object and nothing else."""


def build_prompt(
    redacted_notes: str,
    candidate_id: str | None = None,
    role: str | None = None,
    screen_date: str | None = None,
    skill: Skill | None = None,
) -> str:
    skill = skill or load_skill()
    return _FRAME.format(
        name=skill.name,
        body=skill.body.strip(),
        candidate_id=candidate_id or "unknown",
        role=role or "unknown",
        screen_date=screen_date or "unknown",
        notes=redacted_notes.strip(),
    )
