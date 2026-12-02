from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import EngineContainer, get_engines, require_recruiter
from app.db.models import CampusDriveInvite, CompanyRequirement, CompanyWorkspace, Institution, User
from app.db.session import get_db
from app.engines.recruiter_engine import RecruiterEngine, _normalize_work_mode

router = APIRouter(prefix="/company", tags=["company"])


class VerifyRequirementPayload(BaseModel):
    role_title: str = Field(min_length=1, max_length=200)
    location: str = Field(default="Any", max_length=120)
    work_mode: str = Field(default="ANY")
    min_experience_years: float = Field(default=0.0, ge=0.0, le=50.0)
    max_experience_years: float = Field(default=5.0, ge=0.0, le=50.0)
    min_ai_score: float = Field(default=0.0, ge=0.0, le=100.0)
    required_skills: List[str] = Field(default_factory=list)
    summary: str = Field(default="")


class SendCampusInvitePayload(BaseModel):
    institution_id: str
    requirement_id: str
    message_to_tpo: str = Field(default="We would like to invite your verified eligible batch for our hiring drive.")


async def _get_company(db: AsyncSession, user: User) -> CompanyWorkspace:
    comp = (await db.execute(select(CompanyWorkspace).where(CompanyWorkspace.id == user.company_id))).scalar_one_or_none()
    if not comp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company workspace not found")
    return comp


@router.get("/overview")
async def get_company_overview(
    user: Annotated[User, Depends(require_recruiter)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    comp = await _get_company(db, user)
    reqs = (
        await db.execute(
            select(CompanyRequirement)
            .where(CompanyRequirement.company_id == comp.id)
            .order_by(CompanyRequirement.created_at.desc())
        )
    ).scalars().all()
    invites = (
        await db.execute(
            select(CampusDriveInvite, Institution)
            .join(Institution, CampusDriveInvite.institution_id == Institution.id)
            .where(CampusDriveInvite.company_id == comp.id)
            .order_by(CampusDriveInvite.created_at.desc())
        )
    ).all()
    return {
        "company": {"id": comp.id, "name": comp.name, "code": comp.code, "city": comp.city, "industry": comp.industry},
        "requirements": [
            {
                "id": r.id,
                "source_file_name": r.source_file_name,
                "extracted_json": r.extracted_json,
                "verified_criteria_json": r.verified_criteria_json,
                "is_verified_by_company": r.is_verified_by_company,
                "created_at": r.created_at.isoformat(),
            }
            for r in reqs
        ],
        "sent_invites": [
            {
                "id": inv.id,
                "institution_id": inst.id,
                "institution_name": inst.name,
                "institution_city": inst.city,
                "role_title": inv.role_title,
                "min_ai_score": inv.min_ai_score,
                "eligible_count": inv.eligible_count,
                "status": inv.status,
                "created_at": inv.created_at.isoformat(),
            }
            for inv, inst in invites
        ],
    }


@router.post("/requirements/parse")
async def parse_company_jd(
    user: Annotated[User, Depends(require_recruiter)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
    raw_text: Optional[str] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
):
    comp = await _get_company(db, user)
    jd_text = (raw_text or "").strip()
    source_name = "pasted_jd.txt"
    if file is not None:
        content = await file.read()
        fname = file.filename or "jd_document"
        source_name = fname
        if fname.lower().endswith(".txt"):
            jd_text = content.decode("utf-8", errors="replace").strip()
        else:
            try:
                jd_text = engines.document.extract_text(fname, content)
            except ValueError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if len(jd_text) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please paste requirement text or upload a readable PDF/DOCX/TXT JD document.",
        )

    rec_engine = RecruiterEngine(engines.llm)
    req_row = await rec_engine.extract_jd_requirements(
        db, company=comp, user_id=user.id, raw_text=jd_text, source_file_name=source_name
    )
    return {
        "id": req_row.id,
        "source_file_name": req_row.source_file_name,
        "extracted_json": req_row.extracted_json,
        "verified_criteria_json": req_row.verified_criteria_json,
        "is_verified_by_company": req_row.is_verified_by_company,
    }


@router.put("/requirements/{req_id}/verify")
async def verify_company_requirement(
    req_id: str,
    body: VerifyRequirementPayload,
    user: Annotated[User, Depends(require_recruiter)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    comp = await _get_company(db, user)
    req_row = (
        await db.execute(
            select(CompanyRequirement).where(
                CompanyRequirement.id == req_id, CompanyRequirement.company_id == comp.id
            )
        )
    ).scalar_one_or_none()
    if not req_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found")

    verified = {
        "role_title": body.role_title.strip(),
        "location": body.location.strip() or "Any",
        "work_mode": _normalize_work_mode(body.work_mode),
        "min_experience_years": body.min_experience_years,
        "max_experience_years": max(body.min_experience_years, body.max_experience_years),
        "min_ai_score": body.min_ai_score,
        "required_skills": [s.strip() for s in body.required_skills if s.strip()],
        "summary": body.summary.strip(),
    }
    req_row.verified_criteria_json = verified
    req_row.is_verified_by_company = True
    await db.commit()
    return {
        "id": req_row.id,
        "verified_criteria_json": req_row.verified_criteria_json,
        "is_verified_by_company": True,
    }


@router.get("/requirements/{req_id}/recommendations")
async def get_recommendations(
    req_id: str,
    user: Annotated[User, Depends(require_recruiter)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
    work_mode: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    min_ai_score: Optional[float] = Query(default=None),
):
    comp = await _get_company(db, user)
    req_row = (
        await db.execute(
            select(CompanyRequirement).where(
                CompanyRequirement.id == req_id, CompanyRequirement.company_id == comp.id
            )
        )
    ).scalar_one_or_none()
    if not req_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found")

    rec_engine = RecruiterEngine(engines.llm)
    return await rec_engine.recommend_candidates(
        db,
        company=comp,
        requirement=req_row,
        override_work_mode=work_mode,
        override_location=location,
        override_min_ai_score=min_ai_score,
    )


@router.post("/invites")
async def send_campus_drive_invite(
    body: SendCampusInvitePayload,
    user: Annotated[User, Depends(require_recruiter)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    comp = await _get_company(db, user)
    inst = (await db.execute(select(Institution).where(Institution.id == body.institution_id))).scalar_one_or_none()
    if not inst or inst.institution_type != "COLLEGE" or inst.campus_hiring_mode != "TPO_ROUTED_HIRING":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This institution is not open for TPO-routed campus invites.",
        )

    req_row = (
        await db.execute(
            select(CompanyRequirement).where(
                CompanyRequirement.id == body.requirement_id, CompanyRequirement.company_id == comp.id
            )
        )
    ).scalar_one_or_none()
    if not req_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found")

    rec_engine = RecruiterEngine(engines.llm)
    recs = await rec_engine.recommend_candidates(db, company=comp, requirement=req_row)
    pool = next((p for p in recs["campus_pools"] if p["institution_id"] == inst.id), None)
    eligible_count = pool["eligible_count"] if pool else 0

    criteria = req_row.verified_criteria_json or req_row.extracted_json or {}
    invite = CampusDriveInvite(
        company_id=comp.id,
        institution_id=inst.id,
        requirement_id=req_row.id,
        role_title=str(criteria.get("role_title") or "Campus Hiring Role"),
        min_ai_score=float(criteria.get("min_ai_score") or 65.0),
        eligible_count=eligible_count,
        message_to_tpo=body.message_to_tpo.strip(),
        status="PENDING",
    )
    db.add(invite)
    await db.commit()
    return {"id": invite.id, "status": invite.status, "eligible_count": eligible_count, "institution_name": inst.name}
