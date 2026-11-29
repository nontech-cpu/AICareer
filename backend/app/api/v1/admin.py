from typing import Annotated, Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import require_admin
from app.db.models import AIUsageLog, CareerRole, ScoringPolicy, Skill, SupportedLanguage, User
from app.db.session import get_db

router = APIRouter(prefix="/admin", tags=["admin"])


class CreateRolePayload(BaseModel):
    slug: str
    title: str
    category: str
    description: str = ""
    requires_coding_cli: bool = True
    scoring_weights: Dict[str, float]


class CreateSkillPayload(BaseModel):
    slug: str
    name: str
    domain: str
    assessment_mode: str = "CODING_CLI"
    description: str = ""
    concepts: List[str] = []


class UpdatePolicyPayload(BaseModel):
    config_json: Dict[str, Any]


@router.get("/knowledge")
async def get_knowledge_overview(
    _: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    roles = (await db.execute(select(CareerRole))).scalars().all()
    skills = (await db.execute(select(Skill))).scalars().all()
    langs = (await db.execute(select(SupportedLanguage))).scalars().all()
    policy = (await db.execute(select(ScoringPolicy).where(ScoringPolicy.is_active == True))).scalar_one_or_none()  # noqa: E712
    usage = (await db.execute(select(AIUsageLog).order_by(AIUsageLog.created_at.desc()).limit(50))).scalars().all()

    return {
        "roles": [{"id": r.id, "slug": r.slug, "title": r.title, "category": r.category, "scoring_weights": r.scoring_weights} for r in roles],
        "skills": [{"id": s.id, "slug": s.slug, "name": s.name, "assessment_mode": s.assessment_mode, "concepts": s.concepts} for s in skills],
        "languages": [{"slug": l.slug, "display_name": l.display_name, "is_enabled": l.is_enabled} for l in langs],
        "scoring_policy": policy.config_json if policy else {},
        "recent_ai_usage": [
            {"feature": u.feature, "provider": u.provider, "model": u.model, "tokens": u.prompt_tokens + u.completion_tokens, "latency_ms": u.latency_ms}
            for u in usage
        ],
    }


@router.post("/roles")
async def create_role(
    body: CreateRolePayload,
    _: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    existing = (await db.execute(select(CareerRole).where(CareerRole.slug == body.slug))).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Role slug already exists")
    role = CareerRole(**body.model_dump())
    db.add(role)
    await db.commit()
    return {"id": role.id, "slug": role.slug}


@router.post("/skills")
async def create_skill(
    body: CreateSkillPayload,
    _: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    existing = (await db.execute(select(Skill).where(Skill.slug == body.slug))).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Skill slug already exists")
    skill = Skill(**body.model_dump())
    db.add(skill)
    await db.commit()
    return {"id": skill.id, "slug": skill.slug}


@router.put("/scoring-policy")
async def update_scoring_policy(
    body: UpdatePolicyPayload,
    _: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    policy = (await db.execute(select(ScoringPolicy).where(ScoringPolicy.is_active == True))).scalar_one_or_none()  # noqa: E712
    if not policy:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active scoring policy not found")
    policy.config_json = body.config_json
    await db.commit()
    return {"updated": True}
