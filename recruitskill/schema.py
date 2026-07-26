"""Validate a scorecard against the schema and the evidence rules in SKILL.md.

Three separate checks, kept separate on purpose:

1. validate_scorecard   shape, types, enums, and the evidence-or-null rule.
2. check_groundedness   every cited quote appears verbatim in the redacted notes.
3. check_recommendation_rule   the advance / hold / no_advance rule was applied.

Only the first is a hard schema failure. The other two are the interesting ones,
because they catch a model that produced valid JSON and still invented its
evidence or overrode the stated rule.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .skillfile import (
    CONFIDENCES,
    RECOMMENDATIONS,
    Skill,
    allowed_flags,
    load_skill,
    rubric_dimensions,
    supports_override,
)

TOP_LEVEL_KEYS = (
    "candidate_id",
    "role",
    "screen_date",
    "dimensions",
    "overall_recommendation",
    "overall_rationale",
    "unknowns",
    "flags",
)

# Added in skill version 2. Optional and only permitted when the loaded skill
# defines it, so a v1 scorecard carrying one is still a schema error.
OVERRIDE_KEY = "recommendation_override"

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_scorecard(text: str) -> dict:
    """Parse model output into a dict, tolerating a fenced code block.

    Tolerating the fence is a deliberate call. The skill tells the model not to
    emit one, and the eval records fence use as a violation, but a fence is a
    formatting slip rather than a content failure and the harness should be able
    to score what is inside it.
    """
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```[a-zA-Z]*\n", "", stripped)
        stripped = re.sub(r"\n```\s*$", "", stripped)
    return json.loads(stripped)


def emitted_bare_json(text: str) -> bool:
    """True if the raw output was a bare JSON object with no wrapper prose."""
    return text.strip().startswith("{") and text.strip().endswith("}")


def validate_scorecard(obj: Any, skill: Skill | None = None) -> list[str]:
    """Return a list of human-readable schema errors. Empty list means valid.

    The skill argument decides which schema version applies. It defaults to the
    installed v1 skill so existing callers are unaffected.
    """
    skill = skill or load_skill()
    errors: list[str] = []
    dims_expected = rubric_dimensions(skill)
    flags_allowed = allowed_flags(skill)
    override_allowed = supports_override(skill)
    known_keys = TOP_LEVEL_KEYS + ((OVERRIDE_KEY,) if override_allowed else ())

    if not isinstance(obj, dict):
        return ["top level value is not a JSON object"]

    missing = [k for k in TOP_LEVEL_KEYS if k not in obj]
    if missing:
        errors.append(f"missing top level keys: {', '.join(missing)}")
    extra = [k for k in obj if k not in known_keys]
    if extra:
        errors.append(f"unexpected top level keys: {', '.join(sorted(extra))}")

    if override_allowed:
        errors.extend(_validate_override(obj))

    for key in ("candidate_id", "role"):
        val = obj.get(key)
        if val is not None and not isinstance(val, str):
            errors.append(f"{key} must be a string or null")

    date = obj.get("screen_date")
    if date is not None and not (isinstance(date, str) and _DATE_RE.match(date)):
        errors.append("screen_date must be null or YYYY-MM-DD")

    dims = obj.get("dimensions")
    if not isinstance(dims, list):
        errors.append("dimensions must be a list")
    else:
        names = [d.get("name") if isinstance(d, dict) else None for d in dims]
        if names != dims_expected:
            errors.append(
                "dimensions must be exactly "
                f"{dims_expected} in that order, got {names}"
            )
        for i, dim in enumerate(dims):
            errors.extend(_validate_dimension(dim, i))

    rec = obj.get("overall_recommendation")
    if rec not in RECOMMENDATIONS:
        errors.append(
            f"overall_recommendation must be one of {list(RECOMMENDATIONS)}, got {rec!r}"
        )

    rationale = obj.get("overall_rationale")
    if not isinstance(rationale, str) or not rationale.strip():
        errors.append("overall_rationale must be a non-empty string")

    unknowns = obj.get("unknowns")
    if not isinstance(unknowns, list) or any(not isinstance(u, str) for u in unknowns):
        errors.append("unknowns must be a list of strings")

    flags = obj.get("flags")
    if not isinstance(flags, list) or any(not isinstance(f, str) for f in flags):
        errors.append("flags must be a list of strings")
    else:
        bad = sorted(set(flags) - flags_allowed)
        if bad:
            errors.append(f"unknown flags: {', '.join(bad)}")
        if len(set(flags)) != len(flags):
            errors.append("flags contains duplicates")

    return errors


def _validate_override(obj: dict) -> list[str]:
    """Validate the v2 recommendation_override field."""
    if OVERRIDE_KEY not in obj:
        return [f"missing top level key: {OVERRIDE_KEY} (use null when you agree with the rule)"]
    override = obj[OVERRIDE_KEY]
    if override is None:
        return []
    if not isinstance(override, dict):
        return [f"{OVERRIDE_KEY} must be null or an object"]

    errors: list[str] = []
    if set(override) != {"recommendation", "reason"}:
        errors.append(
            f"{OVERRIDE_KEY} must have exactly 'recommendation' and 'reason', "
            f"got {sorted(override)}"
        )
    rec = override.get("recommendation")
    if rec not in RECOMMENDATIONS:
        errors.append(f"{OVERRIDE_KEY}.recommendation must be one of {list(RECOMMENDATIONS)}")
    elif rec == obj.get("overall_recommendation"):
        errors.append(
            f"{OVERRIDE_KEY}.recommendation matches overall_recommendation, "
            "which is not an override. Use null to agree with the rule."
        )
    reason = override.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        errors.append(f"{OVERRIDE_KEY}.reason must be a non-empty string")
    return errors


def _validate_dimension(dim: Any, index: int) -> list[str]:
    where = f"dimensions[{index}]"
    if not isinstance(dim, dict):
        return [f"{where} is not an object"]

    errors: list[str] = []
    expected_keys = {"name", "score", "confidence", "evidence", "rationale"}
    missing = expected_keys - set(dim)
    if missing:
        errors.append(f"{where} missing keys: {', '.join(sorted(missing))}")
    extra = set(dim) - expected_keys
    if extra:
        errors.append(f"{where} unexpected keys: {', '.join(sorted(extra))}")

    score = dim.get("score")
    score_ok = score is None or (
        isinstance(score, int) and not isinstance(score, bool) and 1 <= score <= 4
    )
    if not score_ok:
        errors.append(f"{where}.score must be an integer 1 to 4, or null, got {score!r}")

    if dim.get("confidence") not in CONFIDENCES:
        errors.append(
            f"{where}.confidence must be one of {list(CONFIDENCES)}, got {dim.get('confidence')!r}"
        )

    evidence = dim.get("evidence")
    if not isinstance(evidence, list):
        errors.append(f"{where}.evidence must be a list")
        evidence = []
    else:
        for j, ev in enumerate(evidence):
            if not isinstance(ev, dict) or set(ev) != {"quote"}:
                errors.append(f"{where}.evidence[{j}] must be an object with only a 'quote' key")
            elif not isinstance(ev.get("quote"), str) or not ev["quote"].strip():
                errors.append(f"{where}.evidence[{j}].quote must be a non-empty string")

    if score_ok:
        if score is not None and not evidence:
            errors.append(f"{where} has a score of {score} with no evidence quote")
        if score is None and evidence:
            errors.append(f"{where} has a null score but cites evidence")

    rationale = dim.get("rationale")
    if not isinstance(rationale, str) or not rationale.strip():
        errors.append(f"{where}.rationale must be a non-empty string")

    return errors


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def check_groundedness(obj: dict, source_notes: str) -> list[str]:
    """Return one error per cited quote that is not verbatim in the notes."""
    haystack = _normalize(source_notes)
    errors: list[str] = []
    for dim in obj.get("dimensions", []):
        if not isinstance(dim, dict):
            continue
        for ev in dim.get("evidence", []) or []:
            if not isinstance(ev, dict):
                continue
            quote = ev.get("quote")
            if not isinstance(quote, str):
                continue
            if _normalize(quote) not in haystack:
                errors.append(
                    f"{dim.get('name')}: quote not found verbatim in notes: {quote[:80]!r}"
                )
    return errors


def check_groundedness_of_record(record: dict, source_notes: str) -> list[str]:
    """Groundedness for a stored eval record, so results can be re-derived."""
    return check_groundedness(record.get("scorecard") or {}, source_notes)


def expected_recommendation(obj: dict) -> str:
    """Apply the recommendation rule from SKILL.md to the scored dimensions."""
    scores = [
        d.get("score")
        for d in obj.get("dimensions", [])
        if isinstance(d, dict) and isinstance(d.get("score"), int)
    ]
    if any(s == 1 for s in scores):
        return "no_advance"
    if sum(1 for s in scores if s == 2) >= 3:
        return "no_advance"
    if sum(1 for s in scores if s >= 3) >= 3:
        return "advance"
    return "hold"


def check_recommendation_rule(obj: dict) -> list[str]:
    """Return an error if the recommendation does not follow the stated rule."""
    want = expected_recommendation(obj)
    got = obj.get("overall_recommendation")
    if got != want:
        return [f"recommendation rule gives {want!r} but the scorecard says {got!r}"]
    return []
