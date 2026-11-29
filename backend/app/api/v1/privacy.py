from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import EngineContainer, get_current_user, get_engines
from app.db.models import (
    AssessmentAttempt,
    AuditLog,
    CareerPlan,
    ConceptRating,
    ProfileItem,
    ResumeDocument,
    ScoreSnapshot,
    StudentProfile,
    StudentSkill,
    User,
)
from app.db.session import get_db

router = APIRouter(prefix="/privacy", tags=["privacy"])


@router.get("/export")
async def export_my_data(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one_or_none()
    items = (
        await db.execute(select(ProfileItem).where(ProfileItem.profile_id == profile.id))
    ).scalars().all() if profile else []
    skills = (
        await db.execute(select(StudentSkill).where(StudentSkill.profile_id == profile.id))
    ).scalars().all() if profile else []
    ratings = (await db.execute(select(ConceptRating).where(ConceptRating.user_id == user.id))).scalars().all()
    scores = (await db.execute(select(ScoreSnapshot).where(ScoreSnapshot.user_id == user.id))).scalars().all()
    plans = (await db.execute(select(CareerPlan).where(CareerPlan.user_id == user.id))).scalars().all()
    attempts = (await db.execute(select(AssessmentAttempt).where(AssessmentAttempt.user_id == user.id))).scalars().all()

    db.add(AuditLog(user_id=user.id, action="DATA_EXPORTED", details_json={}))
    await db.commit()

    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "phone": user.phone_e164,
            "full_name": user.full_name,
            "preferred_language": user.preferred_language,
        },
        "profile_items": [{"type": i.item_type, "title": i.title, "source": i.source, "data": i.data_json} for i in items],
        "skills": [{"skill_id": s.skill_id, "evidence_status": s.evidence_status, "verified_level": s.verified_level} for s in skills],
        "concept_ratings": [{"skill_id": r.skill_id, "concept": r.concept_name, "stars": r.star_rating} for r in ratings],
        "score_snapshots": [{"overall": s.overall_readiness, "reason": s.trigger_reason} for s in scores],
        "plans": [{"version": p.version, "trigger_reason": p.trigger_reason} for p in plans],
        "assessments": [{"id": a.id, "concept": a.concept_name, "score": a.mathematical_score, "evidence": a.evidence_awarded} for a in attempts],
    }


@router.delete("/account")
async def delete_my_account(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    resumes = (await db.execute(select(ResumeDocument).where(ResumeDocument.user_id == user.id))).scalars().all()
    for r in resumes:
        engines.storage.delete_key(r.file_key)

    db.add(AuditLog(user_id=user.id, action="ACCOUNT_DELETED", details_json={"email": user.email}))
    await db.delete(user)
    await db.commit()
    return {"deleted": True}
