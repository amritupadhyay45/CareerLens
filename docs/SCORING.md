# How the ATS-style match score is calculated

CareerLens computes the score itself, with fixed rules, from the resume text and the
pasted job description. No language model produces or adjusts the number; Gemini is
only used afterwards to explain the result.

**It is not the score of any real applicant tracking system.** Systems such as Workday
or Greenhouse parse differently and do not publish how they rank. The weights below are
hand-chosen heuristics, not values fitted to hiring outcomes. Use the score to see where
a resume is weak for a posting, not to predict whether you will be shortlisted.

## Formula

```
score = 30 * keywords + 25 * skills + 20 * experience + 10 * education
        + 10 * structure + 5 * semantic
```

Each component is a number from 0 to 1 produced by the rule in the next section.

| Component | Weight | What it measures |
| --- | --- | --- |
| Required keywords | 30 | Share of the posting's **required** terms found in the resume |
| Skills | 25 | Share of the posting's skills found, nice-to-haves at half weight |
| Experience relevance | 20 | Years of experience and evidence that required skills were used |
| Education relevance | 10 | Degree level and field of study against what the posting asks |
| Resume structure | 10 | The resume quality checklist (formatting and sections, not job fit) |
| Semantic similarity | 5 | Embedding similarity between the posting and the resume |

## Component rules

**Required keywords (30).** Terms are the posting's required skills from the curated skill
list plus its most frequent other nouns (lemmatised, so "microservice" matches
"microservices"). Filler words such as "team" or "experience", place names, and anything
on a "nice to have" line are excluded. Value = terms found / terms asked for. Fewer than
three distinctive terms means it cannot be measured.

**Skills (25).** Every skill from the curated list that the posting mentions. Required
skills weigh 1, skills that appear only on "nice to have" lines weigh 0.5. A skill the
resume lacks but is semantically close to one it has (similarity at least 0.60) earns half
credit. Value = credit earned / total weight. No known skills means it cannot be measured.

**Experience relevance (20).** The mean of whichever parts can be measured:

- *Years*: years of dated work experience in the resume / years the posting asks for,
  capped at 1. Only measured when the posting states a minimum and the resume has dated
  roles. Year-only dates count as whole calendar years.
- *Applied skills*: share of the required skills that appear in the Experience or
  Projects text, not only in a skills list.

**Education relevance (10).** Only measured when the posting states a degree level or field.

- *Level*: 1 if your highest degree meets the level asked for, 0.75 if it is still in
  progress, 0.5 if it is one level below, otherwise 0.
- *Field*: 1 if your field of study is in the same group (computer science, engineering,
  data and mathematics, electronics, business, design), 0.5 if the posting says "or
  related" and it is not, otherwise 0.

The value is the mean of the parts the posting states. Lines marked optional are ignored.

**Resume structure (10).** The resume quality checklist score divided by 100 (contact
details, sections, summary, bullets, action verbs, numbers, dates, gaps, length, parser
friendliness). It does not depend on the posting.

**Semantic similarity (5).** For every chunk of the posting, the cosine similarity to its
closest resume chunk (a pgvector query), averaged and rescaled from 0.20-0.70 to 0-1.

## When a component cannot be measured

If the posting does not give a component anything to compare (for example it names no
degree), that component is left out. The remaining job-fit components are scaled up so
that they still add up to 90 points. Resume structure always keeps its own 10 points.

The structure weight is not redistributed on purpose: otherwise a posting that says very
little would be scored almost entirely on how tidy the resume is. An unrelated job
therefore scores low even for a well-formatted resume. The analysis page shows both the
nominal weight and the weight actually used, and says which components were left out.

## Worked example

A posting asks for Python and Docker (nice to have: Redis), 2 years of experience and no
degree. The resume has Python only, 1 year of dated experience, applies Python in its
Experience section, a checklist score of 80 and semantic similarity 0.5. One non-skill
keyword is found out of two.

| Component | Result | Weight | Points |
| --- | --- | --- | --- |
| Keywords: 2 of 4 terms | 0.50 | 30 / 80 * 90 = 33.75 | 16.875 |
| Skills: 1 / 2.5 | 0.40 | 25 / 80 * 90 = 28.125 | 11.25 |
| Experience: (1/2 + 1/2) / 2 | 0.50 | 20 / 80 * 90 = 22.5 | 11.25 |
| Education | not measured | 0 | 0 |
| Structure | 0.80 | 10 | 8.0 |
| Semantic | 0.50 | 5 / 80 * 90 = 5.625 | 2.8125 |
| **Total** | | 100 | **50.19** |

This exact case is a unit test (`tests/test_scoring_service.py`).

## What-if value on the dashboard

The "up to +N points" figure re-runs the same formula with every missing skill assumed to
be on the resume and everything else unchanged. It is a calculation, not a prediction.

## Limits

- Skills come from a curated list of about 90 skills; a skill outside it is not seen.
- Keywords compare words, not meaning, and the noun extraction is imperfect.
- Experience years are an estimate from dates the parser can read.
- Education field groups are coarse, and degree abbreviations differ across countries.
- "Required" versus "nice to have" is detected from explicit wording only.
- The weights are not calibrated against real hiring data.

## Where it lives

- `app/services/scoring_service.py`: the formula, weights and what-if value
- `app/services/job_requirements.py`: required vs nice-to-have lines, degree requirements
- `app/services/matching_service.py`: gathers the inputs for one analysis
- Stored in the `scoring` block of each analysis, with `version: 2`. Analyses saved with
  the earlier two-part formula (60% skills + 40% semantic) keep working and can be
  upgraded with Re-run.
