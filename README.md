# CareerLens – AI-Powered Resume Intelligence Platform

CareerLens lets users upload a resume, paste a job description, and get an
explainable compatibility score, a list of missing skills, and AI-generated
resume improvement suggestions.

## Status

🚧 Phase 1 (project foundation) complete. See `.kiro` roadmap for upcoming phases.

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
cp .env.example .env   # adjust if needed
./venv/bin/uvicorn app.main:app --reload --port 8000
```

API available at http://localhost:8000, interactive docs at
http://localhost:8000/docs.

### 3. Start the frontend

```bash
cd frontend
npm install
cp .env.example .env   # adjust if needed
npm run dev
```

App available at http://localhost:5173.

### 4. Verify the integration

- `GET http://localhost:8000/health` → `{"status": "ok"}`
- `GET http://localhost:8000/health/db` → `{"status": "ok", "database": "connected"}`
- Opening http://localhost:5173 shows a green "Backend status: online" indicator.

## Testing

```bash
cd backend
./venv/bin/pytest -q
```

## License

MIT
