from typing import Annotated, List

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import EngineContainer, get_current_user, get_engines
from app.db.models import ConceptRating, DiscoverySession, Skill, User, UserDynamicSkill
from app.db.session import get_db

router = APIRouter(prefix="/refine", tags=["refine"])


class ConceptRatingItem(BaseModel):
    skill_id: str
    concept_name: str
    star_rating: int = Field(ge=1, le=5)


class SubmitConceptRatingsPayload(BaseModel):
    ratings: List[ConceptRatingItem]


@router.get("/menu")
async def get_star_refinement_menu(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    menu = await engines.calibration.get_refinement_menu(db, user.id)
    policy = await engines.calibration.get_active_policy(db)
    await db.commit()
    return {
        "skills": menu,
        "calibration_policy": policy["star_calibration"],
    }


@router.post("/regenerate")
async def regenerate_dynamic_refinement(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    await engines.calibration.build_dynamic_refinement_for_user(db, user.id, force_regenerate=True)
    menu = await engines.calibration.get_refinement_menu(db, user.id)
    policy = await engines.calibration.get_active_policy(db)
    await db.commit()
    return {"skills": menu, "calibration_policy": policy["star_calibration"]}


@router.post("/ratings")
async def save_star_ratings(
    body: SubmitConceptRatingsPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    policy = await engines.calibration.get_active_policy(db)
    dyn_skills = {
        ds.id: ds
        for ds in (await db.execute(select(UserDynamicSkill).where(UserDynamicSkill.user_id == user.id))).scalars().all()
    }
    cat_skills = {s.id: s for s in (await db.execute(select(Skill))).scalars().all()}
    calibrated_preview = []

    for item in body.ratings:
        ds = dyn_skills.get(item.skill_id)
        cat = cat_skills.get(item.skill_id)
        skill_key = ds.id if ds else item.skill_id
        linked_cat_id = ds.linked_catalog_skill_id if ds else (cat.id if cat else None)

        existing = (
            await db.execute(
                select(ConceptRating).where(
                    ConceptRating.user_id == user.id,
                    ConceptRating.skill_key == skill_key,
                    ConceptRating.concept_name == item.concept_name,
                )
            )
        ).scalar_one_or_none()
        if existing:
            existing.star_rating = item.star_rating
        else:
            db.add(
                ConceptRating(
                    user_id=user.id,
                    skill_key=skill_key,
                    skill_id=linked_cat_id,
                    dynamic_skill_id=ds.id if ds else None,
                    concept_name=item.concept_name,
                    star_rating=item.star_rating,
                    source="STAR_MENU",
                )
            )
        calibrated_preview.append(
            {
                "skill_id": skill_key,
                "skill_name": ds.skill_name if ds else (cat.name if cat else ""),
                "concept_name": item.concept_name,
                "star_rating": item.star_rating,
                "calibrated_difficulty": engines.calibration.calibrate_difficulty(item.star_rating, policy),
            }
        )

    # Two-way memory sync back into DiscoverySession state
    session = (
        await db.execute(
            select(DiscoverySession)
            .where(DiscoverySession.user_id == user.id)
            .order_by(DiscoverySession.created_at.desc())
        )
    ).scalars().first()
    if session:
        state = dict(session.collected_state_json or {})
        all_ratings = (
            await db.execute(select(ConceptRating).where(ConceptRating.user_id == user.id))
        ).scalars().all()
        state["rated_concepts_count"] = len(all_ratings)
        state["concept_ratings_summary"] = {
            f"{r.concept_name}": r.star_rating for r in all_ratings
        }
        session.collected_state_json = state

    await db.flush()
    snap = await engines.scoring.recompute_and_save(
        db,
        user_id=user.id,
        trigger_reason="Updated 1–5★ concept ratings",
    )
    plan = await engines.planning.regenerate_plan(
        db,
        user_id=user.id,
        trigger_reason="Calibrated work plan & daily mocks from 1–5★ concept refinement",
    )
    await db.commit()
    return {
        "saved": len(body.ratings),
        "plan_id": plan.id,
        "overall_readiness": snap.overall_readiness,
        "calibrated_challenges": calibrated_preview,
    }
