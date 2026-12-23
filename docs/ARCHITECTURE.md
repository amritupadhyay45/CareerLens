# Architecture

CareerLens is a three-tier web app: a React single-page app, a FastAPI JSON API, and
PostgreSQL with the pgvector extension. Text embeddings are computed inside the API process
by a local Sentence-Transformers model, so no resume text leaves the machine for the
matching step. Gemini is called only for the optional AI features, and the app works
without it.

## System overview

```mermaid
flowchart LR
    user([Browser])
    subgraph web["Frontend (React + Vite, served by nginx in Docker)"]
        spa["SPA: pages, charts, theme"]
    end
    subgraph api["Backend (FastAPI)"]
        mw["Middleware: CORS, security headers, request size limit"]
        routes["Routers: auth, resumes, analyses, optimizer, applications, dashboard, health"]
        svc["Services: PDF parsing, skills, scoring, quality checks, PDF export"]
        emb["Local embeddings: all-MiniLM-L6-v2 (384 dims)"]
        llm["LLM client (httpx)"]
    end
    db[("PostgreSQL 16 + pgvector")]
    files[("Uploaded PDFs on disk")]
    gemini["Gemini API (optional)"]

    user --> spa
    spa -- "JSON over HTTPS, Bearer JWT" --> mw
    mw --> routes --> svc
    svc --> emb
    svc --> db
    routes --> files
    svc --> llm -.-> gemini
```

Rules that shape the design:

- **Deterministic first.** Skills, keywords, experience, structure and semantic similarity are
  computed without an LLM, so a score is reproducible and costs nothing. The LLM only writes
  prose (feedback, chat answers, rewrites).
- **The LLM is optional and checked.** Rewrites from the optimizer are verified against the
  resume text so they may only reuse facts already in it (`optimizer_service.verify_draft`).
- **Every row belongs to a user.** Queries filter by the authenticated user id, and foreign keys
  cascade on delete, so `DELETE /auth/me` removes all of a user's data.

## From upload to analysis

```mermaid
sequenceDiagram
    actor U as User
    participant W as React app
    participant A as FastAPI
    participant E as Embedding model
    participant D as PostgreSQL + pgvector

    U->>W: choose a PDF
    W->>A: POST /resumes/upload (JWT, multipart)
    A->>A: check size, page count, PDF magic bytes
    A->>A: extract text (pypdf), skills (spaCy), sections
    A->>E: embed resume chunks
    E-->>A: 384-dim vectors
    A->>D: insert resume + chunks
    A-->>W: 201 resume

    U->>W: paste a job description
    W->>A: POST /analyses
    A->>E: embed job description chunks
    A->>D: nearest resume chunk per job chunk (cosine, HNSW index)
    D-->>A: best matches
    A->>A: combine six components into the match score
    A->>D: insert analysis (score + breakdown JSON)
    A-->>W: 201 analysis
    W-->>U: score, breakdown, skills, highlights

    opt AI feedback (needs GEMINI_API_KEY)
        U->>W: ask for feedback
        W->>A: POST /analyses/{id}/recommendations
        A->>A: call Gemini with the resume, job and computed analysis
        A->>D: store the answer
        A-->>W: analysis with recommendations
    end
```

## Data model

```mermaid
erDiagram
    users ||--o{ resumes : owns
    users ||--o{ analyses : owns
    users ||--o{ applications : tracks
    users ||--o{ chat_messages : writes
    users ||--o{ optimized_resumes : owns
    users ||--o{ llm_usage : "is metered by"
    resumes ||--o{ resume_chunks : "is split into"
    resumes ||--o{ analyses : "is scored in"
    analyses ||--o{ chat_messages : has
    analyses ||--o{ optimized_resumes : "may have"
    analyses |o--o{ applications : "may be linked from"

    users {
        uuid id PK
        string email UK
        string hashed_password
        string full_name
        bool is_active
        timestamptz created_at
        timestamptz updated_at
    }
    resumes {
        uuid id PK
        uuid user_id FK
        string original_filename
        string stored_path
        int file_size_bytes
        text extracted_text
        jsonb parsed_data
        timestamptz created_at
    }
    resume_chunks {
        uuid id PK
        uuid resume_id FK
        int chunk_index
        text text
        vector384 embedding "HNSW index, cosine"
    }
    analyses {
        uuid id PK
        uuid user_id FK
        uuid resume_id FK
        string job_title
        text job_description
        float overall_score
        jsonb breakdown
        jsonb recommendations
        timestamptz created_at
    }
    chat_messages {
        uuid id PK
        uuid analysis_id FK
        uuid user_id FK
        string role
        text content
        timestamptz created_at
    }
    applications {
        uuid id PK
        uuid user_id FK
        uuid analysis_id FK "nullable, SET NULL on delete"
        string company
        string role_title
        string status
        string job_url
        text notes
        date applied_on
        timestamptz status_changed_at
    }
    optimized_resumes {
        uuid id PK
        uuid analysis_id FK
        uuid user_id FK
        string template
        jsonb content
        jsonb report
        bool edited
    }
    llm_usage {
        uuid id PK
        uuid user_id FK
        string kind
        timestamptz created_at
    }
```

All foreign keys use `ON DELETE CASCADE`, except `applications.analysis_id`, which is set to
`NULL` so deleting an analysis does not delete the job application you tracked.
The API treats `optimized_resumes` as one draft per analysis (it looks the row up by
`analysis_id`), but the database has no unique constraint enforcing that.

## Request pipeline

Middleware wraps the routers from the outside in: CORS, security headers, request size limit.
Rate limiting is done by the route handlers, which call `rate_limit.enforce(...)` from
`app/core/rate_limit.py` (login, register, upload, analysis, chat and optimizer limits). The
limiter keeps its counters in process memory, so limits are per process (see
[SECURITY.md](SECURITY.md)).

## Where things live

| Path | Contents |
| --- | --- |
| `backend/app/api` | Routers and request validation |
| `backend/app/services` | Scoring, matching, parsing, LLM calls, PDF generation |
| `backend/app/models` | SQLAlchemy models (one file per table) |
| `backend/app/core` | Settings, security, rate limiter, middleware |
| `backend/alembic/versions` | Database migrations |
| `frontend/src/pages` | One component per screen |
| `frontend/src/components` | Shared UI, charts and optimizer parts |
| `frontend/src/lib` | API client, theme, formatting helpers |
| `e2e` | Playwright browser tests, including axe accessibility checks |
| `infra/init.sql` | Creates the pgvector extension and the test database |
| `docs` | Roadmap, scoring, security, contributing, interview prep |

## Deployment shapes

- **Development:** `docker compose up -d db`, then run the API and Vite on the host.
- **Containers:** `docker compose --profile app up -d --build` runs db, backend and frontend
  (nginx). The backend image bakes in the spaCy and embedding models, so it needs no network
  access to start except to reach Gemini.
- **Hosted:** not done. The images are the unit you would deploy; see the roadmap (phase I).
