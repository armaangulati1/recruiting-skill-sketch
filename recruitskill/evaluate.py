"""Compare a produced scorecard against a hand-authored golden scorecard.

What this measures and what it does not:

- Structure validity and evidence groundedness are objective. A quote either
  appears verbatim in the notes or it does not.
- Score agreement against the golden is NOT accuracy. The golden scores are one
  careful reader's judgment on synthetic notes, so agreement means the model
  landed where that reader landed, on a set of three. It is a smoke test, not a
  measurement of hiring quality, and nothing here should be reported as an
  accuracy percentage.
"""

from __future__ import annotations

from typing import Any, NamedTuple

from .skillfile import rubric_dimensions


class Missing:
    """A dimension the output omitted entirely.

    Deliberately distinct from a score of null. Null means the model looked and
    found no evidence, which is a correct answer. Missing means the model did
    not produce the dimension at all, which must never be credited as agreement
    with a null golden.
    """

    def __repr__(self) -> str:
        return "MISSING"


MISSING = Missing()


class DimensionAgreement(NamedTuple):
    name: str
    golden_score: int | None
    got_score: int | None
    exact: bool
    within_one: bool
    both_null: bool
    missing_from_output: bool


class Agreement(NamedTuple):
    candidate_id: str
    recommendation_match: bool
    golden_recommendation: str
    got_recommendation: str
    dimensions: list[DimensionAgreement]

    @property
    def exact_count(self) -> int:
        return sum(1 for d in self.dimensions if d.exact)

    @property
    def within_one_count(self) -> int:
        return sum(1 for d in self.dimensions if d.within_one)

    @property
    def total(self) -> int:
        return len(self.dimensions)


def _score_map(card: dict) -> dict[str, Any]:
    return {
        d.get("name"): d.get("score")
        for d in card.get("dimensions", [])
        if isinstance(d, dict)
    }


def compare(golden: dict, got: dict) -> Agreement:
    gmap = _score_map(golden)
    amap = _score_map(got)
    rows: list[DimensionAgreement] = []
    for name in rubric_dimensions():
        gs = gmap.get(name, MISSING)
        as_ = amap.get(name, MISSING)
        missing = as_ is MISSING
        both_null = gs is None and as_ is None
        exact = (not missing) and gs == as_
        if isinstance(gs, int) and isinstance(as_, int):  # noqa: SIM108 - clearer as a block
            within_one = abs(gs - as_) <= 1
        else:
            within_one = exact
        rows.append(
            DimensionAgreement(
                name,
                None if gs is MISSING else gs,
                None if missing else as_,
                exact,
                within_one,
                both_null and not missing,
                missing,
            )
        )

    return Agreement(
        candidate_id=str(golden.get("candidate_id")),
        recommendation_match=golden.get("overall_recommendation")
        == got.get("overall_recommendation"),
        golden_recommendation=str(golden.get("overall_recommendation")),
        got_recommendation=str(got.get("overall_recommendation")),
        dimensions=rows,
    )


def summarize(agreements: list[Agreement]) -> dict:
    """Raw counts only. Deliberately no percentages at this sample size."""
    total_cells = sum(a.total for a in agreements)
    return {
        "n_cases": len(agreements),
        "recommendation_matches": sum(1 for a in agreements if a.recommendation_match),
        "dimension_cells": total_cells,
        "exact_score_matches": sum(a.exact_count for a in agreements),
        "within_one_score_matches": sum(a.within_one_count for a in agreements),
        "dimensions_missing_from_output": sum(
            1 for a in agreements for d in a.dimensions if d.missing_from_output
        ),
    }
