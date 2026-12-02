# AICareer

> Prove real skills. Not just claim them.

A skill verification platform that separates what candidates say from what they can actually do — built for students, colleges, schools, and companies.

---

## What It Does

| User | What they get |
|---|---|
| **Student** | Chat-based discovery → self-rated skill map → AI-verified score via paste-blocked tests + Feynman cross-exam |
| **College / School** | Upload student batch via Excel → monitor verified AI scores by department, year, section → approve company hiring drives |
| **Company** | Post job requirements with skill filters → match against verified candidates → send campus drive invites to institutions |

The core idea: every candidate has two scores — what they claim, and what they've proven. The gap is what matters.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11 + FastAPI + SQLAlchemy (async) |
| Frontend | React 18 + TypeScript + Vite |
| Database | SQLite (dev) → Postgres (staging/prod) |
| Auth | Email OTP + JWT (access + refresh) |
| AI | LLM gateway (Claude / Gemini / OpenAI — configurable) |
| Knowledge | JSON → DB loader (`knowledge/*.json`) |

---

## Local Setup

### Prerequisites
- Python 3.11+
- Node 18+
- Git

### Backend

```bash
cd backend
python -m venv .venv

# Mac/Linux
source .venv/bin/activate

# Windows
.venv\Scripts\activate

pip install -e ".[dev]"
cp ../.env.example ../.env   # add LLM_API_KEY when ready
python -m app.cli.load_knowledge
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev   # runs on http://localhost:5173
```

### (Optional) Create admin account

```bash
python -m app.cli.bootstrap_admin --email admin@example.com --name "Admin"
```

---

## Running Tests

```bash
# Backend
cd backend && pytest -v

# Frontend
cd frontend && npm run typecheck && npm test && npm run build
```

---

## Project Structure

```
backend/
  app/
    api/v1/        ← route handlers (auth, discover, verify, portal, plan)
    engines/       ← business logic (discovery, scoring, sandbox, planning)
    adapters/      ← external services (LLM, OTP, storage, YouTube)
    db/            ← models, session, migrations
    core/          ← config, security
    cli/           ← seed scripts, knowledge loader
  tests/

frontend/
  src/
    pages/         ← one file per route
    components/    ← shared UI
    context/       ← auth state
    api/           ← API client functions

knowledge/         ← career roles, skills, system prompts (JSON → DB)
```

---

## Key Documents

- [`ENGINEERING_STANDARDS.md`](./ENGINEERING_STANDARDS.md) — commit conventions, coding rules, testing strategy, pre-launch hardening checklist
- [`SYSTEM_DESIGN.md`](./SYSTEM_DESIGN.md) — architecture decisions, tech stack rationale, roadmap

---

## Environment Variables

Copy `.env.example` to `.env`. Key variables:

```env
APP_ENV=development          # development | staging | production
DATABASE_URL=sqlite+aiosqlite:///./data/ai_career.db
JWT_SECRET_KEY=              # 32+ char random string
LLM_PROVIDER=gemini          # gemini | openai | openai_compatible
LLM_API_KEY=                 # your API key
OTP_PROVIDER=dev_console     # dev_console | email_smtp | msg91
```

See `.env.example` for the full list.
