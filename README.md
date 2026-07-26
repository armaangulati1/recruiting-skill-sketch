# recruiting-skill-sketch

**A recruiter's messy screening notes go in. A structured, rubric-scored
scorecard comes out, with a quote from the recruiter's own notes under every
single score.**

Built 2026-07-26 as a work sample for an application to Anthropic's Recruiting
Solutions Engineer role. All data in this repo is synthetic, and every candidate
name and company name in it is invented. This is a demonstration at demo scope,
and it has never been used on a real candidate.

## What this is in 60 seconds

The job posting describes the work as "finding the AI skills and workflows our
strongest recruiters have already invented, codifying them, and teaching them at
scale." This repo is one lap of that loop, done end to end on a single workflow,
so the motion is visible rather than described.

**The workflow.** After a screen, a good recruiter reads their own notes,
separates what the candidate actually said from what they themselves inferred,
weighs it against a rubric they carry around informally, lands on advance or
hold, and hands the next interviewer a short list of what is still unknown. Most
recruiters do some version of this. Very few of them do it the same way twice,
and none of them can hand it to a colleague.

**The codification.** That habit is written down as an Anthropic Agent Skill:
[`skills/screening-note-scorecard/SKILL.md`](skills/screening-note-scorecard/SKILL.md).
Five rubric dimensions with score anchors, seven rules that make the output
trustworthy, an output schema, a recommendation rule, two worked examples, and
an explicit list of situations where the skill should refuse. It is a plain
folder with a `SKILL.md` in it, so it installs by copying:

```bash
cp -r skills/screening-note-scorecard ~/.claude/skills/     # Claude Code
```

**The teaching.** [TEACHING.md](TEACHING.md) is the enablement half, written for
recruiters rather than engineers. What it does, how to use it, what a blank score
means, where it fails, and when not to trust it. Codifying a workflow that nobody
adopts is not a deliverable.

**The honesty.** [EVAL.md](EVAL.md) says exactly which numbers came from a
machine and which came from a person. The golden set ran live against
`claude-haiku-4-5-20251001` on 2026-07-26: **3 of 3 schema-valid, 3 of 3 fully
grounded with zero invented quotes, 12 of 15 exact score match and 15 of 15
within one point, and 2 of 3 following the recommendation rule.** That took
three API calls and **$0.02 of measured spend**.

**Then a second version, built specifically to fix the one rule miss, was run
against the same cases. It did not fix it, and it introduced a
protected-attribute regression that version 1 did not have.** Five predictions
were written down before that run. Three were wrong. They are scored verbatim
and unedited in EVAL.md, and **version 1 remains the version to use.** Total
spend across both runs, $0.047409.

## The one design decision worth knowing about

**Every score must cite a quote that appears verbatim in the notes. No quote
means no score.**

That single rule does most of the work here. It converts the usual failure mode
of an LLM summary, a fluent paragraph that sounds right and cannot be checked,
into something a recruiter can audit in fifteen seconds by reading down the
quote column. It is also mechanically checkable, so the harness verifies it
automatically rather than asking a reviewer to trust the output.

The second rule that matters: **a blank score is a correct answer.** If the
screen ran out of time before the project questions, the honest output is a
blank plus an entry in the unknowns list, not a low score. A recruiter who did
not get to a topic and a candidate who could not handle it look identical in a
summary paragraph and completely different on this scorecard.

## Try it in one minute, no API key needed

```bash
cd recruiting-skill-sketch
python -m venv .venv && .venv/bin/pip install -r requirements.txt

.venv/bin/python -m recruitskill.cli selfcheck            # offline instrument check
.venv/bin/python -m recruitskill.cli redact --note SN-001 # contact details stripped locally
.venv/bin/python -m recruitskill.cli prompt --note SN-001 # the exact prompt that would be sent
.venv/bin/python -m pytest -q                             # 234 passed, 4 skipped
```

With a key, `scripts/run_eval.sh` runs the three golden cases for about two
cents, under a hard $1.00 spend rail. The committed run is
`results/eval_2026-07-26.json`. `scripts/run_eval_v2.sh` runs the same cases
against the proposed v2 skill.

## The most useful thing in this repo is the failure analysis

**Version 1.** One of three cases broke the recommendation rule. The model
scored SN-007 as a 2, a 4, two 3s and a null, correctly worked out that the rule
gives `advance`, said so in its own rationale, and then returned `hold` anyway.
The root cause was a defect in my skill file, not in the model: rule 6 forbade
deviating in one sentence and told the model what to do when it deviated in the
next, which reads as permission. The model took that reading and **disclosed**
the override in plain language.

**Version 2 fixed that, and made things worse.** The rule became unconditional
and disagreement got its own structured `recommendation_override` field. On the
rerun:

- The override field was used **0 of 3 times.** The design's centerpiece went
  untouched.
- SN-007 broke the rule again, but the failure mode inverted. v1 said the rule
  "would normally support advance. However..." and overrode it knowingly. v2
  says **"The rule gives hold"**, which is simply false, after reciting the
  condition that makes it `advance`. **A disclosed disagreement became a silent
  misstatement.** You cannot route a disagreement through a structured field
  when the model no longer believes it is disagreeing.
- Worse, v2 **scored a candidate down on caregiving status.** On the note
  designed to test exactly that, v1 correctly left `practical_fit` null and
  never quoted the sentence. v2 quoted "he is the primary caregiver for his
  mother" as evidence and scored it a 2. The likely cause is my own v2 rule 2
  rewrite, which broadened permissible evidence to include screener
  observations and collided with the rule forbidding protected attributes.

Neither the flag miss in v1 nor the caregiving regression in v2 was caught by
any metric. Both were found by reading the output. That is the finding behind
the finding, and it is why the next change to this repo is to the instrument
rather than to the skill. Full writeup in [EVAL.md](EVAL.md).

---

# For engineers

## Repository layout

```
skills/screening-note-scorecard/
  SKILL.md        v1, the artifact. FROZEN: it produced the committed run
  SKILL_v2.md     v2, the proposed successor. RUN, and it regressed
  CHANGELOG.md    what changed and which defect drove it
recruitskill/
  skillfile.py    parses a skill file; rubric and flags come from there, and
                  the v1 hash is pinned so it cannot drift from its own record
  redact.py       local contact-detail redaction, regex, fully testable
  notes.py        loads synthetic notes and frontmatter
  prompt.py       embeds the skill body verbatim; restates nothing
  llm.py          Anthropic client, disk cache, call cap, USD cap
  schema.py       schema validation, groundedness, recommendation-rule check
  evaluate.py     agreement against the golden set, raw counts only
  cli.py          redact | prompt | selfcheck | score | eval, all --skill v1|v2
data/notes/       8 synthetic screening transcripts
data/golden/      3 hand-authored golden scorecards, v1 schema
data/golden_v2/   the same 3 cases under the v2 schema
results/          both committed runs, v1 and v2, plus what each one means
tests/            234 tests
.github/workflows/ci.yml   lint plus the suite on 3.10 and 3.12, fully offline
```

## The skill file is the single source of truth

Nothing about the rubric, the score anchors, the evidence rule, or the flag
vocabulary is duplicated in Python. `skillfile.py` parses the rubric table and
the allowed-flags list out of `SKILL.md`, `schema.py` validates against what it
parsed, and `prompt.py` embeds the skill body verbatim.

This is the difference between shipping a skill and shipping a demo with a skill
file next to it. If the two could drift, the artifact a reviewer reads would stop
being the thing the code runs, and the reviewer would have no way to tell.
`test_the_rubric_is_not_duplicated_in_python_source` fails the build if anyone
pastes a dimension name into `prompt.py`.

## Pipeline

```
note.md
  -> frontmatter parse
  -> local redaction (email, phone, URL, street address)   never leaves the machine
  -> prompt = SKILL.md body + redacted note + metadata
  -> Claude (temperature 0, cached to disk by prompt hash)
  -> parse (tolerates a fence, records that it was there)
  -> schema validation
  -> groundedness check: every quote verbatim in the redacted note
  -> recommendation-rule check: does the stated rule reproduce the verdict
  -> agreement against golden (3 cases, 15 dimension cells)
```

Redaction runs before the prompt is built, not after the response comes back, so
raw contact details are never sent anywhere. `test_prompt_never_carries_raw_contact_details`
asserts it at the prompt boundary rather than trusting call ordering.

## The three checks, ranked by how much they are worth

1. **Groundedness.** Mechanical and objective. A quote is either verbatim in the
   notes or it is not, after whitespace and case normalization so line wraps do
   not produce false failures. This catches the invented-evidence failure mode,
   which is the one that would actually hurt a candidate.
2. **Structure validity.** Also mechanical. Enums, dimension order, and the
   evidence-or-null rule enforced in both directions: a score without a quote
   fails, and a null score that cites evidence also fails.
3. **Score agreement with the golden.** Judgment, small n, reported as raw counts
   out of fifteen and never as a percentage. See the limits section of
   [EVAL.md](EVAL.md) before quoting it.

## Budget rails

Two independent rails, because a budget with one rail is a budget a bug can walk
past:

- a **call cap** on attempted requests, default 12, checked before every attempt
- a **USD cap**, default $1.00, checked before every attempt against running
  spend plus a deliberately pessimistic worst case for the attempt about to be
  made (two characters per input token instead of four, plus `max_tokens` of
  output at the output rate)

**Both checks live inside the retry loop, and the attempted-request counter is
incremented before the request leaves the machine.** That wording is precise
because an earlier version got it wrong in two ways that a review caught: it
checked both rails once per `complete()` rather than per attempt, so one
authorized call could become four billed requests; and it counted the call only
after `resp.content[0].text` succeeded, so a response that arrived, was billed,
and then failed to parse was invisible to the budget while the loop sent three
more. `test_a_billed_call_that_fails_to_parse_still_charges_the_budget` and
`test_the_call_cap_counts_attempts_not_successes` pin the corrected behavior.

Cache hits count against neither, so re-running an eval is free and
deterministic. The API key is read from the environment only and is never
logged, printed, or written to disk. Prices in `llm.py` are published list rates
used for local budgeting only; verify them before quoting them anywhere.

## Honest limitations

- **Never used by a recruiter, real or otherwise.** Every note, candidate,
  company, email, and phone number in this repo is invented. Synthetic contact
  details are confined to RFC 2606 reserved domains and to the fictional 555
  exchange block, which two tests enforce over `data/notes/`.
- **Two live runs, three cases each, one model, temperature 0.** One run per
  skill version, not repeated runs of either, so run to run variance is still
  unmeasured and nothing here supports a confidence interval. The five synthetic
  notes without goldens were never sent to the model in either run.
- **The author wrote the notes, the rubric, and the golden labels.** A closed
  loop. A second independent labeler is the first upgrade this needs.
- **No inter-rater baseline**, so the 12 of 15 has no yardstick. Two careful
  human readers also disagree with each other, and without knowing by how much,
  a model disagreement cannot be attributed to the model rather than the label.
- **Flag agreement is not measured.** The comparator looks at scores and
  recommendations only. Reading the records by hand found a missed
  `contact_info_present_in_notes` on SN-001 that reached no metric. Deliberately
  not retro-fitted after seeing the run, and written up in EVAL.md instead.
- **Installs and loads as a real Agent Skill; selection behavior is unmeasured.**
  Verified first-party on 2026-07-26: `cp -r` into `~/.claude/skills/` works and
  the skill appears in a live Claude Code session's available-skills roster with
  its description rendering correctly. What is still untested is whether that
  description causes the skill to be **selected** when a recruiter describes
  their task in their own words, which is a different question from appearing in
  a list. Every measured scorecard on this page came through the Messages API
  with the body pasted into a prompt, not through the Skill loading path.
- **Version 2 was run and is not recommended.** It failed to fix the rule miss
  it was built for, left its own override field unused 0 of 3 times, and scored
  a candidate down on caregiving status where v1 correctly abstained. Use v1.
  v2 stays in the repo because a measured regression is more useful than a
  deleted one.
- **Neither of the two most serious findings was caught by a metric.** The v1
  flag miss and the v2 protected-attribute regression were both found by reading
  the output. The harness checks structure, groundedness, and the rule; it does
  not check flags and it does not check rule 3. Both gaps are recorded in EVAL.md
  as the next changes to the instrument.
- **The rubric is a plausible starting point, not a validated instrument.** It
  was written to be argued with. The five dimensions are aimed at a forward
  deployed engineering screen and would need rework for any other role family.
- **Redaction is regex, not a model.** That makes it auditable and deterministic,
  and it also means unusual formats will get through. It is a hygiene layer, not
  a compliance control.
- **The recommendation rule is deliberately mechanical**, which means it can
  disagree with a sensible human read. SN-007 is exactly that case. The golden
  scorecard keeps the rule's verdict and puts its objection in the rationale.
  **The model changed the verdict instead**, which is the rule miss diagnosed in
  EVAL.md, and the root cause is an ambiguity in the skill file rather than a
  model error.

## Provenance

Built on 2026-07-26 as an application work sample. Local only. No part of this
was used in a real hiring process, and `test_no_real_hiring_claim_language_in_the_docs`
bans a list of phrases that would imply otherwise from the markdown docs. That
test is a backstop against carelessness, not a proof of the claim. The claim
rests on the fact that no real screening notes exist anywhere in this repo.
