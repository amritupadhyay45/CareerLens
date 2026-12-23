# Resume and profile text for CareerLens

Every claim here is backed by the repository (see the sources in
[INTERVIEW_PREP.md](INTERVIEW_PREP.md#2-numbers-you-may-cite-measured)). Do not add accuracy,
user or speed numbers unless you measure them yourself. If you deploy the app later, update the
"Deployed" wording honestly.

## Resume entry

**CareerLens: AI Resume Intelligence Platform** | Python, FastAPI, PostgreSQL, pgvector, React, TypeScript, Docker
GitHub: github.com/amritupadhyay45/CareerLens

- Built a full-stack app that compares a resume PDF with a job description and returns an
  explainable six-component match score (keywords, skills, experience, education, structure,
  semantic similarity), computed by deterministic code rather than an LLM.
- Implemented PDF parsing and skill extraction (pypdf, spaCy) and semantic matching with locally
  run Sentence-Transformers embeddings stored in PostgreSQL with pgvector (HNSW cosine index).
- Added Gemini-powered feedback, chat and a resume optimizer, with server-side checks that reject
  rewritten numbers, skills, years and titles that are not in the original resume.
- Hardened the API: bcrypt and JWT auth, per-user data isolation, rate limiting, upload limits,
  security headers, production config validation, and an audit that upgraded 9 vulnerable
  dependencies.
- Wrote 363 backend, 65 frontend and 30 end-to-end tests (including axe-core accessibility
  checks), and added Docker images, a compose setup and GitHub Actions workflows.

### Shorter version (3 bullets)

- Built CareerLens, a full-stack resume-versus-job analyzer (FastAPI, PostgreSQL + pgvector,
  React/TypeScript) with an explainable six-part match score computed by deterministic code.
- Added local sentence-embedding search and optional Gemini feedback, with server-side checks
  that stop AI rewrites from adding facts that are not in the resume.
- Secured and tested it: JWT auth, rate limits, security headers, 458 automated tests across
  backend, frontend and browser, plus Docker and CI workflows.

## Project description (for LinkedIn, portfolio or an application form)

CareerLens helps job seekers see how well a resume fits a specific job posting and what to fix.
You upload a PDF and paste a job description; the app extracts skills, scores the match with six
explainable components, runs a resume quality checklist, and can ask Gemini for feedback or a
tailored rewrite. The score comes from fixed rules, not from the AI, and AI rewrites are checked
against the original resume so they cannot add numbers, skills or job titles you do not have.
It also includes an application tracker, PDF reports, a dashboard, and light and dark themes.
Built with FastAPI, PostgreSQL with pgvector, React, TypeScript and Docker, with unit, API,
browser and accessibility tests and GitHub Actions workflows.

## GitHub repository settings

- **Description:** AI resume intelligence platform: explainable ATS-style match score, resume
  quality check, AI feedback and a verified resume optimizer. FastAPI, pgvector, React.
- **Topics:** `fastapi`, `react`, `typescript`, `postgresql`, `pgvector`, `sentence-transformers`,
  `spacy`, `gemini`, `resume`, `nlp`, `docker`, `playwright`, `tailwindcss`
- **Pin the repository** on your GitHub profile, and set the social preview image to
  `docs/screenshots/dashboard-light.png`.

## Before you share it

- The CI badges in the README stay grey until the first run on GitHub. After you push, open the
  Actions tab, confirm the first runs pass, and fix anything that differs from the local runs.
- Replace `docs/screenshots/demo.gif` with a real screen recording if you can; the current file
  is a slideshow of screenshots.
- Do not describe it as deployed, as having users, or as a real ATS.
