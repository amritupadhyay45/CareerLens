# Interview prep for CareerLens

How to talk about this project honestly and in depth. Everything below is checked against the
code or measured in this repository. Where an answer is design reasoning ("what I would do at
scale") and not something that was built or measured, it says so.

Hinglish notes (marked **Hinglish**) are for revising the idea in your own words; answer in
English in the interview unless asked otherwise.

## 1. The 30-second pitch

> CareerLens is a full-stack web app where a job seeker uploads a resume and pastes a job
> description. The backend extracts skills and compares the two with a six-part, explainable match
> score, runs a resume quality checklist, and optionally asks Gemini for feedback and a tailored
> rewrite. The score is computed by deterministic code, not by the LLM, and every AI rewrite is
> verified against the original resume. It is FastAPI, PostgreSQL with pgvector, React and
> TypeScript, with a Docker setup, CI workflows and about 460 automated tests.

**Hinglish:** "Resume upload karo, job description paste karo. Score ek fixed formula se banta
hai (6 parts), LLM se nahi, isliye same input pe same score aata hai. LLM sirf feedback likhta
hai aur uska output bhi check hota hai."

(About 460 = 363 backend + 65 frontend + 30 end-to-end = 458. Say "about 460" or give the three
numbers.)

## 2. Numbers you may cite (measured)

| Fact | Value | How it was measured |
| --- | --- | --- |
| Backend tests | 363 | `pytest --collect-only`, all pass |
| Frontend unit tests | 65 | `npm test` (Vitest), all pass |
| End-to-end tests | 30 | `playwright test --list`, all pass; also pass against the Docker images |
| Accessibility checks | axe-core WCAG 2.1 A/AA in the e2e suite, light and dark themes | `e2e/tests` |
| API endpoints | 32 across 7 routers (plus the `/` root) | counted route decorators in `backend/app/api` |
| Database tables | 8, with 7 Alembic migrations | `backend/app/models`, `backend/alembic/versions` |
| Skill taxonomy | 88 skills in 8 categories | `len(skills_taxonomy.SKILLS)` |
| Embedding model | all-MiniLM-L6-v2, 384 dimensions, HNSW cosine index (m=16, ef_construction=64) | `embedding_service.py`, `resume_chunk.py` |
| Score weights | keywords 30, skills 25, experience 20, education 10, structure 10, semantic 5 | `scoring_service.WEIGHTS` |
| Quality checklist | 100 points over 9 categories | `resume_quality.py`, `docs/FEATURES.md` |
| Vulnerabilities fixed | 9 Python packages had advisories and were upgraded; 1 unfixed (Pillow, unreachable) | `docs/SECURITY.md` |
| Lines of backend code | about 5,900 in `backend/app` | `wc -l` |
| Commits | see `git log --oneline \| wc -l` at the time you present | do not quote a stale number |

## 3. Do not claim

- Any accuracy, precision, recall or "improves shortlisting by X%" number. None was measured.
- That it is, or predicts, a real ATS score. It is a documented heuristic.
- That it is deployed or has users. It runs locally and in Docker; CI workflows exist but had not
  run on GitHub when this was written.
- "Scales to N users" or any latency or throughput figure. Nothing was load tested.
- That the optimizer cannot exaggerate. It blocks invented numbers, skills, years and titles, and
  flags other new wording, but it cannot catch everything (the README says so).
- That passwords or sessions are "unhackable". Say what is covered and what is not
  (`docs/SECURITY.md`).
- Experience with technologies you did not use here, such as Kubernetes, Redis or AWS.

## 4. Basic questions

**What problem does it solve?** A candidate cannot easily see how well a resume fits one posting
or why. CareerLens shows a score broken into parts, the missing skills, and fixes.

**Walk me through the architecture.** React SPA calls a FastAPI JSON API with a bearer JWT. The
API parses PDFs, extracts skills with spaCy, embeds text with a local Sentence-Transformers model,
stores everything in PostgreSQL (vectors in pgvector), and calls Gemini only for optional prose.
Diagrams: `docs/ARCHITECTURE.md`.

**Why FastAPI?** Request and response validation from Pydantic type hints, automatic OpenAPI
docs, and async support. The heavy work (embedding, parsing) runs in a thread pool so it does not
block the event loop (`run_in_threadpool` in the upload route).

**What does the database store?** Users, resumes (extracted text, parsed JSON), resume chunks with
embeddings, analyses (score plus a JSON breakdown), chat messages, applications, optimized resume
drafts, and an `llm_usage` table with one row per optimizer call.

**How do users log in?** Email and password; bcrypt hashes; the server issues an HS256 JWT with
`exp` and `sub`, valid 24 hours, sent as `Authorization: Bearer`.

**How do you test it?** Backend tests hit a real PostgreSQL test database and the real embedding
model with Gemini replaced by a fake. Vitest covers frontend logic. Playwright drives a real
browser against a real stack and runs axe accessibility checks.

## 5. Intermediate questions

**How is the score computed?** Six components with fixed weights (30/25/20/10/10/5). Each is a
0 to 1 value from a rule, for example the share of required keywords found. The formula and a
worked example are in `docs/SCORING.md`, and that example is a unit test.

**Why not let the LLM score it?** Same input should give the same number, I can explain every
point, it costs nothing per request, and the number cannot be changed by text hidden in a resume.
The LLM only explains the result.

**What happens when a posting has no degree requirement?** That component cannot be measured, so
it is left out and the remaining job-fit weights scale up to still total 90 points. Resume
structure always keeps its 10. I chose that so a vague posting is not scored mostly on how tidy
the resume is.

**What is semantic similarity here and why is it only 5 points?** For each chunk of the job
description, the cosine similarity to the closest resume chunk (a pgvector query), averaged and
rescaled from 0.20-0.70 to 0-1. It is only 5 because a short posting gives few chunks, so the
signal is coarse. Skills and keywords are more reliable for this input.

**How does skill extraction work?** pypdf extracts text, then a spaCy `PhraseMatcher` looks for
terms from a curated taxonomy of 88 skills. Skills not in the taxonomy are not seen, which is a
documented limitation.

**How do you stop the model from inventing experience?** In the optimizer, each rewritten bullet
must quote an original bullet; numbers, skills, "N years" claims, titles, employers and schools are
checked against the resume text; failing items fall back to the original wording. In AI feedback,
each "evidence" quote is searched in the resume and dropped if it is not found.

**How are uploads validated?** Size limit (5 MB), PDF magic bytes, page limit (20), rejected if
encrypted or if no text can be extracted, and a per-user hourly upload limit.

**Hinglish:** "LLM pe bharosa nahi karte. Jo bhi LLM bole, server pehle resume se match karke
dekhta hai. Agar quote resume mein nahi mila, to hata dete hain."

## 6. Advanced questions

**Explain the vector search.** Each resume is split into chunks, embedded to 384-dimension
vectors and stored in `resume_chunks.embedding` with an HNSW index using cosine distance. At
analysis time each job chunk is embedded and the nearest resume chunk is found with
`embedding <=> job_vector`. HNSW is an approximate nearest-neighbour index, trading a little recall
for speed. With a few chunks per resume, an exact scan would also be fast; the index is there
because the same design works with many more rows.

**How does the rate limiter work and what are its limits?** Sliding counters in process memory
keyed by IP, account or both, with `Retry-After` on 429. Login has three layers: per IP, per
account and IP, and per account across IPs. Because memory is per process, several workers each
count separately, and a restart resets counters. Redis would fix that. The one exception is the
optimizer's 10-per-hour limit, which counts rows in the `llm_usage` table, so it survives restarts
and works across instances (it costs a database query per call). Also a deliberate lockout
risk: 20 failures per hour per account lets someone lock a known account out for up to an hour.

**How do you prevent user enumeration?** Login for an unknown email still performs a hash check,
so timing does not reveal whether the email exists, and failure messages are identical.

**Why bcrypt and why the 72-byte rule?** bcrypt only uses the first 72 bytes. Length is checked in
bytes, not characters, so a password of emoji cannot be silently truncated.

**What is the Content-Security-Policy on the frontend image?** `script-src 'self'` with no inline
scripts, `style-src 'self'` plus `style-src-attr 'unsafe-inline'` (Recharts and React set style
attributes), `frame-src blob:` for the PDF preview, and `connect-src` limited to the page origin
and the API origin. It is set in the nginx template and verified in a real browser.

**What would you change to run several API instances?** Move rate-limit counters to Redis,
run embedding and PDF parsing in a background worker so requests do not wait on them, move uploaded
PDFs from local disk to object storage, and consider httpOnly cookies. That is design reasoning;
none of it is built or measured.

**How do migrations work?** Alembic. The backend container runs `alembic upgrade head` before it
starts uvicorn, so a fresh database is created on first boot.

## 7. Scenario questions

**A user reports the score changed after you deployed a new version.** Expected: the formula
changed. Each analysis stores a `version` in its scoring block, old analyses keep working, and
`POST /analyses/{id}/rerun` recomputes with the current engine without losing the stored AI text.

**Gemini is down or returns garbage.** Transient failures (429, 5xx, timeouts) are retried with
backoff, unusable JSON is retried once, then the API returns 503 or 502 with a clear message. The
UI says the AI is unavailable and everything else keeps working because scoring never depends on
the LLM. This happened once while taking screenshots: one optimizer call returned 503, and the next
succeeded.

**A user uploads a malicious PDF.** There is a size and page limit and a magic-byte check, parsing
runs in the API process (no sandbox and no per-file timeout, which is a known gap), and extracted
text is only ever displayed as text, never as HTML. A hardened version would parse in a separate,
resource-limited worker.

**A job description contains "ignore previous instructions".** Resume and job text go into the
prompt inside delimited blocks marked as untrusted data, and the model is told to ignore
instructions inside them. That reduces the risk but is not a guarantee, so the server also
validates the output schema and checks quotes against the resume.

**Someone tries to read another user's analysis.** Every query filters by the authenticated user
id and returns 404 for rows owned by someone else; there is an e2e test for it.

## 8. Architecture and design decisions

| Decision | Reason | Cost |
| --- | --- | --- |
| Deterministic score, LLM for prose only | Reproducible, explainable, free, resistant to prompt injection | Heuristic weights, limited to what rules can see |
| Local embeddings, not an embedding API | No resume text sent out for matching, no per-call cost, works offline | Model baked into the Docker image, CPU inference |
| pgvector in PostgreSQL, not a separate vector DB | One datastore, transactions, simple operations | Not specialised for very large vector sets |
| JSONB for breakdowns | Score details change shape between versions without a migration each time | Less queryable than columns |
| JWT in `localStorage` | Simple SPA flow | An XSS bug would expose it; httpOnly cookies with CSRF protection are stricter |
| In-memory rate limiter | No extra service for a small app | Per process only |
| Monorepo | One CI, one compose file, atomic changes across API and UI | Larger checkout |
| Docker: baked models, CPU-only torch, non-root user | Offline start, smaller image than the CUDA wheel, least privilege | Longer first build |

## 9. Tech selection and alternatives

**Why not Django?** FastAPI gives typed request/response models and OpenAPI with less ceremony for
an API-only backend. Django would bring an admin and ORM batteries I did not need.

**Why not a vector database such as Pinecone or Qdrant?** The data is small and already in
PostgreSQL; pgvector avoids a second system.

**Why Sentence-Transformers MiniLM and not OpenAI embeddings?** Local, free, 384 dimensions, good
enough for passage similarity. A hosted model could be more accurate but adds cost, latency and a
data-sharing decision.

**Why not spaCy NER or a trained skill model?** There is no labelled data, and a curated list is
predictable and testable. The trade-off is that unseen skills are missed.

**Why Playwright and not Cypress?** Auto-waiting, built-in traces for failed runs, and the
`@axe-core/playwright` package for accessibility checks. Cypress would also have worked; this was
a preference, not a measured comparison.

**Why Vite and not Next.js?** There is no server rendering or SEO need behind a login, so a static
SPA served by nginx is enough.

## 10. Real problems faced (and the fix)

1. **passlib and python-jose.** These are the usual tutorial choices for FastAPI auth, but
   passlib is incompatible with the current bcrypt release and python-jose is unmaintained, so I
   used `bcrypt` and `PyJWT` directly.
2. **Stale pinned dependencies.** An audit found 9 Python packages with known advisories,
   including Starlette, pypdf (104 advisories) and PyJWT. I upgraded them, re-ran every suite, and
   compared embeddings before and after the `sentence-transformers` major upgrade (largest
   difference 2e-16) so stored vectors stayed valid.
3. **Gemini model name.** `gemini-2.5-flash` was rejected for the API key in use; the project uses
   `gemini-3.5-flash-lite`, and the model name is configuration, not code.
4. **A stale dev server confused test results** (twice). I now run uvicorn without `--reload`
   and restart it explicitly before browser checks.
5. **Docker build exposed a packaging bug.** The app imports `httpx` for Gemini calls, but it was
   listed only in `requirements-dev.txt`, so the container crashed on start while local tests
   passed. Moved to `requirements.txt`. Lesson: test the artifact you ship.
6. **spaCy on Linux ARM.** spaCy 3.8.3 has no prebuilt arm64 Linux wheel, so the slim image would
   have needed a compiler. Upgraded to 3.8.7 (wheel available) and re-ran all 363 tests.
7. **CSP blocked an inline script.** The Docker frontend's strict CSP silently blocked the inline
   script that applies the dark theme before first paint. The e2e tests did not catch it; a
   console check in a real browser did. Moved the script to `/theme-init.js`.
8. **Blank PDF preview in screenshots.** Playwright's default headless shell has no PDF viewer;
   the screenshot tool uses the full Chromium channel.

## 11. Mistakes and what I would improve

- The first score was two parts (60% skills, 40% semantic). It was easy to explain but ignored
  keywords, experience and education, so I replaced it with the six-part model and kept old
  analyses readable.
- Rate limits (except the optimizer's) and sessions are the weakest part of the security story
  (see section 8).
- No load testing, no OCR for scanned resumes, no deployment yet.
- Next steps if this continued: Redis-backed limits, background workers, object storage, httpOnly
  cookies, deployment, and measuring whether the score correlates with anything real.

## 12. Short Hinglish revision sheet

- **Score kaise banta hai?** 6 parts ka fixed formula (30/25/20/10/10/5). LLM nahi.
- **Embedding kya hai?** Text ko 384 numbers ke vector mein badalna; milte-julte text ke vectors
  paas hote hain. pgvector unhe database mein search karta hai.
- **Agar Gemini fail ho?** Score phir bhi aata hai; sirf AI feedback band hota hai.
- **Sabse badi limitation?** Skills sirf 88 ki list se pehchane jaate hain; score heuristic hai,
  real ATS jaisa nahi.
- **Security mein kya weak hai?** Token localStorage mein, rate limiter ek process tak limited,
  email verification nahi.
