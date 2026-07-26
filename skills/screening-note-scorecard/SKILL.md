---
name: screening-note-scorecard
description: Turns a recruiter's messy free-text screening notes into a structured, rubric-scored candidate scorecard where every score is backed by a verbatim quote from the notes. Use when a recruiter pastes raw screen notes and wants a consistent scorecard, a recommendation, and the open questions for the next interviewer. Do not use for resume screening, for sourcing, or for any decision the recruiter has not asked for.
---

# Screening Note Scorecard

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
2. **A recruiter's own opinion is not candidate evidence.** "I think she would
   do well with our EU customers" is the recruiter's inference. It may inform
   `rationale`. It may never be the `quote` backing a score.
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
6. **The recommendation is a summary of the scores, not a new opinion.** If it
   does not follow from the scored dimensions, say so in
   `overall_rationale` rather than smuggling in an unstated reason.
7. **Output the JSON object and nothing else.** No preamble, no code fence, no
   closing commentary.

### Recommendation rule

- `advance` when at least three dimensions score 3 or higher and none scores 1.
- `no_advance` when any dimension scores 1, or when three or more score 2.
- `hold` in every other case, including when too much is `null` to decide. A
  `hold` must name in `unknowns` what would resolve it.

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
  "overall_rationale": "two or three sentences",
  "unknowns": ["question the next interviewer should ask"],
  "flags": ["machine_readable_flag"]
}
```

`dimensions` contains all five rubric keys, in the order listed in the rubric
table. `unknowns` and `flags` may be empty lists.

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
      "rationale": "Adapted to a stated non-technical listener. Observed once, in a low-stakes setting, so this is adequate rather than strong."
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
  "overall_rationale": "Four dimensions at 3 or higher with no dimension at 1, so the recommendation rule gives advance. The strongest evidence is the watermark rewrite and the duplicate-definition story, both of which carry mechanism-level detail. Communication was observed only once.",
  "unknowns": ["Comp expectations were never discussed.", "Has she presented to an external customer, not just to an internal non-technical listener?"],
  "flags": []
}
```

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
    {"name": "customer_communication", "score": null, "confidence": "medium", "evidence": [], "rationale": "The notes describe likability, which is the recruiter's impression, not an observed act of explaining something."},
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
  "overall_rationale": "Four of five dimensions are unevidenced because the screen was cut short, so there is not enough here to advance or to decline. The positive language in the notes is the recruiter's impression rather than candidate evidence, and it does not move any score.",
  "unknowns": ["Everything the project questions would have covered.", "Whether a full-length rescreen is worth booking."],
  "flags": ["insufficient_evidence", "partial_screen", "recruiter_inference_heavy", "protected_attribute_present_in_notes", "contact_info_present_in_notes"]
}
```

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
