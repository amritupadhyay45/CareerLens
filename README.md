# CareerLens

**An AI resume-intelligence platform for job seekers.** Upload a resume, paste a job description, and get an explainable match score, the skills you are missing, a resume quality check, AI feedback, and a tailored resume you can download as a PDF.

[![CI](https://github.com/amritupadhyay45/CareerLens/actions/workflows/ci.yml/badge.svg)](https://github.com/amritupadhyay45/CareerLens/actions/workflows/ci.yml)
[![CodeQL](https://github.com/amritupadhyay45/CareerLens/actions/workflows/codeql.yml/badge.svg)](https://github.com/amritupadhyay45/CareerLens/actions/workflows/codeql.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.11](https://img.shields.io/badge/python-3.11-3776AB?logo=python&logoColor=white)
![React 19](https://img.shields.io/badge/react-19-61DAFB?logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/fastapi-009688?logo=fastapi&logoColor=white)
![PostgreSQL + pgvector](https://img.shields.io/badge/postgresql-pgvector-4169E1?logo=postgresql&logoColor=white)

![CareerLens demo: dashboard, analysis, quality check, tracker, optimizer, dark mode](docs/screenshots/demo.gif)

_The demo above is a slideshow of the screenshots below, not a screen recording. Every screen uses a fictional "Jane Doe" resume and job posting._

> **About the score.** The headline number is an **ATS-style match score**: a heuristic made of six explainable parts. It is **not** the score of any real applicant tracking system (those are not public), and its weights are hand-chosen, not fitted to hiring data. See [docs/SCORING.md](docs/SCORING.md).

## What it does

- **Match analysis.** Compares a resume with a job posting using six components: required keywords (30 points), skills (25), experience relevance (20), education relevance (10), resume structure (10) and semantic similarity (5). Each component shows its weight, result, points and a plain-language reason.
- **Skills and keywords.** Matched, missing and related skills, category coverage, keyword coverage and the job description with matched and missing skills highlighted.
- **Resume quality check.** A 100-point checklist of common best practices (contact details, sections, bullets, numbers, dates, gaps, length) and a career timeline.
- **AI feedback (Gemini, optional).** Overall assessment, strengths backed by quotes from the resume (the server checks each quote and drops the ones it cannot find), skill-gap advice, and a chat about one analysis.
- **Resume optimizer.** Rewrites a resume for one job, then verifies the draft against the original: numbers, skills, years, titles and employers must already be in the resume. Three PDF templates, an editor and a live preview.
- **Application tracker.** A board with Saved, Applied, Interview, Offer and Rejected columns, linked to your analyses.
- **PDF report** of any analysis, a **dashboard** built only from your saved data, and **light and dark themes**.
- **Account deletion** that removes the account, its data and stored PDFs.

Everything except the AI features works without a Gemini key. Details of each feature are in [docs/FEATURES.md](docs/FEATURES.md).

## Screenshots

| Dashboard | Analysis and score breakdown |
| --- | --- |
| ![Dashboard](docs/screenshots/dashboard-light.png) | ![Analysis](docs/screenshots/analysis-light.png) |
| **Application tracker** | **Resume quality check** |
| ![Applications](docs/screenshots/applications-light.png) | ![Resume quality](docs/screenshots/resume-quality-light.png) |
| **Resume optimizer with PDF preview** | **Dark mode** |
| ![Optimizer](docs/screenshots/optimizer-light.png) | ![Dashboard in dark mode](docs/screenshots/dashboard-dark.png) |

<details>
<summary>More: full analysis page (AI feedback and chat) and dark variants</summary>

- [Full analysis page, light](docs/screenshots/analysis-full-light.png) and [dark](docs/screenshots/analysis-full-dark.png)
- [Analysis, dark](docs/screenshots/analysis-dark.png), [applications, dark](docs/screenshots/applications-dark.png), [resume quality, dark](docs/screenshots/resume-quality-dark.png), [optimizer, dark](docs/screenshots/optimizer-dark.png), [resumes list](docs/screenshots/resumes-light.png)

Regenerate them with `cd e2e && npm run screenshots` (needs the dev servers running; see [Contributing](docs/CONTRIBUTING.md)).
</details>

## Quick start with Docker

Requires Docker Desktop. The first build downloads PyTorch (CPU), spaCy and the embedding model into the backend image, so it takes several minutes.

```bash
git clone https://github.com/amritupadhyay45/CareerLens.git
cd CareerLens
docker compose --profile app up -d --build
```

Open <http://localhost:3000> and register. The API is on <http://localhost:8000> (interactive docs at `/docs`).

To enable the AI features, pass a [Gemini API key](https://aistudio.google.com/apikey):

```bash
GEMINI_API_KEY=your-key docker compose --profile app up -d
```

Stop the app and keep the database: `docker compose --profile app rm -sf backend frontend`. Ports, CORS origins and rate limits are configurable (see [`.env.example`](.env.example)). The compose stack is meant for your own machine; read [docs/SECURITY.md](docs/SECURITY.md) before exposing it.

## Development setup

Prerequisites: Python 3.11, Node 22, Docker Desktop.

```bash
docker compose up -d db                        # PostgreSQL 16 + pgvector only

cd backend
python3.11 -m venv venv
./venv/bin/pip install -r requirements-dev.txt
./venv/bin/python -m spacy download en_core_web_sm
cp .env.example .env                           # set SECRET_KEY; GEMINI_API_KEY is optional
./venv/bin/alembic upgrade head
./venv/bin/uvicorn app.main:app --port 8000

cd ../frontend                                 # in a second terminal
npm ci && cp .env.example .env
npm run dev                                    # http://localhost:5173
```

`make help` lists shortcuts (`make check`, `make e2e`, `make app-up`, and more). Contribution workflow: [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md).

## Architecture

```mermaid
flowchart LR
    user([Browser]) --> spa["React SPA (Vite, Tailwind, Recharts)"]
    spa -- "JSON, Bearer JWT" --> api["FastAPI"]
    api --> pg[("PostgreSQL 16 + pgvector")]
    api --> emb["Local embeddings (all-MiniLM-L6-v2)"]
    api -.-> gemini["Gemini API (optional)"]
```

Scores are computed by deterministic code; the LLM only writes prose and its output is validated. The upload-to-analysis sequence, the full data model (8 tables) and the request pipeline are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Tech stack

| Layer | Technology | Why |
| --- | --- | --- |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS v4, Recharts | Typed UI, fast builds, utility CSS with a dark-mode palette, charts without a heavy dependency |
| API | FastAPI, Pydantic, SQLAlchemy, Alembic | Request validation from type hints, generated OpenAPI docs, versioned migrations |
| Database | PostgreSQL 16 + pgvector | One database for relational data and vector search (HNSW cosine index) |
| NLP | pypdf, spaCy, Sentence-Transformers | Text extraction, skill matching, and embeddings that run locally, so resume text is not sent to a third party for matching |
| LLM | Gemini (optional) | Feedback, chat and rewrites; never used to compute the score |
| Auth | bcrypt, PyJWT | Maintained libraries (replaced passlib and python-jose) |
| Testing | pytest, Vitest, Playwright, axe-core | Unit, API, browser and accessibility checks |
| Delivery | Docker, nginx, GitHub Actions, CodeQL, Dependabot | Reproducible images and automated checks |

## Configuration

Backend settings come from environment variables (or `backend/.env`). The main ones:

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | none (required) | SQLAlchemy URL, `postgresql+psycopg://...` |
| `SECRET_KEY` | none (required) | JWT signing key. In production it must be 32+ characters, high-entropy, not a placeholder |
| `ENVIRONMENT` | `development` | `production` enables strict checks, HSTS and hides `/docs` |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | JSON list; https only in production |
| `GEMINI_API_KEY` | empty | Enables AI feedback, chat and the optimizer |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Model name |
| `TRUST_PROXY_HEADERS` | `false` | Trust `X-Forwarded-For` (only behind one trusted proxy) |

Rate limits and size limits are also settings; the full list is in `backend/app/core/config.py` and `backend/.env.example`. The frontend needs `VITE_API_URL`.

## API overview

32 endpoints across seven routers (interactive docs at `/docs` in development):

| Area | Endpoints |
| --- | --- |
| Auth | `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `DELETE /auth/me` |
| Resumes | `POST /resumes/upload`, `GET /resumes`, `GET /resumes/{id}`, `GET /resumes/{id}/quality`, `DELETE /resumes/{id}` |
| Analyses | `POST /analyses`, `GET /analyses`, `GET /analyses/{id}`, `POST /analyses/{id}/rerun`, `GET /analyses/{id}/report.pdf`, `DELETE /analyses/{id}` |
| AI | `POST /analyses/{id}/recommendations`, `GET`, `POST`, `DELETE /analyses/{id}/chat` |
| Optimizer | `GET`, `POST`, `PUT`, `DELETE /analyses/{id}/optimized`, `POST /analyses/{id}/optimized/pdf` |
| Applications | `GET`, `POST /applications`; `GET`, `PATCH`, `DELETE /applications/{id}` |
| Other | `GET /dashboard`, `GET /health`, `GET /health/db` |

## Testing

| Layer | Command | Count |
| --- | --- | --- |
| Backend (real PostgreSQL and embedding model; Gemini is faked) | `make test-backend` | 363 tests |
| Frontend unit | `make test-frontend` | 65 tests |
| End to end in a real browser, plus axe-core WCAG 2.1 A/AA checks in light and dark themes | `make e2e` | 30 tests |
| Lint | `make lint` | ruff, ESLint |
| Dependencies | `make audit` | pip-audit, npm audit |

The e2e suite also passes against the Docker images. CI runs the same checks plus a Docker build and smoke test. The workflows were checked with `actionlint` but have not yet run on GitHub, so the CI badges stay grey until the first push.

## Security

Passwords are hashed with bcrypt; JWTs require `exp` and `sub`; login, registration, upload and AI calls are rate limited; uploads are size, type and page limited; responses carry security headers; every query is scoped to the signed-in user; production refuses to start with weak settings. The Docker frontend sends a Content-Security-Policy. The threat model and the known limits (tokens in `localStorage`, per-process rate limiter, no email verification, one unfixed Pillow advisory that is not reachable) are written down in [docs/SECURITY.md](docs/SECURITY.md).

## Known limitations

- The score is a heuristic; weights are not calibrated against real hiring outcomes.
- Skills are matched against a curated list of 88 skills in 8 categories. Skills outside it are not detected.
- Only text-based PDFs are supported (no scanned images or OCR), and generated PDFs use Latin-1 fonts.
- Rate limits are per process, and sessions are JWTs in `localStorage` with no server-side revocation.
- No email verification, password reset or multi-factor authentication.
- AI output can be wrong. The optimizer's checks cannot catch every exaggeration, so read every line before sending a resume.
- Not deployed anywhere yet.

## Project structure

```
careerlens/
├── backend/          FastAPI app, Alembic migrations, 363 tests, Dockerfile
├── frontend/         React app, Vitest tests, Dockerfile, nginx template
├── e2e/              Playwright tests and the screenshot tool
├── infra/            init.sql (pgvector extension, test database)
├── docs/             ARCHITECTURE, FEATURES, SCORING, SECURITY, CONTRIBUTING, ROADMAP, INTERVIEW_PREP
├── .github/          CI, CodeQL, Dependabot, templates
├── docker-compose.yml
└── Makefile
```

## Roadmap

Phases A to H are done (analytics, quality checks, AI feedback, optimizer, tracker, reports, security and tests, Docker and CI). Deployment is skipped for now. See [docs/ROADMAP.md](docs/ROADMAP.md), including the ideas that were deliberately not built and why.

## License

[MIT](LICENSE)
