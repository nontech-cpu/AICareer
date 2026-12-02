# Engineering Standards

> Living document. Update when a decision changes, not to record history.
> Owner: Aarav (system design lead) + Neerav (backend lead)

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

`auth` `campus` `company` `student` `plan` `assessment` `sandbox` `llm` `db` `frontend` `infra`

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

## 7. What We Don't Do

- No `any` in TypeScript
- No raw SQL strings (use ORM)
- No `exec()` or `eval()` for student code (use subprocess sandbox)
- No secrets in code (use env vars)
- No direct commits to `main`
- No 1,000-line PRs
- No `time.sleep()` in async code (use `asyncio.sleep()`)
- No unbounded DB queries (always add `.limit()` on list endpoints)
