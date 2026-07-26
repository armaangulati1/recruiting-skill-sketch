# Using the screening scorecard skill

For recruiters. No engineering background needed. Five minutes to read.

## What this is

You already do this. After a screen, you sit with your notes, work out what the
candidate actually showed you, decide whether to move them forward, and write
down what the next interviewer still needs to find out.

This is that habit, written down as a set of instructions Claude follows. You
paste in your notes exactly as you took them, and you get back the same
structured scorecard every time, in the same shape, with a quote from your own
notes sitting under every score.

It does not decide anything. It reads what you wrote and organizes it.

## What you get back

Five things, always in the same order.

**Five scores.** One each for technical depth, communication with customers,
handling ambiguity and taking ownership, motivation for this specific problem,
and practical fit such as location and timing. Each is 1 to 4, or blank.

**A quote for every score.** Copied word for word out of your notes. If it
cannot find a quote, it does not give a score. This is the important part, and
it is the part you should spot check.

**A recommendation.** Advance, hold, or do not advance. It comes from a fixed
rule applied to the five scores, not from a separate opinion.

**A list of unknowns.** The questions the next interviewer should ask. This is
often the most useful section.

**Flags.** Short warnings, such as the screen having been cut short, or your
notes containing a phone number, or your notes containing personal information
that should not go to the panel.

## How to use it

1. Open Claude.
2. Say you want a screening scorecard, and paste your notes.
3. Read the scorecard against your notes. Spend most of that time on the quotes.
4. Edit anything you disagree with. It is your scorecard, not the model's.
5. Paste the result into the ATS.

Your notes do not need cleaning up first. Bullets, fragments, half sentences, and
your own asides are all fine. That is what it was built for.

## What a blank score means

A blank is not a bad score. It means the screen did not cover that ground.

That distinction is the single most useful thing here. A recruiter who did not
get to the project questions and a candidate who could not answer them look
identical in a summary paragraph. They look completely different on this
scorecard. A blank tells the next interviewer where to spend their time. A 1
tells them something went wrong.

If you see a blank where you know you covered the topic, that usually means the
answer never made it into your notes.

## Where it fails

Say these out loud before you rely on it.

**It only knows what you wrote down.** If the best moment in the screen never
made it into your notes, it did not happen as far as the scorecard is concerned.
Nothing here rewards better candidates. It rewards better notes.

**It cannot tell your opinion from what the candidate said.** It tries. It is
told not to use "I think she would be great with customers" as evidence, because
that is your read rather than something the candidate did. It will not always
get that right, particularly in notes that are mostly your impressions.

**It can put a quote under the wrong score.** The quote will be real, because
there is an automatic check that every quote appears word for word in your notes.
Whether that quote actually supports that score is a judgment, and judgment is
where it will be wrong.

**Scores are not comparable across recruiters yet.** Two people using this on the
same candidate may land a point apart. Nobody has measured how far apart, so do
not rank candidates by total score across different screeners.

**It has never been measured against real screening notes.** Everything tested so
far is invented. See EVAL.md.

## When not to trust it

- **Never as the decision.** It produces evidence and a suggestion. A person
  decides.
- **Never on a screen you did not run.** Reading somebody else's notes through
  this gives you a confident summary of a conversation you were not in.
- **Not as a reason to skip reading your own notes.** If the scorecard is the
  only thing that reaches the panel, one bad summary becomes the whole record.
- **Not on notes about protected characteristics.** It is instructed to refuse to
  score age, race, national origin, sex, gender, pregnancy or family status,
  marital status, disability, health, religion, and caregiving, and to flag when
  your notes mention any of them. Treat that flag as a prompt to fix your notes,
  not as proof it handled the issue safely.
- **Not as a record of anything.** Nothing here is an official hiring record. It
  is a working draft you edit and own.

## What to tell a candidate if they ask

That you take structured notes during a screen and use an assistant to organize
them into a consistent format before the panel reads them, that every point is
backed by their own words, and that a person makes every decision. All of that is
true. If it stops being true, stop using this.

## The two minute version for a new user

- Paste raw notes, get a structured scorecard.
- Blank means not covered. It is a good answer.
- Every score has a quote. Check the quotes.
- The recommendation is a rule applied to the scores, not a verdict.
- The unknowns list is the handoff to the next interviewer.
- You edit it. You own it. It never decides.

## Who to ask

This is a demonstration build, not a supported internal tool. It has never been
used on a real candidate. If you want to try it on a live requisition, the first
step is a conversation about what your team already does that the rubric gets
wrong, because the rubric in here is a starting point rather than an answer.
