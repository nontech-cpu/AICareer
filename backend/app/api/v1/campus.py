from typing import Annotated, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import require_institution_admin
from app.adapters.otp import OTPDispatcher
from app.db.models import CampusDriveInvite, Cohort, Institution, StudentProfile, User
from app.db.session import get_db
from app.engines.campus_engine import CampusEngine

router = APIRouter(prefix="/campus", tags=["campus"])


class InstitutionSettingsPayload(BaseModel):
    name: Optional[str] = Field(default=None, max_length=200)
    city: Optional[str] = Field(default=None, max_length=120)
    campus_hiring_mode: Optional[str] = Field(
        default=None,
        pattern="^(TPO_ROUTED_HIRING|PRIVATE_ONLY|OPEN_DIRECT_AFTER_GRADUATION)$",
    )


class InviteRespondPayload(BaseModel):
    decision: str = Field(pattern="^(APPROVED|DECLINED)$")


async def _get_admin_institution(db: AsyncSession, user: User) -> Institution:
    inst = (await db.execute(select(Institution).where(Institution.id == user.institution_id))).scalar_one_or_none()
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution workspace not found")
    return inst


@router.post("/upload-roster")
async def upload_student_roster(
    user: Annotated[User, Depends(require_institution_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: UploadFile = File(...),
):
    inst = await _get_admin_institution(db, user)
    content = await file.read()
    engine = CampusEngine(OTPDispatcher())
    try:
        return await engine.import_roster(
            db,
            institution=inst,
            uploaded_by_user_id=user.id,
            filename=file.filename or "roster.csv",
            content=content,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/analytics")
async def get_campus_analytics(
    user: Annotated[User, Depends(require_institution_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
    department: Optional[str] = Query(default="ALL"),
    year_or_class: Optional[str] = Query(default="ALL"),
    section: Optional[str] = Query(default="ALL"),
    login_status: str = Query(default="ALL"),
    sort_by: str = Query(default="ai_score"),
    sort_dir: str = Query(default="desc"),
    search: str = Query(default=""),
):
    inst = await _get_admin_institution(db, user)
    engine = CampusEngine(OTPDispatcher())
    return await engine.build_analytics(
        db,
        institution=inst,
        department=department,
        year_or_class=year_or_class,
        section=section,
        login_status=login_status,
        sort_by=sort_by,
        sort_dir=sort_dir,
        search=search,
    )


@router.patch("/settings")
async def update_institution_settings(
    body: InstitutionSettingsPayload,
    user: Annotated[User, Depends(require_institution_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    inst = await _get_admin_institution(db, user)
    if body.name is not None and body.name.strip():
        inst.name = body.name.strip()
    if body.city is not None:
        inst.city = body.city.strip()
    if body.campus_hiring_mode is not None:
        if inst.institution_type == "SCHOOL":
            inst.campus_hiring_mode = "PRIVATE_ONLY"
        else:
            inst.campus_hiring_mode = body.campus_hiring_mode
    await db.commit()
    return {
        "id": inst.id,
        "name": inst.name,
        "institution_type": inst.institution_type,
        "city": inst.city,
        "campus_hiring_mode": inst.campus_hiring_mode,
        "seat_limit": inst.seat_limit,
    }


@router.post("/cohorts/{cohort_id}/archive-alumni")
async def archive_cohort_to_alumni(
    cohort_id: str,
    user: Annotated[User, Depends(require_institution_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    inst = await _get_admin_institution(db, user)
    if inst.institution_type == "SCHOOL":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="School cohorts cannot be converted to alumni hiring pool.",
        )
    cohort = (
        await db.execute(select(Cohort).where(Cohort.id == cohort_id, Cohort.institution_id == inst.id))
    ).scalar_one_or_none()
    if not cohort:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cohort not found")

    cohort.is_archived = True
    students = (
        await db.execute(select(User).where(User.cohort_id == cohort.id, User.role == "STUDENT"))
    ).scalars().all()
    for stu in students:
        stu.learner_segment = "COLLEGE_ALUMNI"
        prof = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == stu.id))).scalar_one_or_none()
        if prof:
            prof.open_to_hire = True
    await db.commit()
    return {"archived_cohort_id": cohort.id, "graduated_students": len(students)}


@router.post("/invites/{invite_id}/respond")
async def respond_to_drive_invite(
    invite_id: str,
    body: InviteRespondPayload,
    user: Annotated[User, Depends(require_institution_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    inst = await _get_admin_institution(db, user)
    invite = (
        await db.execute(
            select(CampusDriveInvite).where(
                CampusDriveInvite.id == invite_id, CampusDriveInvite.institution_id == inst.id
            )
        )
    ).scalar_one_or_none()
    if not invite:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Drive invite not found")
    invite.status = body.decision
    await db.commit()
    return {"id": invite.id, "status": invite.status}
