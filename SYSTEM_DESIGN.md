# AICareer — System Design Findings

> Audit conducted Nov 2026. Owner: Aarav (system design lead).

---

## What's Already Built (Keep)

### Backend
- FastAPI + async SQLAlchemy — correct choice for LLM-heavy async workload
- Clean separation: `adapters/` → `engines/` → `api/v1/` → DB
- 8 engines, each owning one domain: `discovery`, `calibration`, `judge`, `scoring`, `planning`, `sandbox`, `resource_curation`, `document`
- `LLMGateway` pulls prompts from DB (not hardcoded) — versioned, swappable
- DB models: `User`, `OTPChallenge`, `RefreshSession`, `CareerRole`, `ConceptRating`, `AssessmentAttempt`, `ScoreSnapshot`, `CareerPlan`, `PlanTask` — all UUIDs, UTC timestamps, cascade deletes
- Multi-language support (180+ languages), OTP auth (email + SMS adapter slots)
- Anti-cheat telemetry: paste-block, tab-switch, keystroke tracking, isolated sandbox runner
- `AIUsageLog` model in place for cost tracking (not enforced yet)

### Frontend
- 10 pages, properly gated by journey stage: `ONBOARDING → DISCOVERY → REFINE → DASHBOARD → PLAN → VERIFY`
- `Protected` component with `STAGE_RANK` guard — correct flow enforcement
- Landing page positioning is strong: *"Separate what you claim from what you can prove"*

### Product IP (most valuable, survives any stack rewrite)
10 system prompts in `knowledge/system_prompts.json` — versioned, well-engineered:
- `resume_extract` — zero hallucination parser
- `chat_discovery` — multi-stream counselor (not tech-biased)
- `dynamic_refinement_builder` — skill module + sub-concept generator
- `dynamic_work_plan` — personalized study plan generator
- `novel_challenge` — original problem generator (not LeetCode copies)
- `logic_judge` — code + explanation consistency evaluator
- `cross_exam_probe` — Feynman oral examiner
- `cross_exam_judge` — mastery scorer
- `resource_search_spec` + `resource_completeness_audit` — YouTube lecture curator

---

## What's Broken or Risky

### 1. SQLite migration hacks (critical)
`main.py:lifespan` has 60+ lines of `PRAGMA` hacks, manual `CREATE TABLE ... RENAME`, `DROP TABLE IF EXISTS`. Runs on every startup. SQLite-only. Will break on Postgres.

**Fix:** Wire Alembic properly. Baseline current schema. Target Postgres.

### 2. No live LLM provider
`.env.example` says "add LLM_API_KEY when ready." Nothing is live yet.

**Fix:** Wire Claude API. Sonnet for discovery/planning, Haiku for judge calls.

### 3. No background job queue
Long AI operations (study plan generation, full assessment scoring) run synchronously in HTTP request lifecycle. At any real load this blocks responses and risks timeouts.

**Fix:** Add ARQ (Python async job queue using Redis) for heavy AI calls.

### 4. No rate limiting enforcement
`AIUsageLog` model exists but nothing reads it to enforce per-user limits.

**Fix:** Add middleware that checks usage count before allowing LLM calls.

### 5. Video studio is scope creep
`video-studio/` (Remotion, AI-generated YouTube videos) is a separate product embedded in the repo. Adds infra complexity, no ROI for v1.

**Fix:** Remove from scope. Extract to separate repo if pursued later.

---

## Tech Stack Decision

| Layer | Current | Decision |
|---|---|---|
| Backend | FastAPI + Python | Keep — Python is first-class LLM citizen |
| Frontend | React + Vite + TypeScript | Keep |
| Database | SQLite (dev) | Migrate to Postgres immediately |
| LLM | None wired | Claude API (Sonnet + Haiku) |
| Cache / Queue | None | Add Redis (OTP rate limiting + ARQ job queue) |
| Migrations | Startup PRAGMA hacks | Alembic |
| Deployment | Local only | Railway (Postgres + backend + frontend) |

---

## Scaling Concerns (in priority order)

1. **LLM rate limits** — Anthropic throttles concurrent calls. Job queue is mandatory before launch.
2. **LLM cost** — Need per-student cost model. Cache deterministic responses (same skill profile → same study plan).
3. **Postgres connection pooling** — SQLAlchemy pool + pgBouncer at 500+ concurrent users.
4. **Auth token lifecycle** — `RefreshSession` model exists, need to audit rotation in `auth.py`.

The bottleneck will never be FastAPI vs Node. It will always be LLM API rate limits and cost.

---

## Naming

Current: **AICareer** (placeholder, keeping for now)

Candidates when ready to rebrand:
- **Dossier** — already in product's own UI copy ("evidence dossier"), B2B serious
- **Calibr** — matches the calibration concept, B2C friendly
- **Prova** — Italian/Portuguese for "proof" and "test", clean 5-letter domain

Avoid: **Sage** — Sage Group is a FTSE 100 accounting company ($10B+, sage.com). SEO and legal conflict.

---

## Roadmap

### Phase 1 — Make it real
- [ ] Replace `main.py` SQLite hacks with Alembic + Postgres
- [ ] Wire Claude API (`claude-sonnet-4-5` for discovery, `claude-haiku-4-5` for judge)
- [ ] Deploy to Railway (Postgres + backend + frontend)
- [ ] Add Redis + ARQ for async AI job queue
- [ ] Enforce `AIUsageLog` rate limiting

### Phase 2 — B2B unlock
- [ ] `Institution` model — scope students to their college
- [ ] Bulk OTP invite flow for placement batches
- [ ] Admin dashboard for placement officers
- [ ] Per-institution branding

### Phase 3 — Remove
- [ ] Delete `video-studio/` — zero ROI for v1

---

## Ownership

| Area | Owner |
|---|---|
| Application code (Python/FastAPI) | Brother |
| System design + infra decisions | Aarav |
| LLM provider + cost model | Aarav |
| DB migration strategy | Aarav |
| Deployment topology | Aarav |
| Frontend (React/TS) | Either |
