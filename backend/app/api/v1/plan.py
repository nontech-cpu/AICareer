from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import EngineContainer, get_current_user, get_engines
from app.db.models import (
    AssessmentAttempt,
    CareerPlan,
    CareerRole,
    DailyMockTest,
    DailySessionCheckin,
    PlanTask,
    StudentProfile,
    User,
    UserDynamicSkill,
    VideoWatchProgress,
)
from app.db.session import get_db

router = APIRouter(prefix="/plan", tags=["plan"])


class SwitchRolePayload(BaseModel):
    target_role_id: str


class ConfigureTimelinePayload(BaseModel):
    duration_days: int = Field(ge=7, le=365)
    daily_hours: float = Field(default=2.0, ge=0.5, le=16.0)


class DailyCheckinPayload(BaseModel):
    completed_notes: str = ""


class CreatePlanTaskPayload(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str = ""
    expected_outcome: str = ""
    estimated_hours: float = Field(default=2.0, ge=0.5, le=200.0)
    day_start: int = Field(default=1, ge=1)
    day_end: int = Field(default=7, ge=1)
    rationale: str = "Added by student"
    user_notes: str = ""


class UpdatePlanTaskPayload(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = None
    expected_outcome: Optional[str] = None
    estimated_hours: Optional[float] = Field(default=None, ge=0.5, le=200.0)
    priority_rank: Optional[int] = Field(default=None, ge=1)
    status: Optional[str] = None
    user_notes: Optional[str] = None


@router.get("")
async def get_plan_and_mocks(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    plan = (
        await db.execute(
            select(CareerPlan).where(CareerPlan.user_id == user.id, CareerPlan.is_active == True)  # noqa: E712
        )
    ).scalars().first()

    if not plan:
        plan = await engines.planning.regenerate_plan(
            db, user_id=user.id, trigger_reason="Initial individualized work plan generated"
        )
        await db.commit()

    tasks = (
        await db.execute(select(PlanTask).where(PlanTask.plan_id == plan.id).order_by(PlanTask.priority_rank.asc()))
    ).scalars().all()
    mocks = (
        await db.execute(
            select(DailyMockTest)
            .where(DailyMockTest.plan_id == plan.id)
            .order_by(DailyMockTest.scheduled_date.asc())
        )
    ).scalars().all()
    role = (
        await db.execute(select(CareerRole).where(CareerRole.id == plan.target_role_id))
    ).scalar_one_or_none() if plan.target_role_id else None

    policy = await engines.calibration.get_active_policy(db)
    today = date.today()
    today_checkin = (
        await db.execute(
            select(DailySessionCheckin).where(
                DailySessionCheckin.user_id == user.id,
                DailySessionCheckin.checkin_date == today,
            )
        )
    ).scalar_one_or_none()

    all_plans = (
        await db.execute(
            select(CareerPlan).where(CareerPlan.user_id == user.id).order_by(CareerPlan.version.desc())
        )
    ).scalars().all()

    watch_rows = (
        await db.execute(select(VideoWatchProgress).where(VideoWatchProgress.user_id == user.id))
    ).scalars().all()
    watch_by_task: dict[str, dict] = {}
    for w in watch_rows:
        if not w.plan_task_id:
            continue
        dur = max(1, w.duration_seconds or 1)
        pct = round(min(100.0, (w.unique_watched_seconds / dur) * 100.0), 1)
        prev = watch_by_task.get(w.plan_task_id)
        if not prev or pct > prev["pct"] or w.is_completed:
            watch_by_task[w.plan_task_id] = {
                "pct": max(pct, prev["pct"] if prev else 0.0),
                "completed": bool(w.is_completed or (prev["completed"] if prev else False)),
            }

    eval_attempts = (
        await db.execute(
            select(AssessmentAttempt).where(
                AssessmentAttempt.user_id == user.id,
                AssessmentAttempt.status == "EVALUATED",
            )
        )
    ).scalars().all()
    best_score_by_skill: dict[str, float] = {}
    for a in eval_attempts:
        for k in (a.dynamic_skill_id, a.skill_id):
            if k:
                score_val = float(a.mathematical_score or 0.0)
                if score_val > best_score_by_skill.get(k, -1.0):
                    best_score_by_skill[k] = score_val

    checkins_count = len(
        (await db.execute(select(DailySessionCheckin).where(DailySessionCheckin.user_id == user.id))).scalars().all()
    )
    completed_video_count = sum(1 for v in watch_by_task.values() if v["completed"])
    verified_milestone_count = sum(
        1
        for t in tasks
        if (t.status in {"VERIFIED", "COMPLETED"})
        or ((best_score_by_skill.get(t.dynamic_skill_id or t.skill_id or "", 0.0)) >= 65.0)
    )
    total_xp = (
        checkins_count * 25
        + completed_video_count * 40
        + sum(80 if (a.evidence_awarded == "PRACTICAL_VERIFIED") else 35 for a in eval_attempts)
    )
    player_level = total_xp // 100
    xp_in_level = total_xp % 100
    total_milestones = max(1, len(tasks))
    track_progress_pct = round(
        min(
            100.0,
            ((verified_milestone_count + 0.5 * completed_video_count) / total_milestones) * 100.0,
        ),
        1,
    )

    return {
        "plan": {
            "id": plan.id,
            "version": plan.version,
            "target_role_id": plan.target_role_id,
            "target_role_title": plan.target_goal_label or (role.title if role else "Personalized Path"),
            "duration_days": plan.duration_days,
            "daily_hours": plan.daily_hours,
            "current_day_index": plan.current_day_index,
            "streak_days": plan.streak_days,
            "is_timeline_configured": plan.is_timeline_configured,
            "today_checked_in": Boolean_val(today_checkin),
            "trigger_reason": plan.trigger_reason,
            "created_at": plan.created_at.isoformat(),
        },
        "game_progress": {
            "player_level": int(player_level),
            "total_xp": int(total_xp),
            "xp_in_level": int(xp_in_level),
            "xp_per_level": 100,
            "track_progress_pct": track_progress_pct,
            "completed_videos": completed_video_count,
            "verified_milestones": verified_milestone_count,
            "total_milestones": len(tasks),
            "checkins_count": checkins_count,
        },
        "timeline_options": policy.get("timeline_options", []),
        "tasks": [
            {
                "id": t.id,
                "skill_id": t.dynamic_skill_id or t.skill_id,
                "skill_name": t.skill_name,
                "assessment_mode": t.assessment_mode,
                "title": t.title,
                "description": t.description,
                "expected_outcome": t.expected_outcome,
                "estimated_hours": t.estimated_hours,
                "day_start": t.day_start,
                "day_end": t.day_end,
                "daily_session_goal": t.daily_session_goal,
                "priority_rank": t.priority_rank,
                "level_index": idx + 1,
                "rationale": t.rationale,
                "dependency_skill_slugs": t.dependency_skill_slugs,
                "status": t.status,
                "is_user_customized": t.is_user_customized,
                "user_notes": t.user_notes,
                "video_watch_pct": watch_by_task.get(t.id, {}).get("pct", 0.0),
                "video_completed": watch_by_task.get(t.id, {}).get("completed", False),
                "verified_score": best_score_by_skill.get(t.dynamic_skill_id or t.skill_id or ""),
                "has_study_guide": bool(t.study_guide_json and t.study_guide_json.get("key_concepts")),
            }
            for idx, t in enumerate(tasks)
        ],
        "daily_mocks": [
            {
                "id": m.id,
                "skill_id": m.dynamic_skill_id or m.skill_id,
                "skill_name": m.skill_name,
                "assessment_mode": m.assessment_mode,
                "concept_name": m.concept_name,
                "difficulty": m.difficulty,
                "scheduled_date": m.scheduled_date.isoformat(),
                "status": m.status,
                "score": m.score,
                "attempt_id": m.attempt_id,
            }
            for m in mocks
        ],
        "version_history": [
            {"version": p.version, "trigger_reason": p.trigger_reason, "created_at": p.created_at.isoformat()}
            for p in all_plans[:8]
        ],
    }


def Boolean_val(row: Optional[DailySessionCheckin]) -> bool:
    return row is not None


@router.post("/configure-timeline")
async def configure_timeline(
    body: ConfigureTimelinePayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    plan = await engines.planning.regenerate_plan(
        db,
        user_id=user.id,
        trigger_reason=f"Timeline configured: {body.duration_days} days @ {body.daily_hours}h/day",
        duration_days=body.duration_days,
        daily_hours=body.daily_hours,
        mark_configured=True,
    )
    await db.commit()
    return {
        "plan_id": plan.id,
        "duration_days": plan.duration_days,
        "daily_hours": plan.daily_hours,
        "is_timeline_configured": plan.is_timeline_configured,
    }


@router.post("/checkin")
async def log_daily_session_checkin(
    body: DailyCheckinPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    plan = (
        await db.execute(
            select(CareerPlan).where(CareerPlan.user_id == user.id, CareerPlan.is_active == True)  # noqa: E712
        )
    ).scalars().first()
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active plan found")

    today = date.today()
    existing = (
        await db.execute(
            select(DailySessionCheckin).where(
                DailySessionCheckin.user_id == user.id,
                DailySessionCheckin.checkin_date == today,
            )
        )
    ).scalar_one_or_none()
    if existing:
        snap = await engines.scoring.recompute_and_save(db, user_id=user.id, trigger_reason="Daily session confirmed")
        await db.commit()
        return {
            "already_checked_in": True,
            "current_day_index": plan.current_day_index,
            "streak_days": plan.streak_days,
            "ai_verified_score": snap.ai_verified_score,
        }

    plan.streak_days += 1
    plan.current_day_index = min(plan.duration_days, plan.current_day_index + 1)
    db.add(
        DailySessionCheckin(
            user_id=user.id,
            plan_id=plan.id,
            checkin_date=today,
            day_number=plan.current_day_index,
            completed_notes=body.completed_notes.strip(),
        )
    )
    await db.flush()

    snap = await engines.scoring.recompute_and_save(
        db,
        user_id=user.id,
        trigger_reason=f"Daily session Day {plan.current_day_index} completed (streak: {plan.streak_days}d)",
    )
    await db.commit()
    return {
        "already_checked_in": False,
        "current_day_index": plan.current_day_index,
        "streak_days": plan.streak_days,
        "ai_verified_score": snap.ai_verified_score,
    }


@router.post("/tasks")
async def add_custom_plan_task(
    body: CreatePlanTaskPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    plan = (
        await db.execute(
            select(CareerPlan).where(CareerPlan.user_id == user.id, CareerPlan.is_active == True)  # noqa: E712
        )
    ).scalars().first()
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active plan found")

    existing_tasks = (
        await db.execute(select(PlanTask).where(PlanTask.plan_id == plan.id))
    ).scalars().all()
    next_rank = max((t.priority_rank for t in existing_tasks), default=0) + 1
    first_dyn = (
        await db.execute(select(UserDynamicSkill).where(UserDynamicSkill.user_id == user.id))
    ).scalars().first()

    task = PlanTask(
        plan_id=plan.id,
        skill_id=first_dyn.linked_catalog_skill_id if first_dyn else None,
        dynamic_skill_id=first_dyn.id if first_dyn else None,
        skill_name="Custom Milestone",
        assessment_mode="CASE_RUBRIC",
        title=body.title.strip(),
        description=body.description.strip() or body.title.strip(),
        expected_outcome=body.expected_outcome.strip() or "Completed by student",
        estimated_hours=body.estimated_hours,
        day_start=body.day_start,
        day_end=max(body.day_start, body.day_end),
        daily_session_goal=body.user_notes.strip() or body.title.strip(),
        priority_rank=next_rank,
        rationale=body.rationale.strip(),
        dependency_skill_slugs=[],
        status="PENDING",
        is_user_customized=True,
        user_notes=body.user_notes.strip(),
    )
    db.add(task)
    await db.commit()
    return {"id": task.id, "title": task.title, "is_user_customized": True}


@router.patch("/tasks/{task_id}")
async def update_plan_task(
    task_id: str,
    body: UpdatePlanTaskPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    plan = (
        await db.execute(
            select(CareerPlan).where(CareerPlan.user_id == user.id, CareerPlan.is_active == True)  # noqa: E712
        )
    ).scalars().first()
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active plan found")

    task = (
        await db.execute(select(PlanTask).where(PlanTask.id == task_id, PlanTask.plan_id == plan.id))
    ).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    if body.title is not None:
        task.title = body.title.strip()
    if body.description is not None:
        task.description = body.description.strip()
    if body.expected_outcome is not None:
        task.expected_outcome = body.expected_outcome.strip()
    if body.estimated_hours is not None:
        task.estimated_hours = body.estimated_hours
    if body.priority_rank is not None:
        task.priority_rank = body.priority_rank
    if body.status is not None:
        allowed = {"PENDING", "IN_PROGRESS", "COMPLETED", "VERIFIED"}
        st = body.status.upper().strip()
        if st not in allowed:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid task status")
        task.status = st
    if body.user_notes is not None:
        task.user_notes = body.user_notes.strip()

    task.is_user_customized = True
    await db.commit()
    return {"id": task.id, "title": task.title, "status": task.status, "is_user_customized": task.is_user_customized}


@router.delete("/tasks/{task_id}")
async def delete_plan_task(
    task_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    plan = (
        await db.execute(
            select(CareerPlan).where(CareerPlan.user_id == user.id, CareerPlan.is_active == True)  # noqa: E712
        )
    ).scalars().first()
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active plan found")

    task = (
        await db.execute(select(PlanTask).where(PlanTask.id == task_id, PlanTask.plan_id == plan.id))
    ).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    await db.delete(task)
    await db.commit()
    return {"deleted": True}


@router.post("/switch-role")
async def switch_target_role(
    body: SwitchRolePayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    role = (await db.execute(select(CareerRole).where(CareerRole.id == body.target_role_id))).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")

    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one()
    profile.target_role_id = role.id
    await db.flush()

    await engines.calibration.build_dynamic_refinement_for_user(db, user.id, force_regenerate=True)
    snap = await engines.scoring.recompute_and_save(
        db, user_id=user.id, trigger_reason=f"Target role switched to {role.title}"
    )
    plan = await engines.planning.regenerate_plan(
        db, user_id=user.id, trigger_reason=f"Target role switched to {role.title}"
    )
    await db.commit()
    return {"plan_id": plan.id, "version": plan.version, "overall_readiness": snap.ai_verified_score}
