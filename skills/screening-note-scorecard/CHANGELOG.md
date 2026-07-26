# Changelog

Version 1 is `SKILL.md`. Version 2 is `SKILL_v2.md`.

Version 1 is preserved byte for byte because it produced the committed eval
run in `results/eval_2026-07-26.json`, and a test pins its hash. Editing it
would desync the artifact from its own evidence. Every version 2 change below
answers a specific defect found by running version 1 and reading the output.
The diagnoses are in EVAL.md.

## Version 2

1. **Rule 6 is split into two unambiguous halves.** Version 1 forbade deviating
   from the recommendation rule in one sentence and told the model what to do
   when it deviated in the next, which reads as permission. On SN-007 the model
   took that reading, correctly computed that the rule gives `advance`, said so
   in its rationale, and returned `hold`. In version 2 the
   `overall_recommendation` field always carries the rule's output, and any
   disagreement moves into a structured `recommendation_override` field where it
   is visible and countable.
2. **Rule 2 now distinguishes three kinds of note content**, because version 1
   collapsed two of them. A screener's observation of candidate behavior is not
   the same thing as a screener's opinion, and version 1's wording did not say
   which side of the line an observation fell on. In two of three live cases the
   model treated observations as evidence while the hand-authored labels did
   not. Neither was wrong under version 1's text, which is the problem.
3. **A counting error in worked example 1 is corrected.** Its rationale said
   "Four dimensions at 3 or higher" for a scorecard whose five dimensions all
   score 3 or higher. It was the only worked example demonstrating the
   recommendation rule, so it modeled imprecise rule accounting in the same
   breath as teaching the rule.
