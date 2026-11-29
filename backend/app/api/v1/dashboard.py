from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import EngineContainer, get_current_user, get_engines
from app.db.models import (
    AssessmentAttempt,
    CareerPlan,
    CareerRole,
    ConceptMastery,
    ConceptRating,
    DailyMockTest,
    DiscoverySession,
    ProfileItem,
    ScoreSnapshot,
    StudentProfile,
    User,
    UserDynamicSkill,
)
from app.db.session import get_db

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("")
async def get_dashboard(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one()
    snapshots = (
        await db.execute(
            select(ScoreSnapshot).where(ScoreSnapshot.user_id == user.id).order_by(ScoreSnapshot.created_at.desc())
        )
    ).scalars().all()

    needs_recompute = not snapshots
    if snapshots:
        expl = snapshots[0].explanation_json or {}
        sb = expl.get("skill_breakdown") or []
        if "candidate_score_label" not in expl or (sb and "verified_score" not in sb[0]):
            needs_recompute = True

    if needs_recompute:
        snap = await engines.scoring.recompute_and_save(
            db, user_id=user.id, trigger_reason="Synced Dual-Score baseline"
        )
        await db.commit()
        snapshots = [snap] + snapshots

    latest = snapshots[0]
    roles = (await db.execute(select(CareerRole).where(CareerRole.is_active == True))).scalars().all()  # noqa: E712
    target_role = next((r for r in roles if r.id == profile.target_role_id), None)

    dyn_skills = (
        await db.execute(select(UserDynamicSkill).where(UserDynamicSkill.user_id == user.id))
    ).scalars().all()
    ratings = (await db.execute(select(ConceptRating).where(ConceptRating.user_id == user.id))).scalars().all()
    session = (
        await db.execute(
            select(DiscoverySession)
            .where(DiscoverySession.user_id == user.id)
            .order_by(DiscoverySession.created_at.desc())
        )
    ).scalars().first()
    items = (await db.execute(select(ProfileItem).where(ProfileItem.profile_id == profile.id))).scalars().all()
    active_plan = (
        await db.execute(
            select(CareerPlan).where(CareerPlan.user_id == user.id, CareerPlan.is_active == True)  # noqa: E712
        )
    ).scalars().first()

    collected = dict(session.collected_state_json or {}) if session else {}
    clean_collected = {k: v for k, v in collected.items() if not k.startswith("_") and v}

    first_name = (user.full_name.strip().split()[0] if user.full_name and user.full_name.strip() else "Your")
    candidate_score_label = latest.explanation_json.get("candidate_score_label") or f"{first_name}Score"

    return {
        "target_role": {
            "id": target_role.id,
            "slug": target_role.slug,
            "title": target_role.title,
            "requires_coding_cli": target_role.requires_coding_cli,
        }
        if target_role
        else None,
        "extracted_insights": {
            "full_name": user.full_name,
            "preferred_language": user.preferred_language,
            "college_or_class": profile.college or str(clean_collected.get("education_or_class", "")),
            "degree": profile.degree,
            "target_goal": (
                str(clean_collected.get("career_goals", "") or clean_collected.get("target_goal", "") or clean_collected.get("target_role_title", ""))
                or profile.career_goals
                or (target_role.title if target_role else "")
            ),
            "interests": profile.interests,
            "discovery_memory": clean_collected,
            "confirmed_items": [{"type": i.item_type, "title": i.title, "source": i.source} for i in items],
        },
        "dual_scores": {
            "candidate_score_label": candidate_score_label,
            "self_reported_score": latest.self_reported_score,
            "ai_score_label": "theAIScore",
            "ai_verified_score": latest.ai_verified_score,
            "consistency_pct": latest.explanation_json.get("consistency_pct", 0.0),
            "checkin_count": latest.explanation_json.get("checkin_count", 0),
        },
        "timeline_summary": {
            "is_timeline_configured": active_plan.is_timeline_configured if active_plan else False,
            "duration_days": active_plan.duration_days if active_plan else 90,
            "current_day_index": active_plan.current_day_index if active_plan else 1,
            "streak_days": active_plan.streak_days if active_plan else 0,
        },
        "latest_score": {
            "id": latest.id,
            "is_provisional_baseline": latest.is_provisional_baseline,
            "self_reported_score": latest.self_reported_score,
            "ai_verified_score": latest.ai_verified_score,
            "overall_readiness": latest.ai_verified_score,
            "resume_score": latest.resume_score,
            "skill_score": latest.skill_score,
            "projects_score": latest.projects_score,
            "communication_score": latest.communication_score,
            "explanation": latest.explanation_json,
            "trigger_reason": latest.trigger_reason,
            "created_at": latest.created_at.isoformat(),
        },
        "progress_history": [
            {
                "id": s.id,
                "self_reported_score": s.self_reported_score,
                "ai_verified_score": s.ai_verified_score,
                "overall_readiness": s.ai_verified_score,
                "skill_score": s.skill_score,
                "resume_score": s.resume_score,
                "communication_score": s.communication_score,
                "trigger_reason": s.trigger_reason,
                "is_provisional_baseline": s.is_provisional_baseline,
                "created_at": s.created_at.isoformat(),
            }
            for s in reversed(snapshots[:12])
        ],
        "dynamic_skills": [
            {
                "skill_id": ds.id,
                "skill_name": ds.skill_name,
                "domain": ds.domain,
                "assessment_mode": ds.assessment_mode,
                "concepts": ds.concepts,
            }
            for ds in dyn_skills
        ],
        "concept_ratings_count": len(ratings),
        "recent_assessments": [
            {
                "id": a.id,
                "skill_name": a.skill_name,
                "concept_name": a.concept_name,
                "assessment_mode": a.assessment_mode,
                "difficulty": a.difficulty,
                "language_slug": a.language_slug,
                "status": a.status,
                "verification_stage": a.verification_stage,
                "mathematical_score": a.mathematical_score,
                "evidence_awarded": a.evidence_awarded,
                "submitted_answer": (a.submitted_code or "")[:400],
                "logic_explanation": (a.logic_explanation or "")[:400],
                "feedback": (a.consistency_evaluation_json or {}).get("feedback_in_preferred_language", ""),
                "copy_risk_flag": (a.consistency_evaluation_json or {}).get("copy_risk_flag", "LOW"),
                "cross_exam_turns": a.cross_exam_turns_json or [],
                "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            }
            for a in (
                await db.execute(
                    select(AssessmentAttempt)
                    .where(AssessmentAttempt.user_id == user.id)
                    .order_by(AssessmentAttempt.started_at.desc())
                    .limit(12)
                )
            ).scalars().all()
        ],
        "concept_mastery": [
            {
                "skill_name": cm.skill_name,
                "concept_name": cm.concept_name,
                "mastery_score": cm.mastery_score,
                "status": cm.status,
                "updated_at": cm.updated_at.isoformat(),
            }
            for cm in (
                await db.execute(
                    select(ConceptMastery)
                    .where(ConceptMastery.user_id == user.id)
                    .order_by(ConceptMastery.updated_at.desc())
                    .limit(20)
                )
            ).scalars().all()
        ],
        "daily_mocks": [
            {
                "id": m.id,
                "skill_id": m.dynamic_skill_id or m.skill_id,
                "skill_name": m.skill_name,
                "concept_name": m.concept_name,
                "difficulty": m.difficulty,
                "scheduled_date": m.scheduled_date.isoformat(),
                "status": m.status,
                "score": m.score,
            }
            for m in (
                await db.execute(
                    select(DailyMockTest)
                    .where(DailyMockTest.user_id == user.id)
                    .order_by(DailyMockTest.scheduled_date.desc())
                    .limit(10)
                )
            ).scalars().all()
        ],
        "available_roles": [{"id": r.id, "slug": r.slug, "title": r.title, "category": r.category} for r in roles],
    }
