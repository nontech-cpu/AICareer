# Backlog

> Logic gaps, edge cases, and product decisions to review. Prioritised P0–P3.
> P0 = blocks launch · P1 = first week of users · P2 = first month · P3 = future

---

## P0 — Blocks Launch

### Sandbox not verified as isolated
`sandbox.py` runs student-submitted code. Unconfirmed whether it uses subprocess with hard memory/CPU limits and no network access. If arbitrary code runs in-process, students can read DB credentials.
**Action:** Audit `sandbox.py`. Enforce subprocess + `ulimit` + no outbound network.

### No LLM provider wired
All AI features (discovery, scoring, plan generation, cross-exam) are non-functional until `LLM_API_KEY` is set. Platform cannot be demoed or tested end-to-end.
**Action:** Wire Claude API. Test full student flow once.

### Alembic not wired
Schema changes in production require manual SQL. First Postgres deploy will fail without a migration baseline.
**Action:** Generate Alembic baseline from current models. Remove PRAGMA hacks from `main.py`.

### Institution data isolation unverified
`institution_id` exists on the `User` model but every query must enforce it. Unconfirmed whether college A can accidentally see college B's student data.
**Action:** Audit every query in `campus_engine.py` and `assessments.py` for `institution_id` filter.

---

## P1 — First Week of Users

### OTP expiry during onboarding loses discovery progress
If a student's session expires mid-discovery (5 questions in), their progress may be lost on re-login. The `DiscoverySession` model exists but resumability is unconfirmed.
**Action:** Verify that resuming after re-auth restores `collected_state` exactly.

### Refresh token rotation not confirmed
`RefreshSession` model has `revoked_at` but it's unclear if the old token is invalidated when a new one is issued. If not, stolen refresh tokens remain valid indefinitely.
**Action:** Audit `auth.py` token refresh endpoint for rotation enforcement.

### Duplicate student on roster upload
If the same student email/phone appears in two Excel uploads (re-upload, two batches), the behaviour is undefined. Could create duplicate users or silently fail.
**Action:** Define dedup rule — update existing vs reject vs flag for admin review.

### Assessment idempotency
If a student submits an assessment twice (double-tap, network retry), does the system create two attempts? Score could be recorded twice.
**Action:** Add dedup check on `AssessmentAttempt` by `(user_id, concept_id, started_at window)`.

### Sandbox timeout — attempt fate unclear
If student code times out in the sandbox, it's unclear whether the attempt is marked as failed, refunded, or left in an open state.
**Action:** Sandbox timeout must explicitly mark attempt as `TIMED_OUT` and decrement monthly limit only on clean submissions.

### Cross-exam gibberish input
If a student submits a one-word or nonsense response to a Feynman cross-exam, the judge LLM should still return a low score with feedback — not crash or return a null score.
**Action:** Add minimum response length validation before sending to `cross_exam_judge`. Handle empty/malformed judge response.

### Rate limiting not enforced
`OTP_RATE_LIMIT_PER_HOUR=10` exists in config but nothing enforces it at the HTTP layer. Auth endpoints are open to brute-force and OTP bombing.
**Action:** Add `slowapi` middleware on `/auth/request-otp` and `/auth/verify-otp`.

### Discovery chat replies are slow
Measured from `ai_usage_logs` (2026-12-04): `chat_discovery` averages 4.1s per reply (1.7–11.3s), `resume_extract` 4.6s, `dynamic_refinement_builder` 10.7s. Discovery is the first thing a student sees.
**Action:** Profile one turn end to end. Candidates: stream the reply instead of awaiting full JSON, avoid the sequential model-fallback chain and the extra "deepen" retry call in `discovery_engine.py`, trim the per-turn payload (history + `_resume_facts`).

### Discovery chat input not cleared on send
The typed answer stays in the input box while "Sending…" shows, so it looks like nothing happened.
**Action:** On send, clear the input and show the answer as a sent bubble immediately; restore it only if the request fails.

### Discovery chat loading state and visual design feel flat
"Analyzing your answer…" is a static card with a spinner, and the chat UI overall looks plain compared with modern interactive chats.
**Action:** Add transitions and live feedback (sent-bubble animation, typing indicator, staged status text, message fade-in, streamed text once replies stream) and a visual design pass on `ChatDiscoveryPage.tsx`.

### DB held open during LLM calls ("database is locked")
Seen in dev (2026-12-04): a request keeps its DB session and transaction open while awaiting a multi-second LLM call, so concurrent writes (e.g. `/auth/session-ping`) fail with `sqlite3.OperationalError: database is locked` and return 500. On Postgres the same pattern would tie up pool connections under load.
**Action:** Don't hold a write transaction across LLM calls: read what's needed, call the LLM, then open a short transaction to write. Short-term for SQLite dev: enable WAL mode and a `busy_timeout`.

---

## P2 — First Month

### Study plan not recalculated on duration change
If a student generates a 90-day plan then changes their timeline to 30 days, it's unclear whether the plan is recalculated or just truncated. Truncation would leave the most important topics at the end cut off.
**Action:** Plan regeneration must rebalance task distribution across new `duration_days`.

### Score snapshot timing undefined
`ScoreSnapshot` model exists but it's unclear when snapshots are taken — after every assessment, at day boundaries, or manually triggered. Without consistent snapshot timing, score history graphs will be misleading.
**Action:** Define snapshot policy: take on every verified assessment completion + on plan day rollover.

### Alumni cohort — what students see after graduation
When a cohort is archived via `/campus/cohorts/{id}/archive-alumni`, the students' `learner_segment` changes to `COLLEGE_ALUMNI` and `open_to_hire` is set to true. But the student-facing UI likely still shows their old college dashboard context.
**Action:** Add alumni-specific journey state and dashboard view.

### LLM cost tracking not enforced
`AIUsageLog` model exists and records calls, but nothing reads it to enforce `FREE_MONTHLY_ASSESSMENT_LIMIT=25`. Students can exceed the limit without consequence.
**Action:** Add pre-call check in `LLMGateway.generate_json` that queries `AIUsageLog` count for the current billing period.

### No background job queue
LLM-heavy operations (study plan generation ~8s, full assessment scoring ~12s) run synchronously in the HTTP request lifecycle. At 50 concurrent students this will cause timeouts.
**Action:** Add ARQ + Redis. Move `plan.generate`, `assessments.score`, `resources.curate` to background jobs.

### Multi-device session handling undefined
A student can be logged in on their phone and laptop simultaneously. If a refresh token is used on one device, the other device's session behaviour is undefined.
**Action:** Decide policy: allow multi-device (keep all sessions valid) or single-device (revoke others on new login). Implement accordingly.

### Campus drive invite expiry
If a company sends a drive invite to an institution and the TPO never responds, the invite sits open indefinitely. Companies have no way to know if the invite was seen.
**Action:** Add `expires_at` to `CampusDriveInvite`. Auto-decline after 7 days. Notify company on expiry.

---

## P3 — Future

### Score gaming via repeated low-stakes attempts
A student could game the system by submitting many easy assessments to inflate their verified score without tackling hard concepts.
**Action:** Weight score by concept difficulty. `4-5★` verified concepts should contribute more to `theAIScore` than `1-2★` ones.

### YouTube lecture completeness not enforced client-side
`MIN_VIDEO_WATCH_RATIO=0.85` exists in config but watch ratio is likely self-reported from the frontend. A student could skip the video and claim they watched it.
**Action:** Use YouTube iframe API events to track actual watch time server-side before unlocking the next task.

### No notification system
Students have no way to know when a company has invited their institution for a drive, or when their plan task is due.
**Action:** Add in-app notification model. Email notifications via SMTP for drive invites (TPO) and daily plan reminders (student).

### Recruiter cannot shortlist across institutions
A company recruiter can send drive invites but cannot build a shortlist of specific students across multiple institutions for a direct hire.
**Action:** Add `Shortlist` model — recruiter saves student profiles with verified scores above their `min_ai_score` threshold.

### No feedback loop on AI-generated challenges
If a challenge is factually wrong or irrelevant to the concept, students have no way to flag it. Bad challenges silently damage the score.
**Action:** Add a "flag this challenge" option. Flagged challenges go to admin review before being retired from the pool.
