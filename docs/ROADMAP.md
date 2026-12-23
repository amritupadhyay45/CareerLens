# CareerLens feature roadmap

Each phase ships with backend tests, a browser check and a commit before the
next one starts. A box is ticked only after that verification.

## Feature phases

- [x] **A. Deeper match analytics** (deterministic, no AI cost)
  - Skill comparison table with occurrence counts in resume vs job description
  - Skill categories, category coverage radar, matched / missing / unrequired split
  - Keyword match score and experience match score (from dated roles)
  - Job description with matched and missing skills highlighted
  - Re-run an analysis with the latest engine
- [x] **B. Resume quality checks** (rule-based checklist, documented rubric)
  - Contact info, standard section headings, date format consistency,
    employment gaps, bullet use and length, summary length, resume length
  - Strengths and areas for improvement with points per category
  - Career timeline built from dated roles
- [x] **C. Deeper AI feedback**
  - Overall assessment, strengths with evidence quoted from the resume
  - Chat assistant grounded in the analysis
- [x] **D. Resume optimizer**
  - Tailored summary / skills / bullet rewrites that reuse only facts already
    in the resume, shown as before and after
  - Templates, editing, live preview, PDF download
- [x] **E. Application tracker**
  - Company, status pipeline (saved, applied, interview, offer, rejected),
    notes, linked analysis, dashboard stats
- [x] **F. Reports**
  - Downloadable analysis report

## Scoring model

- [x] Six-component ATS-style score (keywords 30, skills 25, experience 20, education 10,
  structure 10, semantic 5); see `docs/SCORING.md`

## Engineering phases

- [x] **G. Testing and security** (rate limits, security headers, secret checks,
  frontend unit tests, repeatable browser tests)
- [x] **H. Docker and CI** (Dockerfiles, compose `app` profile, GitHub Actions, CodeQL,
  Dependabot). Images were built and the browser suite passed against the containers.
  The workflows pass `actionlint` but have not run on GitHub yet (the repo is not pushed).
- [ ] **I. Deployment** (Vercel, Render). Skipped for now by the owner's choice.
- [x] **J. Portfolio** (README, screenshots and demo GIF, architecture and ER diagrams,
  interview prep, resume text). The demo GIF is a slideshow of screenshots, not a recording.

## Deliberately not built

| Idea seen in reference designs | Why not |
| --- | --- |
| Recruiter features (candidate lists, job postings, hiring analytics) | CareerLens is for job seekers, not recruiters |
| Browser extension | Separate product and distribution channel |
| Real ATS score | Vendor ATS algorithms are not public; the quality check is a labelled checklist |
| Per-skill percentages such as "Python 89%" | No measurable basis, so the number would be invented |
| Notifications, demo mode, team features | Nothing in the app to notify about or share |

## Honesty rules

- The match score weights and the checklist rubric are documented heuristics,
  not trained or industry-validated values.
- AI rewrites may only rephrase facts already in the resume.
- No accuracy, usage or performance numbers appear anywhere unless measured.
