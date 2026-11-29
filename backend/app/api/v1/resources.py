from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import EngineContainer, get_current_user, get_engines
from app.core.config import get_settings
from app.db.models import CareerPlan, ConceptMastery, PlanTask, User, VideoWatchProgress
from app.db.session import get_db

router = APIRouter(prefix="/resources", tags=["resources"])


class CustomVideoPayload(BaseModel):
    task_id: str
    video_url_or_id: str = Field(min_length=5, max_length=500)


class WatchHeartbeatPayload(BaseModel):
    task_id: Optional[str] = None
    youtube_video_id: str = Field(min_length=11, max_length=32)
    duration_seconds: int = Field(ge=10, le=43200)
    newly_watched_buckets: List[int] = Field(default_factory=list)


async def _get_owned_task(db: AsyncSession, user_id: str, task_id: str) -> PlanTask:
    row = (
        await db.execute(
            select(PlanTask)
            .join(CareerPlan, PlanTask.plan_id == CareerPlan.id)
            .where(PlanTask.id == task_id, CareerPlan.user_id == user_id)
        )
    ).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan milestone task not found")
    return row


@router.get("/for-task/{task_id}")
async def get_resources_for_task(
    task_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
    refresh: bool = Query(default=False),
):
    task = await _get_owned_task(db, user.id, task_id)
    result = await engines.resources.curate_resources_for_task(
        db, user=user, task=task, force_refresh=refresh
    )
    await db.commit()
    return result


@router.post("/custom-video")
async def add_custom_youtube_video(
    body: CustomVideoPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    task = await _get_owned_task(db, user.id, body.task_id)
    try:
        res = await engines.resources.register_custom_video(
            db, user=user, task=task, url_or_id=body.video_url_or_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await db.commit()
    return {
        "resource": {
            "id": res.id,
            "title": res.title,
            "channel_name": res.channel_name,
            "youtube_video_id": res.youtube_video_id,
            "external_url": res.external_url,
            "provider_type": res.provider_type,
            "duration_seconds": res.duration_seconds,
            "completeness_score": res.completeness_score,
            "covered_subtopics": res.covered_subtopics_json or [],
            "missing_subtopics": res.missing_subtopics_json or [],
            "ai_selection_reason": res.ai_selection_reason,
            "language_code": res.language_code,
        }
    }


@router.post("/watch-heartbeat")
async def record_watch_heartbeat(
    body: WatchHeartbeatPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Segment-verified anti-skip heartbeat: tracks distinct 5s watched intervals. Watching unlocks verification only."""
    settings = get_settings()
    if body.task_id:
        await _get_owned_task(db, user.id, body.task_id)

    bucket_sec = max(1, int(settings.VIDEO_BUCKET_SECONDS))
    max_bucket_idx = max(0, body.duration_seconds // bucket_sec)

    # Cap how many new buckets can be submitted in a single heartbeat so client-side batch spoofing fails
    sanitized_new = []
    for b in body.newly_watched_buckets:
        if isinstance(b, int) and 0 <= b <= max_bucket_idx and b not in sanitized_new:
            sanitized_new.append(b)
        if len(sanitized_new) >= 12:
            break

    wp = (
        await db.execute(
            select(VideoWatchProgress).where(
                VideoWatchProgress.user_id == user.id,
                VideoWatchProgress.plan_task_id == body.task_id,
                VideoWatchProgress.youtube_video_id == body.youtube_video_id,
            )
        )
    ).scalar_one_or_none()

    if not wp:
        wp = VideoWatchProgress(
            user_id=user.id,
            plan_task_id=body.task_id,
            youtube_video_id=body.youtube_video_id,
            duration_seconds=body.duration_seconds,
            watched_seconds_buckets=[],
            unique_watched_seconds=0,
            is_completed=False,
        )
        db.add(wp)
    elif body.duration_seconds > wp.duration_seconds:
        wp.duration_seconds = body.duration_seconds

    merged_set = {int(x) for x in (wp.watched_seconds_buckets or []) if isinstance(x, int) and 0 <= x <= max_bucket_idx}
    merged_set.update(sanitized_new)
    sorted_buckets = sorted(merged_set)

    unique_seconds = min(wp.duration_seconds, len(sorted_buckets) * bucket_sec)
    ratio = (unique_seconds / wp.duration_seconds) if wp.duration_seconds > 0 else 0.0
    completed = ratio >= settings.MIN_VIDEO_WATCH_RATIO

    wp.watched_seconds_buckets = sorted_buckets
    wp.unique_watched_seconds = unique_seconds
    wp.is_completed = bool(wp.is_completed or completed)

    await db.commit()
    return {
        "youtube_video_id": wp.youtube_video_id,
        "task_id": wp.plan_task_id,
        "duration_seconds": wp.duration_seconds,
        "watched_buckets": wp.watched_seconds_buckets,
        "unique_watched_seconds": wp.unique_watched_seconds,
        "watch_percent": round(min(1.0, ratio) * 100.0, 1),
        "required_percent": int(round(settings.MIN_VIDEO_WATCH_RATIO * 100)),
        "is_completed": wp.is_completed,
    }


@router.get("/concept-mastery")
async def get_concept_mastery(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    rows = (
        await db.execute(
            select(ConceptMastery)
            .where(ConceptMastery.user_id == user.id)
            .order_by(ConceptMastery.updated_at.desc())
        )
    ).scalars().all()
    return {
        "concepts": [
            {
                "id": r.id,
                "dynamic_skill_id": r.dynamic_skill_id,
                "skill_name": r.skill_name,
                "concept_name": r.concept_name,
                "mastery_score": r.mastery_score,
                "status": r.status,
                "last_attempt_id": r.last_attempt_id,
                "updated_at": r.updated_at.isoformat(),
            }
            for r in rows
        ]
    }
