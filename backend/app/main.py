from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1 import admin, assessments, auth, campus, company, dashboard, onboarding, plan, privacy, profile, refine, resources
from app.cli.load_knowledge import load_knowledge_into_db
from app.core.config import get_settings
from app.db.models import Base
from app.db.session import AsyncSessionLocal, engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if settings.DATABASE_URL.startswith("sqlite"):
            # Allow multiple student profiles identified by unique phone_e164 sharing an OTP inbox email
            user_idxs = (await conn.execute(text("PRAGMA index_list(users)"))).fetchall()
            has_unique_email_idx = False
            for idx_row in user_idxs:
                idx_name = idx_row[1]
                is_unique = bool(idx_row[2])
                if is_unique:
                    idx_cols = [c[2] for c in (await conn.execute(text(f"PRAGMA index_info('{idx_name}')"))).fetchall()]
                    if idx_cols == ["email"]:
                        has_unique_email_idx = True
            if has_unique_email_idx:
                await conn.execute(text("PRAGMA foreign_keys = OFF"))
                await conn.execute(
                    text(
                        """
                        CREATE TABLE users_new (
                            id VARCHAR(36) NOT NULL PRIMARY KEY,
                            email VARCHAR(255) NOT NULL,
                            phone_e164 VARCHAR(32) UNIQUE,
                            full_name VARCHAR(200) NOT NULL DEFAULT '',
                            preferred_language VARCHAR(32) NOT NULL DEFAULT 'en',
                            role VARCHAR(32) NOT NULL DEFAULT 'STUDENT',
                            is_active BOOLEAN NOT NULL DEFAULT 1,
                            created_at DATETIME NOT NULL,
                            updated_at DATETIME NOT NULL
                        )
                        """
                    )
                )
                await conn.execute(
                    text(
                        "INSERT INTO users_new (id, email, phone_e164, full_name, preferred_language, role, is_active, created_at, updated_at) "
                        "SELECT id, email, phone_e164, full_name, preferred_language, role, is_active, created_at, updated_at FROM users"
                    )
                )
                await conn.execute(text("DROP TABLE users"))
                await conn.execute(text("ALTER TABLE users_new RENAME TO users"))
                await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_email ON users (email)"))
                await conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_phone_e164 ON users (phone_e164)"))
                await conn.execute(text("PRAGMA foreign_keys = ON"))

            cols = (await conn.execute(text("PRAGMA table_info(discovery_turns)"))).fetchall()
            col_names = {c[1] for c in cols}
            if col_names and "allow_multiple" not in col_names:
                await conn.execute(text("ALTER TABLE discovery_turns ADD COLUMN allow_multiple BOOLEAN DEFAULT 1"))
            if col_names and "state_snapshot_before" not in col_names:
                await conn.execute(text("ALTER TABLE discovery_turns ADD COLUMN state_snapshot_before JSON DEFAULT '{}'"))
                await conn.execute(text("ALTER TABLE discovery_turns ADD COLUMN pending_snapshot_before JSON DEFAULT '[]'"))
            # Upgrade local dev SQLite schema cleanly when dynamic-skill columns were added
            cr_cols = {c[1] for c in (await conn.execute(text("PRAGMA table_info(concept_ratings)"))).fetchall()}
            if cr_cols and "skill_key" not in cr_cols:
                for tbl in ["assessment_attempts", "daily_mock_tests", "plan_tasks", "career_plans", "concept_ratings"]:
                    await conn.execute(text(f"DROP TABLE IF EXISTS {tbl}"))
                await conn.run_sync(Base.metadata.create_all)
            ss_cols = {c[1] for c in (await conn.execute(text("PRAGMA table_info(score_snapshots)"))).fetchall()}
            if ss_cols and "ai_verified_score" not in ss_cols:
                await conn.execute(text("ALTER TABLE score_snapshots ADD COLUMN self_reported_score FLOAT DEFAULT 0.0"))
                await conn.execute(text("ALTER TABLE score_snapshots ADD COLUMN ai_verified_score FLOAT DEFAULT 0.0"))
            cp_cols = {c[1] for c in (await conn.execute(text("PRAGMA table_info(career_plans)"))).fetchall()}
            if cp_cols and "duration_days" not in cp_cols:
                await conn.execute(text("ALTER TABLE career_plans ADD COLUMN duration_days INTEGER DEFAULT 90"))
                await conn.execute(text("ALTER TABLE career_plans ADD COLUMN daily_hours FLOAT DEFAULT 2.0"))
                await conn.execute(text("ALTER TABLE career_plans ADD COLUMN current_day_index INTEGER DEFAULT 1"))
                await conn.execute(text("ALTER TABLE career_plans ADD COLUMN streak_days INTEGER DEFAULT 0"))
                await conn.execute(text("ALTER TABLE career_plans ADD COLUMN is_timeline_configured BOOLEAN DEFAULT 0"))
            pt_cols = {c[1] for c in (await conn.execute(text("PRAGMA table_info(plan_tasks)"))).fetchall()}
            if pt_cols and "day_start" not in pt_cols:
                await conn.execute(text("ALTER TABLE plan_tasks ADD COLUMN day_start INTEGER DEFAULT 1"))
                await conn.execute(text("ALTER TABLE plan_tasks ADD COLUMN day_end INTEGER DEFAULT 14"))
                await conn.execute(text("ALTER TABLE plan_tasks ADD COLUMN daily_session_goal TEXT DEFAULT ''"))
            if pt_cols and "study_guide_json" not in pt_cols:
                await conn.execute(text("ALTER TABLE plan_tasks ADD COLUMN study_guide_json JSON DEFAULT '{}'"))
            aa_cols = {c[1] for c in (await conn.execute(text("PRAGMA table_info(assessment_attempts)"))).fetchall()}
            if aa_cols and "cross_exam_turns_json" not in aa_cols:
                await conn.execute(text("ALTER TABLE assessment_attempts ADD COLUMN cross_exam_turns_json JSON DEFAULT '[]'"))
                await conn.execute(text("ALTER TABLE assessment_attempts ADD COLUMN verification_stage VARCHAR(32) DEFAULT 'SCENARIO_PENDING'"))
            user_cols = {c[1] for c in (await conn.execute(text("PRAGMA table_info(users)"))).fetchall()}
            for col_sql in [
                ("password_hash", "VARCHAR(255)"),
                ("learner_segment", "VARCHAR(32) DEFAULT 'PERSONAL'"),
                ("institution_id", "VARCHAR(36)"),
                ("cohort_id", "VARCHAR(36)"),
                ("company_id", "VARCHAR(36)"),
                ("roll_number", "VARCHAR(64) DEFAULT ''"),
                ("last_login_at", "DATETIME"),
                ("total_session_seconds", "INTEGER DEFAULT 0"),
            ]:
                if user_cols and col_sql[0] not in user_cols:
                    await conn.execute(text(f"ALTER TABLE users ADD COLUMN {col_sql[0]} {col_sql[1]}"))
            sp_cols = {c[1] for c in (await conn.execute(text("PRAGMA table_info(student_profiles)"))).fetchall()}
            for col_sql in [
                ("city", "VARCHAR(120) DEFAULT ''"),
                ("willing_to_relocate", "JSON DEFAULT '[]'"),
                ("experience_years", "FLOAT DEFAULT 0.0"),
                ("work_mode_preference", "VARCHAR(24) DEFAULT 'ANY'"),
                ("open_to_hire", "BOOLEAN DEFAULT 0"),
            ]:
                if sp_cols and col_sql[0] not in sp_cols:
                    await conn.execute(text(f"ALTER TABLE student_profiles ADD COLUMN {col_sql[0]} {col_sql[1]}"))
    async with AsyncSessionLocal() as db:
        knowledge_path = Path(settings.KNOWLEDGE_DIR)
        if knowledge_path.exists():
            await load_knowledge_into_db(db, knowledge_path)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.APP_NAME, version="0.1.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    prefix = settings.API_PREFIX
    app.include_router(auth.router, prefix=prefix)
    app.include_router(onboarding.router, prefix=prefix)
    app.include_router(profile.router, prefix=prefix)
    app.include_router(refine.router, prefix=prefix)
    app.include_router(dashboard.router, prefix=prefix)
    app.include_router(plan.router, prefix=prefix)
    app.include_router(assessments.router, prefix=prefix)
    app.include_router(resources.router, prefix=prefix)
    app.include_router(privacy.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    app.include_router(campus.router, prefix=prefix)
    app.include_router(company.router, prefix=prefix)

    @app.get("/health")
    async def health():
        return {"status": "ok", "env": settings.APP_ENV, "app": settings.APP_NAME}

    return app


app = create_app()
