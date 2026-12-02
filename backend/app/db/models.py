import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), index=True)
    phone_e164: Mapped[Optional[str]] = mapped_column(String(32), unique=True, nullable=True, index=True)
    full_name: Mapped[str] = mapped_column(String(200), default="")
    preferred_language: Mapped[str] = mapped_column(String(32), default="en")
    role: Mapped[str] = mapped_column(String(32), default="STUDENT")  # STUDENT | INSTITUTION_ADMIN | RECRUITER | ADMIN
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    learner_segment: Mapped[str] = mapped_column(String(32), default="PERSONAL")  # PERSONAL | COLLEGE_STUDENT | COLLEGE_ALUMNI | SCHOOL_STUDENT
    institution_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("institutions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    cohort_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("cohorts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    company_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("company_workspaces.id", ondelete="SET NULL"), nullable=True, index=True
    )
    roll_number: Mapped[str] = mapped_column(String(64), default="")
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    total_session_seconds: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    profile: Mapped[Optional["StudentProfile"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class Institution(Base):
    __tablename__ = "institutions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200))
    institution_type: Mapped[str] = mapped_column(String(24), default="COLLEGE")  # COLLEGE | SCHOOL
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    city: Mapped[str] = mapped_column(String(120), default="")
    official_domain: Mapped[str] = mapped_column(String(120), default="")
    campus_hiring_mode: Mapped[str] = mapped_column(
        String(40), default="TPO_ROUTED_HIRING"
    )  # TPO_ROUTED_HIRING | PRIVATE_ONLY | OPEN_DIRECT_AFTER_GRADUATION
    seat_limit: Mapped[int] = mapped_column(Integer, default=10000)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Cohort(Base):
    __tablename__ = "cohorts"
    __table_args__ = (
        UniqueConstraint("institution_id", "department_or_stream", "year_or_class", "section", name="uq_inst_cohort"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    institution_id: Mapped[str] = mapped_column(ForeignKey("institutions.id", ondelete="CASCADE"), index=True)
    department_or_stream: Mapped[str] = mapped_column(String(120), default="General")
    year_or_class: Mapped[str] = mapped_column(String(64), default="General")
    section: Mapped[str] = mapped_column(String(32), default="A")
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class RosterImportBatch(Base):
    __tablename__ = "roster_import_batches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    institution_id: Mapped[str] = mapped_column(ForeignKey("institutions.id", ondelete="CASCADE"), index=True)
    uploaded_by_user_id: Mapped[str] = mapped_column(String(36))
    file_name: Mapped[str] = mapped_column(String(255))
    total_rows: Mapped[int] = mapped_column(Integer, default=0)
    created_accounts: Mapped[int] = mapped_column(Integer, default=0)
    linked_accounts: Mapped[int] = mapped_column(Integer, default=0)
    failed_rows: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class CompanyWorkspace(Base):
    __tablename__ = "company_workspaces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    city: Mapped[str] = mapped_column(String(120), default="")
    industry: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class CompanyRequirement(Base):
    __tablename__ = "company_requirements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    company_id: Mapped[str] = mapped_column(ForeignKey("company_workspaces.id", ondelete="CASCADE"), index=True)
    created_by_user_id: Mapped[str] = mapped_column(String(36))
    raw_jd_text: Mapped[str] = mapped_column(Text, default="")
    source_file_name: Mapped[str] = mapped_column(String(255), default="pasted_jd.txt")
    extracted_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    verified_criteria_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    is_verified_by_company: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class CampusDriveInvite(Base):
    __tablename__ = "campus_drive_invites"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    company_id: Mapped[str] = mapped_column(ForeignKey("company_workspaces.id", ondelete="CASCADE"), index=True)
    institution_id: Mapped[str] = mapped_column(ForeignKey("institutions.id", ondelete="CASCADE"), index=True)
    requirement_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("company_requirements.id", ondelete="SET NULL"), nullable=True
    )
    role_title: Mapped[str] = mapped_column(String(200))
    min_ai_score: Mapped[float] = mapped_column(Float, default=65.0)
    eligible_count: Mapped[int] = mapped_column(Integer, default=0)
    message_to_tpo: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(24), default="PENDING")  # PENDING | APPROVED | DECLINED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class OTPChallenge(Base):
    __tablename__ = "otp_challenges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    channel: Mapped[str] = mapped_column(String(24), default="EMAIL")  # EMAIL | SMS
    destination: Mapped[str] = mapped_column(String(255), index=True)
    otp_hash: Mapped[str] = mapped_column(String(128))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    request_ip: Mapped[str] = mapped_column(String(64), default="")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class RefreshSession(Base):
    __tablename__ = "refresh_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(128), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class CareerRole(Base):
    __tablename__ = "career_roles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(150))
    category: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text, default="")
    requires_coding_cli: Mapped[bool] = mapped_column(Boolean, default=True)
    scoring_weights: Mapped[Dict[str, float]] = mapped_column(JSON, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(150))
    domain: Mapped[str] = mapped_column(String(80))
    assessment_mode: Mapped[str] = mapped_column(String(32), default="CODING_CLI")  # CODING_CLI | CASE_RUBRIC
    description: Mapped[str] = mapped_column(Text, default="")
    concepts: Mapped[List[str]] = mapped_column(JSON, default=list)


class RoleSkillRequirement(Base):
    __tablename__ = "role_skill_requirements"
    __table_args__ = (UniqueConstraint("role_id", "skill_id", name="uq_role_skill"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    role_id: Mapped[str] = mapped_column(ForeignKey("career_roles.id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), index=True)
    required_level: Mapped[int] = mapped_column(Integer, default=3)
    importance_weight: Mapped[float] = mapped_column(Float, default=0.25)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True)


class SkillPrerequisite(Base):
    __tablename__ = "skill_prerequisites"
    __table_args__ = (UniqueConstraint("skill_id", "prerequisite_skill_id", name="uq_skill_prereq"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), index=True)
    prerequisite_skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), index=True)


class SupportedLanguage(Base):
    __tablename__ = "supported_languages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(80))
    editor_mode: Mapped[str] = mapped_column(String(40))
    file_extension: Mapped[str] = mapped_column(String(16))
    runner_command: Mapped[List[str]] = mapped_column(JSON, default=list)
    compile_command: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    starter_template: Mapped[str] = mapped_column(Text, default="")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class ScoringPolicy(Base):
    __tablename__ = "scoring_policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    policy_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    config_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class PromptTemplate(Base):
    __tablename__ = "prompt_templates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    prompt_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    system_prompt: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class SystemPreferenceCatalog(Base):
    __tablename__ = "system_preference_catalog"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    catalog_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    items_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    college: Mapped[str] = mapped_column(String(200), default="")
    degree: Mapped[str] = mapped_column(String(150), default="")
    graduation_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    target_role_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("career_roles.id", ondelete="SET NULL"), nullable=True
    )
    career_goals: Mapped[str] = mapped_column(Text, default="")
    interests: Mapped[List[str]] = mapped_column(JSON, default=list)
    onboarding_path: Mapped[str] = mapped_column(String(32), default="UNSET")  # UNSET | RESUME | NO_RESUME
    onboarding_stage: Mapped[str] = mapped_column(String(40), default="AUTH_DONE")
    completeness_pct: Mapped[float] = mapped_column(Float, default=0.0)
    is_profile_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    city: Mapped[str] = mapped_column(String(120), default="")
    willing_to_relocate: Mapped[List[str]] = mapped_column(JSON, default=list)
    experience_years: Mapped[float] = mapped_column(Float, default=0.0)
    work_mode_preference: Mapped[str] = mapped_column(String(24), default="ANY")  # ANY | WFH | WFO | HYBRID
    open_to_hire: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    user: Mapped["User"] = relationship(back_populates="profile")


class ProfileItem(Base):
    __tablename__ = "profile_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("student_profiles.id", ondelete="CASCADE"), index=True)
    item_type: Mapped[str] = mapped_column(String(32))  # EDUCATION | PROJECT | EXPERIENCE | CERTIFICATION | ACHIEVEMENT | ACTIVITY
    title: Mapped[str] = mapped_column(String(200))
    data_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    source: Mapped[str] = mapped_column(String(32), default="USER_MANUAL")  # RESUME_PARSE | CHAT_DISCOVERY | USER_MANUAL
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    confirmation_status: Mapped[str] = mapped_column(String(24), default="UNCONFIRMED")  # UNCONFIRMED | CONFIRMED | EDITED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class StudentSkill(Base):
    __tablename__ = "student_skills"
    __table_args__ = (UniqueConstraint("profile_id", "skill_id", name="uq_profile_skill"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("student_profiles.id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), index=True)
    claimed_level: Mapped[int] = mapped_column(Integer, default=1)
    verified_level: Mapped[float] = mapped_column(Float, default=0.0)
    evidence_status: Mapped[str] = mapped_column(String(32), default="SELF_REPORTED")
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    source: Mapped[str] = mapped_column(String(32), default="USER_MANUAL")
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class UserDynamicSkill(Base):
    __tablename__ = "user_dynamic_skills"
    __table_args__ = (UniqueConstraint("user_id", "skill_slug", name="uq_user_dyn_skill"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    skill_slug: Mapped[str] = mapped_column(String(80), index=True)
    skill_name: Mapped[str] = mapped_column(String(150))
    domain: Mapped[str] = mapped_column(String(80), default="General")
    assessment_mode: Mapped[str] = mapped_column(String(32), default="CASE_RUBRIC")  # CODING_CLI | CASE_RUBRIC
    importance_weight: Mapped[float] = mapped_column(Float, default=0.2)
    rationale: Mapped[str] = mapped_column(Text, default="")
    concepts: Mapped[List[str]] = mapped_column(JSON, default=list)
    linked_catalog_skill_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("skills.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[str] = mapped_column(String(32), default="AI_DYNAMIC")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ConceptRating(Base):
    __tablename__ = "concept_ratings"
    __table_args__ = (UniqueConstraint("user_id", "skill_key", "concept_name", name="uq_user_skill_concept_v2"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    skill_key: Mapped[str] = mapped_column(String(80), index=True)  # dynamic_skill.id or catalog skill.id
    skill_id: Mapped[Optional[str]] = mapped_column(ForeignKey("skills.id", ondelete="SET NULL"), nullable=True, index=True)
    dynamic_skill_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("user_dynamic_skills.id", ondelete="CASCADE"), nullable=True, index=True
    )
    concept_name: Mapped[str] = mapped_column(String(150))
    star_rating: Mapped[int] = mapped_column(Integer, default=1)  # 1..5 stars
    source: Mapped[str] = mapped_column(String(32), default="STAR_MENU")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class ResumeDocument(Base):
    __tablename__ = "resumes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    file_key: Mapped[str] = mapped_column(String(300))
    file_name: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(120))
    raw_text: Mapped[str] = mapped_column(Text, default="")
    analysis_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class DiscoverySession(Base):
    __tablename__ = "discovery_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    mode: Mapped[str] = mapped_column(String(32))  # RESUME_CLARIFICATION | NO_RESUME_CHAT
    status: Mapped[str] = mapped_column(String(24), default="IN_PROGRESS")  # IN_PROGRESS | COMPLETED
    current_step: Mapped[int] = mapped_column(Integer, default=0)
    collected_state_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    pending_questions_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class DiscoveryTurn(Base):
    __tablename__ = "discovery_turns"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("discovery_sessions.id", ondelete="CASCADE"), index=True)
    speaker: Mapped[str] = mapped_column(String(16))  # AI | STUDENT
    message_text: Mapped[str] = mapped_column(Text)
    quick_options: Mapped[List[str]] = mapped_column(JSON, default=list)
    allow_multiple: Mapped[bool] = mapped_column(Boolean, default=True)
    needs_confirmation: Mapped[bool] = mapped_column(Boolean, default=False)
    state_snapshot_before: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    pending_snapshot_before: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ScoreSnapshot(Base):
    __tablename__ = "score_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    target_role_id: Mapped[Optional[str]] = mapped_column(ForeignKey("career_roles.id", ondelete="SET NULL"), nullable=True)
    is_provisional_baseline: Mapped[bool] = mapped_column(Boolean, default=True)
    self_reported_score: Mapped[float] = mapped_column(Float, default=0.0)
    ai_verified_score: Mapped[float] = mapped_column(Float, default=0.0)
    overall_readiness: Mapped[float] = mapped_column(Float, default=0.0)
    resume_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    skill_score: Mapped[float] = mapped_column(Float, default=0.0)
    projects_score: Mapped[float] = mapped_column(Float, default=0.0)
    communication_score: Mapped[float] = mapped_column(Float, default=0.0)
    explanation_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    trigger_reason: Mapped[str] = mapped_column(String(200), default="Initial calculation")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class CareerPlan(Base):
    __tablename__ = "career_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    target_role_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("career_roles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    target_goal_label: Mapped[str] = mapped_column(String(200), default="")
    duration_days: Mapped[int] = mapped_column(Integer, default=90)
    daily_hours: Mapped[float] = mapped_column(Float, default=2.0)
    current_day_index: Mapped[int] = mapped_column(Integer, default=1)
    streak_days: Mapped[int] = mapped_column(Integer, default=0)
    is_timeline_configured: Mapped[bool] = mapped_column(Boolean, default=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    trigger_reason: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class PlanTask(Base):
    __tablename__ = "plan_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    plan_id: Mapped[str] = mapped_column(ForeignKey("career_plans.id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[Optional[str]] = mapped_column(ForeignKey("skills.id", ondelete="SET NULL"), nullable=True, index=True)
    dynamic_skill_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("user_dynamic_skills.id", ondelete="SET NULL"), nullable=True, index=True
    )
    skill_name: Mapped[str] = mapped_column(String(150), default="")
    assessment_mode: Mapped[str] = mapped_column(String(32), default="CASE_RUBRIC")
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    expected_outcome: Mapped[str] = mapped_column(Text)
    estimated_hours: Mapped[float] = mapped_column(Float, default=2.0)
    day_start: Mapped[int] = mapped_column(Integer, default=1)
    day_end: Mapped[int] = mapped_column(Integer, default=14)
    daily_session_goal: Mapped[str] = mapped_column(Text, default="")
    priority_rank: Mapped[int] = mapped_column(Integer, default=1)
    rationale: Mapped[str] = mapped_column(Text)
    dependency_skill_slugs: Mapped[List[str]] = mapped_column(JSON, default=list)
    study_guide_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(24), default="PENDING")  # PENDING | IN_PROGRESS | VERIFIED | COMPLETED
    is_user_customized: Mapped[bool] = mapped_column(Boolean, default=False)
    user_notes: Mapped[str] = mapped_column(Text, default="")


class DailySessionCheckin(Base):
    __tablename__ = "daily_session_checkins"
    __table_args__ = (UniqueConstraint("user_id", "checkin_date", name="uq_user_daily_checkin"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    plan_id: Mapped[str] = mapped_column(ForeignKey("career_plans.id", ondelete="CASCADE"), index=True)
    checkin_date: Mapped[date] = mapped_column(Date, index=True)
    day_number: Mapped[int] = mapped_column(Integer, default=1)
    completed_notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class DailyMockTest(Base):
    __tablename__ = "daily_mock_tests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    plan_id: Mapped[str] = mapped_column(ForeignKey("career_plans.id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[Optional[str]] = mapped_column(ForeignKey("skills.id", ondelete="SET NULL"), nullable=True, index=True)
    dynamic_skill_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("user_dynamic_skills.id", ondelete="SET NULL"), nullable=True, index=True
    )
    skill_name: Mapped[str] = mapped_column(String(150), default="")
    assessment_mode: Mapped[str] = mapped_column(String(32), default="CASE_RUBRIC")
    concept_name: Mapped[str] = mapped_column(String(150))
    difficulty: Mapped[str] = mapped_column(String(24))  # EASY | EASY_MEDIUM | MEDIUM | HARD
    scheduled_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[str] = mapped_column(String(24), default="PENDING")  # PENDING | COMPLETED | SKIPPED
    score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    attempt_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)


class AssessmentAttempt(Base):
    __tablename__ = "assessment_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[Optional[str]] = mapped_column(ForeignKey("skills.id", ondelete="SET NULL"), nullable=True, index=True)
    dynamic_skill_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("user_dynamic_skills.id", ondelete="SET NULL"), nullable=True, index=True
    )
    skill_name: Mapped[str] = mapped_column(String(150), default="")
    concept_name: Mapped[str] = mapped_column(String(150))
    assessment_mode: Mapped[str] = mapped_column(String(32))  # CODING_CLI | CASE_RUBRIC
    difficulty: Mapped[str] = mapped_column(String(24))
    language_slug: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    generated_problem_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    submitted_code: Mapped[str] = mapped_column(Text, default="")
    logic_explanation: Mapped[str] = mapped_column(Text, default="")
    integrity_telemetry_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    execution_result_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    consistency_evaluation_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    cross_exam_turns_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    verification_stage: Mapped[str] = mapped_column(String(32), default="SCENARIO_PENDING")  # SCENARIO_PENDING | CROSS_EXAM_ACTIVE | EVALUATED
    mathematical_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    evidence_awarded: Mapped[str] = mapped_column(String(32), default="EVIDENCE_PENDING")
    status: Mapped[str] = mapped_column(String(24), default="IN_PROGRESS")  # IN_PROGRESS | EVALUATED
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class LearningResource(Base):
    __tablename__ = "learning_resources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    topic_cache_key: Mapped[str] = mapped_column(String(180), index=True)
    skill_slug: Mapped[str] = mapped_column(String(80), index=True)
    topic_keyword: Mapped[str] = mapped_column(String(200), default="")
    language_code: Mapped[str] = mapped_column(String(16), default="en")
    difficulty_band: Mapped[str] = mapped_column(String(32), default="FOUNDATION")
    title: Mapped[str] = mapped_column(String(300))
    channel_name: Mapped[str] = mapped_column(String(180), default="")
    youtube_video_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    external_url: Mapped[str] = mapped_column(String(500))
    provider_type: Mapped[str] = mapped_column(String(32), default="YOUTUBE_EMBED")  # YOUTUBE_EMBED | AFFILIATE_PARTNER | INTERNAL_COURSE
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    completeness_score: Mapped[int] = mapped_column(Integer, default=80)
    covered_subtopics_json: Mapped[List[str]] = mapped_column(JSON, default=list)
    missing_subtopics_json: Mapped[List[str]] = mapped_column(JSON, default=list)
    ai_selection_reason: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class VideoWatchProgress(Base):
    __tablename__ = "video_watch_progress"
    __table_args__ = (UniqueConstraint("user_id", "plan_task_id", "youtube_video_id", name="uq_user_task_video"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    plan_task_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("plan_tasks.id", ondelete="CASCADE"), nullable=True, index=True
    )
    youtube_video_id: Mapped[str] = mapped_column(String(32), index=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    watched_seconds_buckets: Mapped[List[int]] = mapped_column(JSON, default=list)
    unique_watched_seconds: Mapped[int] = mapped_column(Integer, default=0)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class ConceptMastery(Base):
    __tablename__ = "concept_mastery"
    __table_args__ = (UniqueConstraint("user_id", "dynamic_skill_id", "concept_name", name="uq_user_dyn_concept_mastery"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    dynamic_skill_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("user_dynamic_skills.id", ondelete="CASCADE"), nullable=True, index=True
    )
    skill_name: Mapped[str] = mapped_column(String(150), default="")
    concept_name: Mapped[str] = mapped_column(String(150))
    mastery_score: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(24), default="UNVERIFIED")  # UNVERIFIED | ASSESSED | MASTERED
    last_attempt_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class AIUsageLog(Base):
    __tablename__ = "ai_usage_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    feature: Mapped[str] = mapped_column(String(64))
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(80))
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    details_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
