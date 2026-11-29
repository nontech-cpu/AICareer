# AI Career Platform

End-to-end, zero-hardcoding Career Intelligence & Skill Verification Platform (**Database + Python FastAPI Backend + React/TypeScript Frontend**).

## Key Capabilities
- **Free-First Auth**: Email OTP (`dev_console` in dev, `email_smtp` for free email OTP, pluggable `twilio` / `msg91` / `webhook` SMS in `.env` for production) + Name, Phone & Preferred Language (`en`, `hi`, `hinglish`).
- **Dual Chat-Only Onboarding**: PDF/DOCX Resume Upload OR No-Resume Chat Discovery (1 question at a time, resumable state, zero fabricated facts).
- **Provisional Mathematical Conceptual Baseline**: Independent `Resume Score` vs `Verified Skill Score` updated dynamically as skills are verified.
- **1–5 Star Concept Refinement Menu**: Calibrates challenge difficulty (`4–5★` → `MEDIUM` unique non-internet challenge; `1–2★` → `EASY` foundational challenge).
- **HackerRank-Style Anti-Cheat Coding CLI + Preferred-Language Logic Judge**: Language selector dropdown (DB-configured), paste-blocked code editor, tab-switch/keystroke/time telemetry, isolated sandbox runner, and mandatory **Explain Your Logic & Architecture** evaluation.
- **Dynamic Career Plan & Daily Mock Tests**: Automatically adapts priorities and daily mock schedules from DB Career Knowledge (`knowledge/*.json`) and assessment outcomes.

## Quick Local Run
1. Copy `.env.example` to `.env` (already prepared for local dev; add `LLM_API_KEY` when ready for live Gemini/OpenAI/Groq calls).
2. Load Career Knowledge into DB:
   ```powershell
   backend\.venv\Scripts\python.exe -m app.cli.load_knowledge
   ```
3. (Optional) Create an Admin account:
   ```powershell
   backend\.venv\Scripts\python.exe -m app.cli.bootstrap_admin --email admin@example.com --name "Admin"
   ```
4. Start Backend:
   ```powershell
   cd backend; .venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
   ```
5. Start Frontend:
   ```powershell
   cd frontend; cmd /c "npm run dev"
   ```

## Automated Verification
- Backend: `backend\.venv\Scripts\python.exe -m pytest -v backend/tests`
- Frontend: `cd frontend; cmd /c "npm run typecheck && npm test && npm run build"`
