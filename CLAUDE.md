# CLAUDE.md

Guidance for Claude Code when working in this repository.

---

## What This Project Is

A skill verification platform — proves real skills, not just claims. Three-sided marketplace:
- **Student** — chat discovery → self-rated skill map → AI-verified score (paste-blocked tests + Feynman cross-exam)
- **College / School** — Excel roster upload → monitor AI scores by department/year → approve company hiring drives
- **Company** — post JD with skill filters → match verified candidates → send campus drive invites

The core idea: every candidate has two scores — claimed (self-rated 1–5★) and verified (theAIScore). The gap is what matters.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11 + FastAPI + SQLAlchemy async |
| Frontend | React 18 + TypeScript + Vite |
| Database | SQLite (dev) → Postgres (staging/prod) |
| Auth | Email OTP + JWT (access + refresh tokens) |
| AI | LLM gateway — Gemini default, Claude preferred for prod |
| Knowledge | JSON → DB loader (`knowledge/*.json`) |

---

## Repo Structure

```
backend/app/
  api/v1/        ← route handlers
  engines/       ← business logic (discovery, scoring, sandbox, planning, campus, recruiter)
  adapters/      ← external services (LLM, OTP, storage, YouTube)
  db/            ← models, session
  core/          ← config (Pydantic Settings), security (JWT, OTP hashing)
  cli/           ← load_knowledge, bootstrap_admin, seed_demo_1000

frontend/src/
  pages/         ← one file per route (10 pages + 4 portal pages)
  components/    ← Layout, shared UI
  context/       ← AuthContext
  api/           ← API client

knowledge/       ← career_knowledge.json, system_prompts.json, scoring_policies.json
```

---

## Key Decisions Made

- **FastAPI over NestJS** — Python is first-class LLM citizen. All AI SDKs are Python-first.
- **LLM provider** — Gemini in dev (free tier), migrate to Claude (`claude-sonnet-4-5` reasoning, `claude-haiku-4-5` fast) for prod.
- **SQLite → Postgres** — SQLite for local dev only. Alembic migrations not yet wired (P0 backlog item).
- **No video studio** — `video-studio/` (Remotion) is out of scope for v1. Ignore it.
- **Dev branch strategy** — all feature branches cut from `dev`, merge to `dev`, `main` is stable only.

---

## Branch Strategy

```
main   ← stable, production-ready
dev    ← integration branch, all PRs target here
  └── feat/<scope>-<description>
  └── fix/<scope>-<description>
  └── refactor/<scope>-<description>
```

---

## Commit Convention

```
<type>(<scope>): <description>
```

Types: `feat` `fix` `refactor` `perf` `test` `chore` `docs` `ci`

Scopes: `auth` `discover` `verify` `score` `plan` `portal` `sandbox` `llm` `db` `frontend` `infra`

No Co-Authored-By lines in commits.

---

## Local Dev Commands

```bash
# Backend (from /backend)
source .venv/bin/activate
python -m app.cli.load_knowledge   # seed DB from knowledge/*.json
uvicorn app.main:app --reload --port 8000

# Frontend (from /frontend)
npm run dev   # runs on :5173

# Tests
cd backend && pytest -v
cd frontend && npm run typecheck && npm test
```

---

## P0 Blockers (must fix before real users)

1. **Sandbox isolation** — verify `sandbox.py` uses subprocess + hard memory/CPU limits, no network
2. **LLM provider live** — wire Claude API or confirm Gemini key works end-to-end
3. **Alembic migrations** — replace `main.py` SQLite PRAGMA hacks, baseline schema for Postgres
4. **Institution data isolation** — verify every query in `campus_engine.py` filters by `institution_id`

---

## Key Files to Know

| File | Purpose |
|---|---|
| `backend/app/core/config.py` | All settings via Pydantic + `.env` |
| `backend/app/core/security.py` | JWT, OTP hashing, token creation |
| `backend/app/adapters/llm.py` | LLM gateway — all AI calls go through here |
| `backend/app/engines/scoring_engine.py` | Claimed vs verified score logic |
| `backend/app/engines/sandbox.py` | Student code execution — security critical |
| `knowledge/system_prompts.json` | 10 versioned AI prompts — the product IP |
| `BACKLOG.md` | 20 logic gaps, P0–P3 prioritised |
| `ENGINEERING_STANDARDS.md` | Commit rules, coding standards, PR checklist |
| `SYSTEM_DESIGN.md` | Architecture decisions and roadmap |

---

## What Not to Touch

- `video-studio/` — out of scope, ignore
- `.env` — never commit, secrets only via env vars
- `main` branch directly — always PR via `dev`
