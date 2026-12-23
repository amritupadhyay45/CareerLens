# Contributing

## Set up

```bash
docker compose up -d db                       # PostgreSQL + pgvector on :5432
cd backend && python3.11 -m venv venv && ./venv/bin/pip install -r requirements-dev.txt
./venv/bin/python -m spacy download en_core_web_sm
cp .env.example .env                          # then edit SECRET_KEY (and GEMINI_API_KEY if you have one)
./venv/bin/alembic upgrade head
cd ../frontend && npm ci && cp .env.example .env
cd ../e2e && npm ci && npx playwright install chromium
```

`make help` lists the shortcuts used below.

## Branches and commits

- Branch from `main`: `feat/<topic>`, `fix/<topic>`, `docs/<topic>`, `chore/<topic>`.
- Use [Conventional Commits](https://www.conventionalcommits.org/): `feat: ...`, `fix: ...`,
  `docs: ...`, `test: ...`, `chore: ...`, `refactor: ...`. Write the subject in the imperative
  and explain *why* in the body when it is not obvious.
- Keep one logical change per commit and per pull request.
- Never commit `.env` files, API keys, uploads or real resumes. Only `*.example` env files belong
  in git.

## Checks to run before opening a pull request

| What | Command |
| --- | --- |
| Lint (ruff + eslint) | `make lint` |
| Backend tests (needs the db container) | `make test-backend` |
| Frontend unit tests | `make test-frontend` |
| All of the above | `make check` |
| Browser + accessibility tests | `make e2e` |
| Dependency audits | `make audit` |
| Docker images | `make docker-build` |

The pull request template has the checklist. CI runs the same checks (see
`.github/workflows/ci.yml`): backend, frontend, e2e and a Docker build with a smoke test.

## Running the whole stack in containers

```bash
docker compose --profile app up -d --build    # http://localhost:3000, API on :8000
docker compose --profile app rm -sf backend frontend   # stop the app, keep the database
```

Settings come from the shell or a root `.env` (see `.env.example`). `PUBLIC_API_URL` is compiled
into the frontend bundle, so rebuild after changing it.

## Tests

- Backend tests use the `careerlens_test` database and drop their tables afterwards. Never point
  `TEST_DATABASE_URL` at development data.
- A new endpoint or scoring rule needs a test. A new screen needs a Vitest test for its logic and,
  when it changes a user flow, a Playwright test in `e2e/tests`.
- Do not state accuracy or performance numbers in docs unless you measured them.
