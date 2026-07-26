# Result records

Three files live here and they mean different things. Do not quote a number
without checking which file it came from.

| File | What it is | Numbers safe to quote |
| --- | --- | --- |
| `eval_2026-07-26.json` | **The v1 live run**, and the recommended version of the skill. `claude-haiku-4-5-20251001`, temperature 0, 3 API calls, 10,794 input and 2,225 output tokens, $0.021919 measured. Real model output. | Yes, as raw counts with the n of 3 fence. Source for every v1 number in EVAL.md. |
| `eval_v2_2026-07-26.json` | **The v2 live run.** Same model, same notes, same harness, `SKILL_v2.md` instead of `SKILL.md`. 3 API calls, 14,595 input and 2,179 output tokens, $0.02549 measured. **Records a regression, not an improvement.** | Yes, as raw counts, but never without the finding attached: v2 failed to fix the rule miss it was built for, used its own override field 0 of 3 times, and scored a candidate down on caregiving status. |
| `eval_2026-07-26_authored-not-run.json` | The earliest record, written before an API key was available. `cases_run: 0`, `api_calls: 0`, `est_cost_usd: 0.0`. | Nothing. It is the record of a state, not a result. |

A fourth set of numbers appears in section 4 of EVAL.md, from a pipeline dry run
against hand-edited stand-in responses in a throwaway cache. Those measure the
harness, not the model, and were never committed here.

## Which version should be used

**v1.** The v2 run is kept because a measured regression is more useful than a
deleted one, and because the predictions written down before it are only worth
anything if the record that falsified three of them stays in the repo.

## Recorded model output is evidence

The scorecards inside both live records are verbatim model output. They are not
edited for style, house conventions, or anything else. If a repo convention ever
appears to be violated inside a result record, the convention yields, not the
record. Editing a stored response to make a check pass would turn evidence into
fiction. `tests/test_committed_record.py` and `tests/test_committed_record_v2.py`
recompute the published numbers from these files, so a silent edit fails the
build.

`results/cache/` is machine-local and gitignored. It is a response cache keyed by
prompt hash, so a re-run with it populated costs nothing and returns identical
output.
