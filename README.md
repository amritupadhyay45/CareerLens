# CareerLens – AI-Powered Resume Intelligence Platform

CareerLens lets users upload a resume, paste a job description, and get an
explainable compatibility score, a list of missing skills, and AI-generated
resume improvement suggestions.

## Status

🚧 Phase 6 (React frontend and analytics dashboard) complete.

## Frontend

Pages: register, login, dashboard (stats, score chart, history), resume
upload/list/delete, new analysis, and analysis detail (score gauge, weighted
breakdown, matched/missing skills, supporting passages, AI recommendations).

### Dashboard

`GET /dashboard` returns one aggregate built only from the user's saved
analyses: stats, the latest analysis with skills/semantic gauges, a score trend,
most-required and most-missing skills, per-resume average scores, a filterable
analyses table (search, resume, score range, sort) and recent activity.

The "potential gain" figure re-applies the scoring formula with skill coverage
set to 100% and the semantic score unchanged. It is a calculation, not a
prediction of what a recruiter or ATS would do.

The JWT is kept in `localStorage` and sent as a Bearer token. This is simple
but readable by any script on the page, so an XSS bug would expose it; httpOnly
cookies are the stricter alternative.

## Architecture

```
Frontend (React + TS + Vite) → FastAPI → Services layer → PostgreSQL + pgvector
```

AI pipeline (upcoming phases):

```
PDF Upload → Text Extraction → NLP Processing → Skill Extraction →
Embeddings → Semantic Matching → Scoring → LLM Recommendations
```

## Tech Stack

- **Frontend**: React, TypeScript, Vite, Tailwind CSS, Recharts
- **Backend**: Python, FastAPI, Pydantic, SQLAlchemy, JWT auth
- **Database**: PostgreSQL + pgvector
- **AI/ML**: spaCy, Sentence Transformers, Hugging Face, scikit-learn, LLM API
- **Infra**: Docker, GitHub Actions, Vercel (frontend), Render (backend)

## Project Structure

```
careerlens/
├── frontend/          # React + TypeScript + Vite app
├── backend/           # FastAPI application
├── infra/             # Database init scripts
└── docker-compose.yml # Local PostgreSQL + pgvector
```

## Local Development

### Prerequisites

- Node.js 20+
- Python 3.11
- Docker Desktop

### 1. Start the database

```bash
docker compose up -d
```

### 2. Start the backend

```bash
cd backend
python3.11 -m venv venv
./venv/bin/pip install -r requirements-dev.txt
./venv/bin/python -m spacy download en_core_web_sm
cp .env.example .env   # adjust if needed
./venv/bin/uvicorn app.main:app --reload --port 8000
```

API available at http://localhost:8000, interactive docs at
http://localhost:8000/docs.

Apply database migrations (first run, and after pulling new model changes):

```bash
./venv/bin/alembic upgrade head
```

### 3. Start the frontend

```bash
cd frontend
npm install
cp .env.example .env   # adjust if needed
npm run dev
```

App available at http://localhost:5173.

### 4. Verify the integration

- `GET http://localhost:8000/` → API name/status/docs pointer
- `GET http://localhost:8000/health` → `{"status": "ok"}`
- `GET http://localhost:8000/health/db` → `{"status": "ok", "database": "connected"}`
- Opening http://localhost:5173 shows a green "Backend status: online" indicator.

## Testing

| Layer | Command | What it covers |
| --- | --- | --- |
| Backend unit and API | `cd backend && ./venv/bin/pytest -q` | Scoring engine, parsing, PDF generation, auth, rate limits, every endpoint, per-user isolation (real PostgreSQL, real embedding model; Gemini is faked) |
| Frontend unit | `cd frontend && npm test` | API client and token handling, auth provider, route guard, text-safety components, formatting helpers |
| End to end | `cd e2e && npx playwright test` | Real browser against a real stack: sign-up, upload, analysis, PDF report, application tracker, hostile-input handling, and axe-core WCAG 2.1 A/AA checks on every page in both themes |
| Dependencies | `cd backend && ./venv/bin/pip-audit -r requirements.txt` and `cd frontend && npm audit` | Known vulnerabilities in installed packages |

Backend tests run against a dedicated `careerlens_test` database (created by
`infra/init.sql` the first time the Postgres container initializes). The e2e suite
starts its own backend (port 8100) and frontend (port 5174) against a `careerlens_e2e`
database, with no Gemini key, so it never touches development data or AI quota. Create
it once with:

```bash
docker exec careerlens-db psql -U careerlens -d postgres -c "CREATE DATABASE careerlens_e2e OWNER careerlens;"
docker exec careerlens-db psql -U careerlens -d careerlens_e2e -c "CREATE EXTENSION IF NOT EXISTS vector;"
cd e2e && npm install && npx playwright install chromium
```

## Authentication and security

- `POST /auth/register`, `POST /auth/login` (OAuth2 password flow, form fields), `GET /auth/me`
- `DELETE /auth/me` permanently deletes the account and everything it owns, including stored
  PDFs. It needs the password, and wrong guesses count as failed logins.

Passwords are hashed with `bcrypt` (limit 72 bytes, enforced in bytes so emoji cannot be silently
truncated). Tokens are HS256 JWTs that must carry `exp` and `sub`. Emails are case-insensitive.
Logins for unknown emails still spend a hash check, so timing does not reveal which emails exist.

Rate limits (in process memory, per instance): 10 login attempts per 5 minutes per address,
5 failed logins per 15 minutes per account and address, 20 per hour per account across addresses,
5 registrations per hour per address, 20 uploads and 30 analyses per hour per user.
Responses carry `Retry-After`.

In production the app refuses to start with a short, low-entropy or placeholder `SECRET_KEY`, a
`*` CORS origin, or a non-https origin; it also sends HSTS and hides `/docs`. Every response gets
`nosniff`, `X-Frame-Options: DENY`, a strict CSP and `Cache-Control: no-store`.

The full threat model, what is covered and what is not, is in [`docs/SECURITY.md`](docs/SECURITY.md).

## Resume–Job Matching

- `POST /analyses` scores a stored resume against a pasted job description
- `GET /analyses`, `GET /analyses/{id}`, `DELETE /analyses/{id}`, `POST /analyses/{id}/rerun`

At upload, resume text is split into chunks and embedded locally with
`all-MiniLM-L6-v2` (384-dim), then stored in a pgvector column with an HNSW
cosine index. For each job-description chunk, the nearest resume chunk is found
with a pgvector query.

The headline number is an **ATS-style match score** from six explainable components
(required keywords 30, skills 25, experience relevance 20, education relevance 10,
resume structure 10, semantic similarity 5). Components a posting gives nothing to
compare are left out and their weight is shared among the others; resume structure
always keeps its 10 points. It is a heuristic and **not the score of any real
applicant tracking system**. The full rules, a worked example and the limits are in
[`docs/SCORING.md`](docs/SCORING.md). Every response includes each component's weight,
result, points and a plain-language explanation, plus matched / missing / related skills
and the passages behind the semantic part.

Known limitations: skills outside `skills_taxonomy.py` are not detected, and a short
job description yields one chunk, so its semantic part is coarse.

## Match insights

Each analysis also stores deterministic extras next to the score (they explain it; the
score itself comes from the six components in `docs/SCORING.md`):

- Skill comparison table with occurrence counts in the resume and the job
- Skill categories, a coverage radar, and a matched / missing / extra split
- Keyword coverage: frequent non-skill nouns in the posting found in the resume
  (compared by lemma; a lexical check, not semantic)
- Experience match: years asked for in the posting vs years estimated from dated
  roles in the resume's Experience section (year-only ranges count as whole
  calendar years, so it is an estimate)
- The job description with matched and missing skills highlighted
- `POST /analyses/{id}/rerun` recomputes an older analysis with the current engine

Roadmap and the list of ideas deliberately not built: `docs/ROADMAP.md`.

## Analysis report (PDF)

`GET /analyses/{id}/report.pdf` downloads a text-based, single-column report built
on the server from the stored analysis (nothing is recomputed): score and weighted
components, matched / missing / related skills, category coverage, the skill
comparison table, experience and keyword context, best-matching passages, the AI
feedback when it has been generated, and a "How to read this report" note stating
that the weights are heuristics and that it is not an ATS score.

- Analyses saved before the insights existed still produce a valid report with a
  hint to re-run them.
- The download filename is built only from letters, digits and dashes, so a job
  title cannot inject anything into the response header.
- Core PDF fonts cover Latin-1 only; other scripts print as `?`.

## Application tracker

`GET | POST /applications`, `GET | PATCH | DELETE /applications/{id}`
(`GET /applications?status=applied` filters). A board with Saved, Applied,
Interview, Offer and Rejected columns; each card holds company, role, job link,
notes, applied date and an optional link to one of your analyses (its match score
is shown on the card). "Track application" on an analysis opens the form prefilled.

- Moving a card to **Applied** stamps today's date if none is set; an existing date
  is never overwritten. `status_changed_at` only moves when the status really changes.
- Job links must be absolute `http(s)` URLs. The browser's URL field accepts
  `javascript:` links, so the server rejects them; links also open with
  `rel="noopener noreferrer"`.
- You can only link your own analyses. Deleting an analysis keeps the application
  and unlinks it.
- Each user is capped at 500 applications (`max_applications_per_user`).
- The dashboard shows counts per status only. No response or success rates are
  computed, because a few applications are not a meaningful sample.

## Resume optimizer

`GET | POST | PUT | DELETE /analyses/{id}/optimized` and `POST .../optimized/pdf`.
Gemini rewrites the resume for one job; the server then verifies the draft before
anything is shown or stored. Nothing the model returns is trusted.

Hard checks (the item falls back to your own wording, or is removed):

- every bullet must quote an original bullet that exists in the resume
- numbers in a rewrite must already appear in the resume
- skills from the skill list must already be on the resume
- "N years" claims must already be stated in the resume
- titles, employers, schools and certifications must appear verbatim, and a date
  field must contain a real year or "Present"

Soft checks (kept, but flagged in the editor as "new wording"): nouns and
adjectives not found anywhere in the resume, and leadership verbs ("led",
"managed", "owned"...) that the original bullet did not use.

The editor shows each bullet's original, lets you restore it, and previews the
exact PDF that will be downloaded. Three single-column, text-based templates
(classic, modern, professional) are rendered server-side with `fpdf2`.

Limits worth knowing:

- The checks cannot detect every exaggeration (for example swapping one mild verb
  for a stronger one that is not on the flag list). Read every line before sending.
- Model output varies between runs; regenerate or edit by hand.
- PDF core fonts cover Latin-1 only: other scripts are replaced with `?`.
- Generation is limited to 10 per user per hour (`optimize_max_per_hour`).

## Resume quality check

`GET /resumes/{id}/quality` scores a resume out of 100 against a published
checklist of common best practices. It is **not** an ATS score: every applicant
tracking system parses differently and none publish their rules. It measures
structure and formatting, not how strong the experience is. The point values are
hand-chosen and not fitted to hiring outcomes.

| Category | Points | What is checked |
| --- | --- | --- |
| Contact information | 15 | email 5, phone 5, LinkedIn/GitHub/website URL 5 |
| Section structure | 20 | Experience or Projects 8, Education 6, Skills 6 |
| Summary | 10 | 20 to 90 words |
| Bullet points | 20 | bullets used 8, 8 to 28 words each 6, action verbs 6 |
| Quantified impact | 10 | share of bullets containing a number |
| Dates | 10 | dated roles 5, one date style 5 |
| Employment gaps | 5 | no gap over 6 months between dated roles |
| Length | 5 | 250 to 900 words |
| Parser-friendly text | 5 | few unreadable characters 2, 3+ standard headings 3 |

A category that cannot be judged (for example gaps with a single role) is left
out of the total rather than counted as zero. The report also draws a career
timeline from the dates the parser could read.

## AI feedback

`POST /analyses/{id}/recommendations` asks Gemini (`GEMINI_API_KEY`,
`GEMINI_MODEL` in `backend/.env`) for an overall assessment, strengths, skill-gap
explanations and resume improvements. The model receives the facts computed by
the scoring engine and never computes the score itself.

- **Evidence is verified.** Each strength must quote the resume. The server checks
  every quote against the stored resume text (ignoring case, punctuation and line
  wraps) and drops any it cannot find, so the model cannot present invented
  "evidence". The number dropped is stored and shown.
- Resume and job text are passed inside delimited blocks and treated as
  untrusted data (prompt-injection mitigation); today's date is supplied so past
  dates are not called future dates.
- Output must be JSON that passes a Pydantic schema; unusable output is retried
  once, then returns 502. Timeouts, 429 and 5xx responses are retried with
  backoff, then returned as 503. Scoring never depends on the LLM.
- Inputs are truncated to a character budget, output tokens are capped, and token
  usage is stored with each result.

### Chat assistant

`GET | POST | DELETE /analyses/{id}/chat` is a follow-up chat about one analysis.
The model is given the resume, job description and computed results as context,
told not to invent experience, to ignore instructions inside the documents and
requests to change its role, and to stay on topic.

- Conversations are stored per analysis and sent back as the last 10 messages.
- A message is only saved when the model answers, so failures leave no half
  conversation.
- Limits: 1000 characters per message and 30 messages per user per hour
  (`429` beyond that), configurable in `app/core/config.py`.
- The UI renders replies as plain text with bullets and bold; it never injects HTML.

LLM output can be wrong and should be reviewed before use.

Known limitations: skills outside `skills_taxonomy.py` are not detected, and a
short job description yields only one chunk, so its semantic score is coarse.

## Resume Upload & Parsing

- `POST /resumes/upload` — multipart PDF upload (max 5 MB, PDF only, auth required)
- `GET /resumes` — list the current user's resumes
- `GET /resumes/{id}` — one resume with extracted text metadata
- `DELETE /resumes/{id}` — remove a resume and its stored file

Pipeline: `pypdf` extracts raw text, then a spaCy `PhraseMatcher` against a
curated skill taxonomy extracts canonical skills, with regex heuristics for
email/phone/years-of-experience. Results are stored once at upload time in the
`resumes` table (`parsed_data` JSONB) so reads never re-parse the PDF.

## License

MIT
