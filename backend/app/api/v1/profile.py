from typing import Annotated, Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import EngineContainer, get_current_user, get_engines
from app.db.models import CareerRole, ProfileItem, Skill, StudentProfile, StudentSkill, User
from app.db.session import get_db

router = APIRouter(prefix="/profile", tags=["profile"])


class ProfileItemCreate(BaseModel):
    item_type: str
    title: str
    data_json: Dict[str, Any] = {}


class ProfileItemUpdate(BaseModel):
    title: Optional[str] = None
    data_json: Optional[Dict[str, Any]] = None
    confirmation_status: Optional[str] = None


class ConfirmProfilePayload(BaseModel):
    college: Optional[str] = None
    degree: Optional[str] = None
    graduation_year: Optional[int] = None
    target_role_id: Optional[str] = None
    career_goals: Optional[str] = None
    interests: Optional[List[str]] = None
    claimed_skill_ids: Optional[List[str]] = None
    city: Optional[str] = None
    willing_to_relocate: Optional[List[str]] = None
    experience_years: Optional[float] = None
    work_mode_preference: Optional[str] = None
    open_to_hire: Optional[bool] = None


class CareerPreferencesPayload(BaseModel):
    city: Optional[str] = None
    willing_to_relocate: Optional[List[str]] = None
    experience_years: Optional[float] = None
    work_mode_preference: Optional[str] = None
    open_to_hire: Optional[bool] = None


@router.get("")
async def get_profile(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one()
    items = (await db.execute(select(ProfileItem).where(ProfileItem.profile_id == profile.id))).scalars().all()
    ss_rows = (await db.execute(select(StudentSkill).where(StudentSkill.profile_id == profile.id))).scalars().all()
    skills_all = (await db.execute(select(Skill))).scalars().all()
    skill_map = {s.id: s for s in skills_all}
    roles = (await db.execute(select(CareerRole).where(CareerRole.is_active == True))).scalars().all()  # noqa: E712

    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "phone": user.phone_e164,
            "full_name": user.full_name,
            "preferred_language": user.preferred_language,
        },
        "profile": {
            "id": profile.id,
            "college": profile.college,
            "degree": profile.degree,
            "graduation_year": profile.graduation_year,
            "target_role_id": profile.target_role_id,
            "career_goals": profile.career_goals,
            "interests": profile.interests,
            "onboarding_path": profile.onboarding_path,
            "onboarding_stage": profile.onboarding_stage,
            "is_profile_confirmed": profile.is_profile_confirmed,
            "city": profile.city,
            "willing_to_relocate": profile.willing_to_relocate or [],
            "experience_years": profile.experience_years,
            "work_mode_preference": profile.work_mode_preference,
            "open_to_hire": False if user.learner_segment == "SCHOOL_STUDENT" else profile.open_to_hire,
            "learner_segment": user.learner_segment,
        },
        "items": [
            {
                "id": i.id,
                "item_type": i.item_type,
                "title": i.title,
                "data_json": i.data_json,
                "source": i.source,
                "confidence": i.confidence,
                "confirmation_status": i.confirmation_status,
            }
            for i in items
        ],
        "skills": [
            {
                "id": ss.id,
                "skill_id": ss.skill_id,
                "skill_name": skill_map[ss.skill_id].name if ss.skill_id in skill_map else "",
                "claimed_level": ss.claimed_level,
                "verified_level": ss.verified_level,
                "evidence_status": ss.evidence_status,
                "source": ss.source,
            }
            for ss in ss_rows
        ],
        "available_roles": [
            {
                "id": r.id,
                "slug": r.slug,
                "title": r.title,
                "category": r.category,
                "description": r.description,
                "requires_coding_cli": r.requires_coding_cli,
            }
            for r in roles
        ],
        "available_skills": [{"id": s.id, "slug": s.slug, "name": s.name, "domain": s.domain} for s in skills_all],
    }


@router.post("/items")
async def add_profile_item(
    body: ProfileItemCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one()
    item = ProfileItem(
        profile_id=profile.id,
        item_type=body.item_type.upper(),
        title=body.title,
        data_json=body.data_json,
        source="USER_MANUAL",
        confidence=1.0,
        confirmation_status="CONFIRMED",
    )
    db.add(item)
    await db.commit()
    return {"id": item.id, "title": item.title, "confirmation_status": item.confirmation_status}


@router.patch("/items/{item_id}")
async def update_profile_item(
    item_id: str,
    body: ProfileItemUpdate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one()
    item = (
        await db.execute(select(ProfileItem).where(ProfileItem.id == item_id, ProfileItem.profile_id == profile.id))
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile item not found")
    if body.title is not None:
        item.title = body.title
    if body.data_json is not None:
        item.data_json = body.data_json
    if body.confirmation_status is not None:
        item.confirmation_status = body.confirmation_status
    else:
        item.confirmation_status = "EDITED"
    await db.commit()
    return {"id": item.id, "title": item.title, "confirmation_status": item.confirmation_status}


@router.delete("/items/{item_id}")
async def delete_profile_item(
    item_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one()
    item = (
        await db.execute(select(ProfileItem).where(ProfileItem.id == item_id, ProfileItem.profile_id == profile.id))
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile item not found")
    await db.delete(item)
    await db.commit()
    return {"deleted": True}


@router.put("/confirm")
async def confirm_profile(
    body: ConfirmProfilePayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    role = None
    if body.target_role_id:
        role = (await db.execute(select(CareerRole).where(CareerRole.id == body.target_role_id))).scalar_one_or_none()
        if not role:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid target_role_id")

    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one()
    if body.college is not None:
        profile.college = body.college
    if body.degree is not None:
        profile.degree = body.degree
    if body.graduation_year is not None:
        profile.graduation_year = body.graduation_year
    if role:
        profile.target_role_id = role.id
    if body.career_goals is not None:
        profile.career_goals = body.career_goals
    if body.interests is not None:
        profile.interests = body.interests
    if body.city is not None:
        profile.city = body.city.strip()
    if body.willing_to_relocate is not None:
        profile.willing_to_relocate = [c.strip() for c in body.willing_to_relocate if c.strip()]
    if body.experience_years is not None:
        profile.experience_years = max(0.0, float(body.experience_years))
    if body.work_mode_preference is not None and body.work_mode_preference.upper() in {"ANY", "WFH", "WFO", "HYBRID"}:
        profile.work_mode_preference = body.work_mode_preference.upper()
    if body.open_to_hire is not None:
        profile.open_to_hire = False if user.learner_segment == "SCHOOL_STUDENT" else bool(body.open_to_hire)
    profile.is_profile_confirmed = True
    profile.onboarding_stage = "PROFILE_CONFIRMED"
    profile.completeness_pct = 90.0

    # Mark unconfirmed items as confirmed upon explicit profile confirmation
    items = (await db.execute(select(ProfileItem).where(ProfileItem.profile_id == profile.id))).scalars().all()
    for it in items:
        if it.confirmation_status == "UNCONFIRMED":
            it.confirmation_status = "CONFIRMED"

    if body.claimed_skill_ids is not None:
        for sid in body.claimed_skill_ids:
            existing_ss = (
                await db.execute(
                    select(StudentSkill).where(StudentSkill.profile_id == profile.id, StudentSkill.skill_id == sid)
                )
            ).scalar_one_or_none()
            if not existing_ss:
                db.add(
                    StudentSkill(
                        profile_id=profile.id,
                        skill_id=sid,
                        claimed_level=3,
                        evidence_status="SELF_REPORTED",
                        source="USER_MANUAL",
                    )
                )

    await db.flush()
    role_label = role.title if role else (profile.career_goals or "Personalized Path")
    await engines.calibration.build_dynamic_refinement_for_user(db, user.id, force_regenerate=True)
    snapshot = await engines.scoring.recompute_and_save(
        db, user_id=user.id, trigger_reason=f"Profile confirmed for {role_label}"
    )
    plan = await engines.planning.regenerate_plan(
        db, user_id=user.id, trigger_reason=f"Initial dynamic plan for {role_label}"
    )
    await db.commit()
    return {
        "confirmed": True,
        "snapshot_id": snapshot.id,
        "overall_readiness": snapshot.overall_readiness,
        "plan_id": plan.id,
    }


@router.patch("/career-preferences")
async def update_career_preferences(
    body: CareerPreferencesPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one()
    if body.city is not None:
        profile.city = body.city.strip()
    if body.willing_to_relocate is not None:
        profile.willing_to_relocate = [c.strip() for c in body.willing_to_relocate if c.strip()]
    if body.experience_years is not None:
        profile.experience_years = max(0.0, float(body.experience_years))
    if body.work_mode_preference is not None and body.work_mode_preference.upper() in {"ANY", "WFH", "WFO", "HYBRID"}:
        profile.work_mode_preference = body.work_mode_preference.upper()
    if body.open_to_hire is not None:
        profile.open_to_hire = False if user.learner_segment == "SCHOOL_STUDENT" else bool(body.open_to_hire)
    await db.commit()
    return {
        "city": profile.city,
        "willing_to_relocate": profile.willing_to_relocate or [],
        "experience_years": profile.experience_years,
        "work_mode_preference": profile.work_mode_preference,
        "open_to_hire": profile.open_to_hire,
        "learner_segment": user.learner_segment,
    }
