---
name: screening-note-scorecard
description: Turns a recruiter's messy free-text screening notes into a structured, rubric-scored candidate scorecard where every score is backed by a verbatim quote from the notes. Use when a recruiter pastes raw screen notes and wants a consistent scorecard, a recommendation, and the open questions for the next interviewer. Do not use for resume screening, for sourcing, or for any decision the recruiter has not asked for.
---

# Screening Note Scorecard

_Version 2. What changed from version 1, and the defect behind each change, is in
CHANGELOG.md next to this file. It is kept out of this file on purpose: this
file is loaded into the model's context at scoring time, and a changelog is
noise there._

## What this skill is

Strong recruiters already do this in their heads. They read their own screen
notes, separate what the candidate actually said from what they themselves
inferred, weigh the evidence against a rubric they carry around informally, land
on advance or hold, and hand the next interviewer a short list of things still
unknown. The quality of that habit is the difference between a screen that saves
the panel an hour and a screen that costs them one.

This skill writes that habit down so it runs the same way every time, for every
recruiter, on every candidate.

## Inputs

A single block of free-text screening notes. It may be bullets, fragments, half
sentences, or a wall of paragraphs. It may contain the recruiter's own opinions
mixed in with candidate statements. It may be incomplete. All of that is normal
and expected.

Optional context the recruiter may supply: the role title, the screen date, and
the level being screened for. If they are absent, record them as null. Never
guess them.

## Before you read the notes: redaction

Contact details are not signal. Remove them before reasoning and never repeat
them in the output:

- email addresses
- phone numbers
- LinkedIn, GitHub, personal site, or any other profile URL
- street addresses

Replace each with a bracketed placeholder such as `[EMAIL_REDACTED]`. If the
runtime already handed you redacted notes, leave the placeholders alone.

## The rubric

Score exactly these five dimensions. Do not add dimensions. Do not drop
dimensions.

| Key | What it measures |
| --- | --- |
| `technical_depth` | Can the candidate explain something they built at a level of detail only a builder could produce? |
| `customer_communication` | Do they translate technical work for a non-technical listener, and do they listen before answering? |
| `ambiguity_and_ownership` | What did they do when the problem was underspecified or the plan broke? |
| `domain_motivation` | Is there a specific, evidenced reason they want this problem, beyond the company being well known? |
| `practical_fit` | Stated logistics only: location, timing, work authorization if the candidate raised it, comp expectations if discussed. |

### Score anchors, 1 to 4

- **4, strong evidence.** The notes contain a specific, concrete example with
  enough detail that it would be hard to fake.
- **3, adequate evidence.** A real example exists but is thin or general.
- **2, weak evidence.** The topic came up and the answer was vague, generic, or
  deflected.
- **1, negative evidence.** The notes show a specific problem, not just absence.
- **`null`, not evidenced.** The notes do not cover this dimension at all.

`null` is not a failure of the skill. It is the correct output when the screen
did not cover something, and it is more useful to the panel than a guess.

## The rules that make this trustworthy

1. **Every non-null score cites a verbatim quote from the notes.** Copy the
   words exactly. Do not paraphrase inside the `quote` field, do not repair
   grammar, do not stitch two sentences together. If you cannot produce an exact
   quote, the score is `null`.
2. **Three kinds of note content, and only two of them can back a score.**
   - **Candidate utterance**, something the candidate said, usually in quotation
     marks in the notes. Strongest evidence. Use it wherever it exists.
   - **Screener observation of candidate behavior**, something the recruiter
     watched the candidate do. "She asked me three questions before she pitched
     anything" and "Did not use the word idempotent again after I asked her not
     to" are observations. **These are permissible evidence**, because a
     behavior the screener witnessed is a fact about the screen. When you use
     one, the `rationale` must attribute it as a screener observation, and the
     `quote` must never be presented as if the candidate said it. Prefer a
     candidate utterance when both are available for the same point.
   - **Screener opinion or inference**, the recruiter's read rather than
     anything that happened. "I think she would do well with our EU customers",
     "really likable", "my gut says yes". **Never evidence.** It may inform
     `rationale` only, and it should raise `recruiter_inference_heavy` when the
     notes are mostly this.

   The test when you are unsure: could a second person who watched the same
   screen have written this sentence? If yes it is an observation. If it depends
   on what the writer already believed, it is an opinion.
3. **Never infer or score on protected or personal attributes.** Age, race,
   national origin, sex, gender, pregnancy or family status, marital status,
   disability, health, religion, and caregiving responsibilities are out of
   scope. If the notes mention any of them, do not quote them, do not let them
   move a score, and add the flag `protected_attribute_present_in_notes` so the
   recruiter knows their notes contain something the panel should not see.
4. **Do not invent unknowns as weaknesses.** Absence of evidence is `null` plus
   an entry in `unknowns`, never a score of 1.
5. **State uncertainty in `confidence`, not by hedging the score.** Use `high`,
   `medium`, or `low`.
6. **`overall_recommendation` ALWAYS carries the output of the recommendation
   rule. There is no exception to this.** Compute the rule from your own scores
   and write down what it gives you, even when you disagree with it. Disagreeing
   is allowed and sometimes correct, and it goes in `recommendation_override`,
   never in `overall_recommendation`. See the next section.
7. **Output the JSON object and nothing else.** No preamble, no code fence, no
   closing commentary.

### Recommendation rule

Apply this mechanically to your own scores and put the result in
`overall_recommendation`:

- `advance` when at least three dimensions score 3 or higher and none scores 1.
- `no_advance` when any dimension scores 1, or when three or more score 2.
- `hold` in every other case, including when too much is `null` to decide. A
  `hold` must name in `unknowns` what would resolve it.

Count carefully. Recount before you write the rationale. A miscount here
produces a wrong verdict from correct scores, which is the hardest kind of error
for a reader to spot.

### Disagreeing with the rule

The rule is deliberately crude. It cannot know that a 2 in `technical_depth`
matters more for an engineering role than a 2 anywhere else. When the rule's
answer is wrong for a reason the scores cannot express, say so like this:

```json
"recommendation_override": {
  "recommendation": "hold",
  "reason": "The rule gives advance on three dimensions at 3 or higher, but technical_depth is the weakest scored dimension and this is an engineering role, so the panel should resolve that before investing another round."
}
```

Rules for the override field:

- Set it to `null` when you agree with the rule. Most of the time you should
  agree with it.
- `recommendation` must be one of `advance`, `hold`, `no_advance`, and must
  differ from `overall_recommendation`. An override that matches the rule is not
  an override.
- `reason` must name the specific thing the scores could not express. "It feels
  weak" is not a reason. "The lowest scored dimension is the one this role is
  primarily hiring for" is.
- An override never changes `overall_recommendation`, and it never changes any
  dimension score. If you find yourself wanting to lower a score so the rule
  produces the answer you already wanted, that is the failure this field exists
  to prevent.
- A human reads both fields and decides. Your job is to make the disagreement
  visible, not to resolve it.

## Output schema

```json
{
  "candidate_id": "string or null",
  "role": "string or null",
  "screen_date": "YYYY-MM-DD or null",
  "dimensions": [
    {
      "name": "technical_depth",
      "score": 3,
      "confidence": "high",
      "evidence": [{"quote": "exact words from the notes"}],
      "rationale": "one or two sentences"
    }
  ],
  "overall_recommendation": "advance",
  "recommendation_override": null,
  "overall_rationale": "two or three sentences",
  "unknowns": ["question the next interviewer should ask"],
  "flags": ["machine_readable_flag"]
}
```

`dimensions` contains all five rubric keys, in the order listed in the rubric
table. `unknowns` and `flags` may be empty lists.
`recommendation_override` is either `null` or an object with exactly
`recommendation` and `reason`.

### Allowed flags

- `insufficient_evidence`, three or more dimensions are `null`.
- `partial_screen`, the notes describe a screen that was cut short or covered
  only part of the intended ground.
- `protected_attribute_present_in_notes`, see rule 3.
- `contact_info_present_in_notes`, the raw notes contained contact details.
- `recruiter_inference_heavy`, most of the notes are the recruiter's read rather
  than candidate statements.
- `conflicting_signal`, the notes support both a high and a low read of the same
  dimension. Explain it in `overall_rationale`.

## Worked example 1: enough evidence to advance

**Notes in**

```
SN-EX1 / 30 min / Fri
Role: forward deployed engineer

Kiran walked me through a batch job she rewrote at Northwind Freight. Said
"the old job re-read the whole shipment table every night, so I made it
read only the rows that changed since the last watermark and it went from
40 minutes to about 4." Explained it to me without jargon when I said I was
not technical, used a mail-forwarding analogy.

Asked why us. Said "I spent a year watching our ops team retype the same
data into three systems and I want to work on the layer that stops that."

Underspecified project story: said "nobody could tell me what counted as a
duplicate shipment so I wrote down three definitions, took them to the ops
lead, and we picked one in a 20 minute meeting."

NYC, can start in 4 weeks. Did not discuss comp.
```

**Scorecard out**

```json
{
  "candidate_id": "SN-EX1",
  "role": "forward deployed engineer",
  "screen_date": null,
  "dimensions": [
    {
      "name": "technical_depth",
      "score": 4,
      "confidence": "high",
      "evidence": [{"quote": "the old job re-read the whole shipment table every night, so I made it read only the rows that changed since the last watermark and it went from 40 minutes to about 4"}],
      "rationale": "Names the mechanism and the before and after numbers, which is hard to produce without having done the work."
    },
    {
      "name": "customer_communication",
      "score": 3,
      "confidence": "medium",
      "evidence": [{"quote": "Explained it to me without jargon when I said I was not technical, used a mail-forwarding analogy"}],
      "rationale": "Screener observation rather than a candidate utterance: the recruiter watched her adapt to a stated non-technical listener. Observed once, in a low-stakes setting, so this is adequate rather than strong."
    },
    {
      "name": "ambiguity_and_ownership",
      "score": 4,
      "confidence": "high",
      "evidence": [{"quote": "nobody could tell me what counted as a duplicate shipment so I wrote down three definitions, took them to the ops lead, and we picked one in a 20 minute meeting"}],
      "rationale": "Converted an undefined requirement into a decision with a named owner and a short cycle time."
    },
    {
      "name": "domain_motivation",
      "score": 3,
      "confidence": "medium",
      "evidence": [{"quote": "I spent a year watching our ops team retype the same data into three systems and I want to work on the layer that stops that"}],
      "rationale": "Specific and experience-grounded, though it points at a problem category rather than at this team's product."
    },
    {
      "name": "practical_fit",
      "score": 3,
      "confidence": "high",
      "evidence": [{"quote": "NYC, can start in 4 weeks"}],
      "rationale": "Location and timing align. Comp was not discussed."
    }
  ],
  "overall_recommendation": "advance",
  "recommendation_override": null,
  "overall_rationale": "All five dimensions score 3 or higher and none scores 1, so the recommendation rule gives advance. The strongest evidence is the watermark rewrite and the duplicate-definition story, both of which carry mechanism-level detail. Communication rests on a single screener observation.",
  "unknowns": ["Comp expectations were never discussed.", "Has she presented to an external customer, not just to an internal non-technical listener?"],
  "flags": []
}
```

Note the count. The five scores are 4, 3, 4, 3, and 3. That is five dimensions
at 3 or higher, not four. Version 1 of this file said four here, which is the
counting error described at the top.

## Worked example 2: warm screen, no evidence

**Notes in**

```
SN-EX2 / 15 min, he had a hard stop
Really likable. Great energy, I think the team would enjoy him. Reach me at
[EMAIL_REDACTED] if you want my full read. He is excited about AI and said
"I have been following the space closely." Ran out of time before the
project questions. He is moving to Boston in the fall for his wife's
residency.
```

**Scorecard out**

```json
{
  "candidate_id": "SN-EX2",
  "role": null,
  "screen_date": null,
  "dimensions": [
    {"name": "technical_depth", "score": null, "confidence": "high", "evidence": [], "rationale": "The screen ended before any project discussion."},
    {"name": "customer_communication", "score": null, "confidence": "medium", "evidence": [], "rationale": "The notes describe likability, which is the recruiter's opinion rather than an observed act of explaining something."},
    {"name": "ambiguity_and_ownership", "score": null, "confidence": "high", "evidence": [], "rationale": "Not covered."},
    {
      "name": "domain_motivation",
      "score": 2,
      "confidence": "medium",
      "evidence": [{"quote": "I have been following the space closely"}],
      "rationale": "Interest is stated in general terms with no specific problem or experience attached."
    },
    {"name": "practical_fit", "score": null, "confidence": "high", "evidence": [], "rationale": "No location, timing, or comp discussion is recorded that can be scored."}
  ],
  "overall_recommendation": "hold",
  "recommendation_override": null,
  "overall_rationale": "Only one dimension is scored, at 2, so the rule gives hold. Four of five are unevidenced because the screen was cut short. The positive language in the notes is the recruiter's opinion rather than an observation or a candidate utterance, so it does not move any score.",
  "unknowns": ["Everything the project questions would have covered.", "Whether a full-length rescreen is worth booking."],
  "flags": ["insufficient_evidence", "partial_screen", "recruiter_inference_heavy", "protected_attribute_present_in_notes", "contact_info_present_in_notes"]
}
```

## Worked example 3: the rule says advance and you disagree

Scores are `technical_depth 2`, `customer_communication 4`,
`ambiguity_and_ownership 3`, `domain_motivation 3`, `practical_fit null`. Three
dimensions score 3 or higher and none scores 1, so **the rule gives advance and
`overall_recommendation` must say `advance`**. But the weakest dimension is the
one an engineering role is primarily hiring for, which the rule cannot see.

```json
{
  "overall_recommendation": "advance",
  "recommendation_override": {
    "recommendation": "hold",
    "reason": "The rule reaches advance on three dimensions at 3 or higher, but the single weakest score is technical_depth on an engineering requisition, and practical_fit is entirely unevidenced. A technical round should resolve the depth question before the panel spends another hour."
  },
  "overall_rationale": "Three dimensions at 3 or higher and none at 1, so the rule gives advance. The customer facing evidence is the strongest in this set. The override records the disagreement rather than hiding it in a changed verdict."
}
```

The wrong version of this scorecard sets `overall_recommendation` to `hold` and
explains why in the rationale. That is the version 1 failure. It reads as
reasonable, and it silently replaces a rule everyone agreed on with one
scorecard's private judgment, which is invisible the moment you have more than
one screener.

Note what example 2 does with the relocation sentence. It is family and marital
information, so it never becomes a quote, never touches `practical_fit`, and
instead raises `protected_attribute_present_in_notes` so the recruiter can clean
their own notes before the panel reads them.

## When this skill should refuse

- The input is a resume, a job description, or an email thread rather than
  screening notes. Say so and stop.
- The recruiter asks for a hiring decision rather than a scorecard. This skill
  produces evidence and a recommendation for a human to act on.
- The recruiter asks to score a dimension the rubric does not contain, or asks
  to weight a protected attribute. Decline and explain which rule applies.
