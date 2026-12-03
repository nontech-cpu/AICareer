# Engineering Standards

> Living document. Update when a decision changes, not to record history.

---

## 1. Commit Strategy — Conventional Commits

Every commit must follow this format:

```
<type>(<scope>): <short description>

[optional body — why, not what]
[optional footer — breaking changes, issue refs]
```

### Types

| Type | When to use |
|---|---|
| `feat` | New feature or capability |
| `fix` | Bug fix |
| `refactor` | Code change that neither fixes a bug nor adds a feature |
| `perf` | Performance improvement |
| `test` | Adding or fixing tests |
| `chore` | Tooling, deps, config — no production code change |
| `docs` | Documentation only |
| `ci` | CI/CD pipeline changes |
| `revert` | Reverting a previous commit |

### Scopes (this project)

`auth` `discover` `verify` `score` `plan` `portal` `sandbox` `llm` `db` `frontend` `infra`

| Scope | Covers |
|---|---|
| `auth` | OTP, JWT, sessions |
| `discover` | Onboarding, chat discovery, profile building |
| `verify` | Skill assessment, cross-exam, anti-cheat |
| `score` | AI score computation, calibration, snapshots |
| `plan` | Study plan generation, daily tasks, mock tests |
| `portal` | College, school, company dashboards |
| `sandbox` | Code execution engine |
| `llm` | Prompt management, LLM gateway, provider config |
| `db` | Models, migrations, session |
| `frontend` | React components, pages, API client |
| `infra` | Deployment, env config, CI/CD |

### Examples

```
feat(campus): add Excel roster bulk upload with cohort grouping

fix(auth): prevent OTP reuse after consumption

refactor(llm): extract prompt versioning into separate loader

perf(assessment): cache study plan JSON for identical skill profiles

chore(deps): upgrade SQLAlchemy to 2.0.36

test(sandbox): add resource limit edge cases for Python submissions
```

### Rules

- Subject line max 72 characters
- Use imperative mood: "add", "fix", "remove" — not "added", "fixes", "removing"
- Never commit directly to `main` — always PR from a branch
- One logical change per commit — don't bundle unrelated fixes
- **No 6,000-line commits.** If a PR diff is over 400 lines, split it.

---

## 2. Branch Strategy

```
main              ← always deployable, protected
├── feat/campus-analytics
├── feat/llm-claude-integration
├── fix/sandbox-resource-limits
├── refactor/alembic-migrations
└── chore/rate-limiting
```

### Rules

- Branch from `main`, PR back to `main`
- Branch name: `<type>/<short-kebab-description>`
- Delete branch after merge
- Rebase before opening PR — no merge commits in feature branches
- PR requires at least one review before merge (once team > 1)

---

## 3. Coding Best Practices

### Python (Backend)

**Naming**
```python
# Variables and functions — snake_case
user_score = 0.0
async def compute_ai_score(user_id: str) -> float: ...

# Classes — PascalCase
class CampusEngine: ...

# Constants — SCREAMING_SNAKE_CASE
MAX_RESUME_SIZE_MB = 5
```

**Type hints — mandatory everywhere**
```python
# Always annotate function signatures
async def get_user(db: AsyncSession, user_id: str) -> Optional[User]: ...

# Never use Any unless absolutely unavoidable
# Never use Dict/List without type params (use dict[str, str], list[str])
```

**Async — always async in this codebase**
```python
# Every DB call must be awaited
result = await db.execute(select(User).where(User.id == user_id))

# Every LLM call must be awaited
response = await llm_gateway.generate_json(...)

# Never use requests (sync). Always httpx.AsyncClient
async with httpx.AsyncClient() as client:
    response = await client.post(url, json=payload)
```

**Error handling — explicit, not broad**
```python
# Bad — swallows everything
try:
    result = await risky_operation()
except Exception:
    pass

# Good — handle what you know, let the rest propagate
try:
    result = await risky_operation()
except ValueError as exc:
    raise HTTPException(status_code=400, detail=str(exc)) from exc
except httpx.TimeoutException:
    raise HTTPException(status_code=504, detail="LLM timeout")
```

**DB queries — always use ORM, never raw strings**
```python
# Bad
await db.execute(text(f"SELECT * FROM users WHERE id = '{user_id}'"))

# Good
await db.execute(select(User).where(User.id == user_id))
```

**Functions — one responsibility**
- If a function does more than one thing, split it
- If a function is longer than 40 lines, question it
- Pure functions (no side effects) wherever possible

### TypeScript (Frontend)

**Naming**
```typescript
// Components — PascalCase
function CampusDashboardPage() {}

// Hooks — camelCase with use prefix
function useStudentAnalytics() {}

// Constants — SCREAMING_SNAKE_CASE
const MAX_UPLOAD_SIZE_MB = 5

// Types/Interfaces — PascalCase
interface StudentScore { ... }
```

**Types — strict, no escape hatches**
```typescript
// Never
const data: any = response.data
// @ts-ignore

// Always
const data: StudentScore = response.data
```

**API calls — always in a dedicated file, never inline**
```typescript
// Bad — fetch inside component
const res = await fetch('/api/v1/campus/analytics')

// Good — in api/client.ts or api/campus.ts
export async function getCampusAnalytics(params: AnalyticsParams): Promise<AnalyticsResponse> {
  return apiClient.get('/campus/analytics', { params })
}
```

**Component size — if it's over 200 lines, split it**

---

## 4. Logic Handling & Edge Cases

### The Four Questions (run on every non-trivial piece of logic)

1. **What if the input is null/empty/malformed?** — validate at the boundary
2. **What if the external service (LLM, DB, YouTube API) is down?** — explicit error, not a crash
3. **What if the user retries the same operation?** — idempotent operations, dedup by UUID
4. **What if this runs for 1,000 users simultaneously?** — no unbounded loops, no N+1 queries

### Validation — at trust boundaries only

```python
# Trust boundary = anything coming from outside (HTTP request, file upload, LLM response)
# Validate there. Everywhere else, trust your own code.

# API endpoint — validate input
class RosterUploadPayload(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    
# LLM response — always validate structure before using
parsed = _parse_json_lenient(raw_llm_response)
if "skills" not in parsed:
    raise ValueError("LLM response missing required 'skills' field")
```

### N+1 Query Rule

```python
# Bad — N+1: one query per student
students = (await db.execute(select(User).where(...))).scalars().all()
for student in students:
    profile = await db.execute(select(StudentProfile).where(StudentProfile.user_id == student.id))

# Good — one query with join
students = (
    await db.execute(
        select(User, StudentProfile)
        .join(StudentProfile, StudentProfile.user_id == User.id, isouter=True)
        .where(...)
    )
).all()
```

### LLM Response Handling

LLM calls can return: malformed JSON, missing fields, hallucinated values, timeouts.

```python
# Every LLM call must handle all four
try:
    raw = await llm_gateway.generate_json(...)
except LLMNotConfiguredError:
    raise HTTPException(503, "AI service not configured")
except httpx.TimeoutException:
    raise HTTPException(504, "AI response timeout — try again")
except json.JSONDecodeError:
    raise HTTPException(502, "AI returned malformed response")

# Then validate structure
if not raw.get("plan_tasks"):
    raise HTTPException(502, "AI response missing plan — regenerating")
```

### Sandbox (Critical)

Student-submitted code runs in `sandbox.py`. Rules:
- Always subprocess, never `exec()` or `eval()` in-process
- Hard CPU time limit (5s max, matches `SANDBOX_TIMEOUT_SECONDS`)
- Hard memory limit via `ulimit` or `resource` module
- No network access — block outbound connections
- No filesystem access outside sandbox work dir
- Kill process group on timeout, not just the process

---

## 5. UI/UX Standards

### Design Principles

1. **Show state, not spinners** — user should always know what's happening
2. **Fail gracefully** — a broken AI call shows a message, not a blank screen
3. **Progressive disclosure** — don't show all options at once, guide step by step (the journey stage gate already does this)
4. **Mobile-first** — primary users (students) are on phones

### Component Rules

```typescript
// Every page must handle three states
function CampusDashboardPage() {
  if (loading) return <LoadingState />           // skeleton, not spinner
  if (error) return <ErrorState message={...} /> // actionable message
  return <ActualContent />
}

// Never show raw error messages to users
// Bad
<p>{error.message}</p>

// Good
<p>Unable to load analytics. Try refreshing.</p>
```

### Forms

- Validate on submit, not on every keystroke (except password strength)
- Disable submit button while request is in-flight
- Show field-level errors inline, not in a toast
- File uploads show progress, not just a spinner

### Loading States

- Use skeleton screens (content-shaped placeholders) not generic spinners
- If an operation takes >2s, show progress or estimated time
- LLM operations (plan generation, assessment) always show step-by-step progress

### Accessibility Basics

- All interactive elements reachable by keyboard
- All images have `alt` text
- Color is never the only indicator of state (use icon + color)
- Error messages are associated with their input (`aria-describedby`)

---

## 6. PR Checklist

Before opening a PR, verify:

- [ ] Conventional commit messages on all commits
- [ ] No `console.log` or `print()` debug statements left in
- [ ] No hardcoded strings that belong in config/env
- [ ] LLM calls have timeout and error handling
- [ ] New DB queries don't introduce N+1
- [ ] New API endpoints have input validation
- [ ] `tsc --noEmit` passes (frontend)
- [ ] `pytest backend/tests` passes (backend)
- [ ] PR description explains WHY, not just what changed

---

## 7. Testing Strategy

### What to test

**Test the logic, not the framework.** FastAPI routing works — don't test it. Pydantic validation works — don't test it. Test what your code does with inputs and outputs.

| Layer | What to test | What to skip |
|---|---|---|
| Engines | Input → output correctness, edge cases | Internal helper functions |
| API endpoints | Auth guards, input rejection, response shape | Framework routing |
| Sandbox | Code execution limits, timeout, bad input | Python interpreter itself |
| Scoring | Score computation accuracy, edge inputs | DB read/write |
| LLM calls | Mock at the gateway level, test downstream logic | Actual LLM responses |

### Rules

- **Never mock the DB in integration tests** — use a real SQLite test DB, same schema as prod
- **Always mock LLM calls** — real API calls in tests are slow, flaky, and cost money. Mock `LLMGateway.generate_json` to return fixture JSON
- **Test failure paths, not just happy paths** — what happens when LLM returns malformed JSON? When sandbox times out? When DB is unavailable?
- One test file per engine/router: `test_scoring_engine.py`, `test_sandbox.py`, `test_auth.py`
- Test names describe the scenario: `test_score_drops_when_cross_exam_fails`, not `test_score_1`

### Minimum coverage before launch

- [ ] Auth — OTP flow, token refresh, invalid token rejection
- [ ] Sandbox — timeout enforcement, memory limit, no network access
- [ ] Scoring — claimed vs verified score delta, edge inputs (all zeros, all fives)
- [ ] Portal — institution scoping (college A cannot see college B's students)
- [ ] LLM gateway — malformed response handling, timeout handling

### Frontend

- No unit tests on components — visual correctness requires the browser
- Test API client functions if they transform data before sending
- E2E tests (Playwright) for the critical path only: sign-in → discovery → score → plan

---

## 8. Environment Setup

### Local dev (first time)

```bash
# Backend
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp ../.env.example ../.env       # then add LLM_API_KEY
python -m app.cli.load_knowledge
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev                      # runs on :5173
```

### Environment variables

| `APP_ENV` | Purpose | LLM | OTP | DB |
|---|---|---|---|---|
| `development` | Local dev | Optional (fallback mode) | `dev_console` | SQLite |
| `staging` | Pre-prod on Railway | Required | `email_smtp` | Postgres |
| `production` | Live | Required | `email_smtp` or `msg91` | Postgres |

### Switching LLM provider to Claude

```env
LLM_PROVIDER=openai_compatible
LLM_API_KEY=your-anthropic-key
LLM_BASE_URL=https://api.anthropic.com/v1
LLM_FAST_MODEL=claude-haiku-4-5
LLM_REASONING_MODEL=claude-sonnet-4-5
```

### Never commit to `.env`

`.env` is in `.gitignore`. All secrets go through Railway environment variables in staging/prod. The only file committed is `.env.example` with placeholder values.

---

## 9. Project Hardening (Pre-Launch)

These must be done before any real users touch the platform. Not optional.

### Critical (blocks launch)

- [ ] **Alembic migrations** — replace `main.py` SQLite PRAGMA hacks with proper Alembic. Baseline current schema. Target Postgres on Railway.
- [ ] **Sandbox isolation audit** — verify `sandbox.py` uses subprocess with hard memory + CPU limits, no network, no filesystem access outside work dir. If not, fix before launch.
- [ ] **LLM provider live** — wire Claude API (`claude-sonnet-4-5` reasoning, `claude-haiku-4-5` fast). No real users until AI calls actually work.
- [ ] **Postgres on Railway** — SQLite is dev-only. Any persistent data needs Postgres before onboarding real users.

### High (fix within first week of users)

- [ ] **API rate limiting** — add `slowapi` middleware. At minimum: 10 OTP requests/hour per IP, 25 LLM calls/month per user (config already has `FREE_MONTHLY_ASSESSMENT_LIMIT`).
- [ ] **Background job queue** — add ARQ + Redis for LLM-heavy operations (study plan generation, full assessment scoring). Sync HTTP calls will timeout under load.
- [ ] **Structured logging** — add `structlog`. Every LLM call, every assessment, every score change should be a structured log event with `user_id`, `feature`, `duration_ms`.
- [ ] **Error tracking** — add Sentry. One line in `main.py`. Catches every unhandled exception in prod with full context.

### Medium (before scaling)

- [ ] **Institution data isolation** — verify at the DB query level that college A cannot access college B's student data. The model has `institution_id` but every query must enforce it.
- [ ] **LLM cost tracking** — `AIUsageLog` model exists. Wire it so every LLM call records `tokens_in`, `tokens_out`, `model`, `feature`, `user_id`. Without this you're flying blind on cost.
- [ ] **Postgres connection pooling** — add pgBouncer or use SQLAlchemy pool config. Default pool size won't survive 500+ concurrent users.
- [ ] **Redis caching** — cache study plan JSON for identical skill profiles. Same profile → same plan 90% of the time. No reason to call the LLM twice.

---

## 10. What We Don't Do

- No `any` in TypeScript
- No raw SQL strings (use ORM)
- No `exec()` or `eval()` for student code (use subprocess sandbox)
- No secrets in code (use env vars)
- No direct commits to `main`
- No 1,000-line PRs
- No `time.sleep()` in async code (use `asyncio.sleep()`)
- No unbounded DB queries (always add `.limit()` on list endpoints)
