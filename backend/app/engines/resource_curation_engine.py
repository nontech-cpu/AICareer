import asyncio
import logging
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.llm import LLMGateway
from app.adapters.youtube import YouTubeAdapter, parse_youtube_video_id
from app.core.config import get_settings
from app.db.models import LearningResource, PlanTask, StudentProfile, User, VideoWatchProgress

logger = logging.getLogger("resource_curation")


def normalize_topic_cache_key(skill_slug: str, topic_title: str) -> str:
    raw = f"{skill_slug or 'topic'}::{topic_title or ''}".lower().strip()
    cleaned = "".join(ch if ch.isalnum() or ch in {"-", ":"} else "-" for ch in raw)
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-")[:180]


def _difficulty_band_for_task(task: PlanTask) -> str:
    label = f"{task.title} {task.description}".lower()
    if "foundation" in label or "beginner" in label or task.priority_rank == 1:
        return "FOUNDATION"
    if "advanced" in label or "mastery" in label or "system" in label:
        return "ADVANCED"
    return "INTERMEDIATE"


class ResourceCurationEngine:
    def __init__(self, llm: LLMGateway, youtube: Optional[YouTubeAdapter] = None) -> None:
        self.llm = llm
        self.youtube = youtube or YouTubeAdapter()

    async def curate_resources_for_task(
        self,
        db: AsyncSession,
        *,
        user: User,
        task: PlanTask,
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        settings = get_settings()
        profile = (
            await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))
        ).scalar_one_or_none()
        preferred_lang = (user.preferred_language or "en").lower().strip()
        skill_slug = normalize_topic_cache_key("", task.skill_name or task.title)[:80] or "general"
        topic_key = normalize_topic_cache_key(skill_slug, task.title)
        diff_band = _difficulty_band_for_task(task)

        # Always generate or derive syllabus checklist so learners know exact required checkpoints
        spec = await self._generate_curriculum_spec(
            db,
            user_id=user.id,
            task=task,
            career_goal=(profile.career_goals if profile else "") or "",
            difficulty_band=diff_band,
            preferred_language=preferred_lang,
        )

        # 1. Check DB cache first (prioritize INTERNAL_COURSE / AFFILIATE_PARTNER, then audited YOUTUBE_EMBED)
        cached_rows: List[LearningResource] = []
        if not force_refresh:
            cached_rows = (
                await db.execute(
                    select(LearningResource)
                    .where(
                        LearningResource.topic_cache_key == topic_key,
                        LearningResource.language_code == preferred_lang,
                        LearningResource.is_active == True,  # noqa: E712
                    )
                    .order_by(LearningResource.completeness_score.desc(), LearningResource.created_at.desc())
                )
            ).scalars().all()
            if not cached_rows and preferred_lang != "en":
                cached_rows = (
                    await db.execute(
                        select(LearningResource)
                        .where(
                            LearningResource.topic_cache_key == topic_key,
                            LearningResource.language_code == "en",
                            LearningResource.is_active == True,  # noqa: E712
                        )
                        .order_by(LearningResource.completeness_score.desc(), LearningResource.created_at.desc())
                    )
                ).scalars().all()

        if not cached_rows and settings.YOUTUBE_API_KEY:
            cached_rows = await self._discover_and_audit_youtube_lectures(
                db,
                user_id=user.id,
                task=task,
                spec=spec,
                topic_key=topic_key,
                skill_slug=skill_slug,
                difficulty_band=diff_band,
                preferred_language=preferred_lang,
            )

        # Attach watch progress for this user & task
        progress_rows = (
            await db.execute(
                select(VideoWatchProgress).where(
                    VideoWatchProgress.user_id == user.id,
                    VideoWatchProgress.plan_task_id == task.id,
                )
            )
        ).scalars().all()
        progress_by_vid = {p.youtube_video_id: p for p in progress_rows}

        serialized_resources: List[Dict[str, Any]] = []
        any_watch_completed = False
        for res in cached_rows:
            wp = progress_by_vid.get(res.youtube_video_id or "")
            dur = max(res.duration_seconds, wp.duration_seconds if wp else 0, 1)
            watch_ratio = min(1.0, (wp.unique_watched_seconds / dur)) if wp and dur > 0 else 0.0
            is_done = bool(wp.is_completed) if wp else False
            if is_done:
                any_watch_completed = True
            serialized_resources.append(
                {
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
                    "watch_progress": {
                        "unique_watched_seconds": wp.unique_watched_seconds if wp else 0,
                        "duration_seconds": wp.duration_seconds if wp else res.duration_seconds,
                        "watched_buckets": wp.watched_seconds_buckets if wp else [],
                        "watch_percent": round(watch_ratio * 100.0, 1),
                        "is_completed": is_done,
                        "required_percent": int(round(settings.MIN_VIDEO_WATCH_RATIO * 100)),
                    },
                }
            )

        # Also include any student-added custom watch progress even if external resource wasn't cached under topic_key
        for vid, wp in progress_by_vid.items():
            if not any(r.get("youtube_video_id") == vid for r in serialized_resources):
                if wp.is_completed:
                    any_watch_completed = True

        # Also generate/cache AI Study Document & Notes on the milestone task itself
        study_guide = dict(task.study_guide_json or {})
        if force_refresh or not study_guide or not study_guide.get("key_concepts"):
            study_guide = await self._generate_study_document(
                db,
                user_id=user.id,
                task=task,
                required_subtopics=spec.get("required_subtopics", []),
                preferred_language=preferred_lang,
            )
            task.study_guide_json = study_guide
            await db.flush()

        return {
            "task_id": task.id,
            "task_title": task.title,
            "skill_name": task.skill_name,
            "assessment_mode": task.assessment_mode,
            "required_subtopics": spec.get("required_subtopics", []),
            "search_queries": spec.get("search_queries", []),
            "youtube_api_configured": bool(settings.YOUTUBE_API_KEY),
            "min_watch_ratio": settings.MIN_VIDEO_WATCH_RATIO,
            "any_watch_completed": any_watch_completed,
            "resources": serialized_resources,
            "study_guide": study_guide,
            "tos_notice": "Videos play via the official YouTube Embed Player with original creator credit & controls intact. Only real watched 5-second segments count toward completion.",
        }

    async def _generate_study_document(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        task: PlanTask,
        required_subtopics: List[str],
        preferred_language: str,
    ) -> Dict[str, Any]:
        sys_prompt = await self.llm.get_system_prompt(db, "study_document_builder")
        ai_doc = await self.llm.generate_json(
            db,
            user_id=user_id,
            feature="study_document_builder",
            system_prompt=sys_prompt,
            user_payload={
                "task_title": task.title,
                "skill_name": task.skill_name,
                "description": task.description,
                "expected_outcome": task.expected_outcome,
                "required_subtopics": required_subtopics,
                "preferred_language": preferred_language,
                "required_schema": {
                    "title": "str",
                    "overview": "2-3 crisp sentences explaining the core mental model",
                    "key_concepts": [{"heading": "str", "summary": "concise practical explanation"}],
                    "worked_example": "concrete domain-authentic example",
                    "common_mistakes": ["2-3 pitfalls learners make"],
                    "action_checklist": ["3 concrete things to apply before testing mastery"],
                },
            },
            use_reasoning=False,
        )
        if ai_doc and isinstance(ai_doc.get("key_concepts"), list) and ai_doc["key_concepts"]:
            return ai_doc

        topic = task.title or task.skill_name or "Concept"
        return {
            "title": f"{topic} — Study Guide",
            "overview": task.description or f"Core structured notes and applied framework for mastering {topic}.",
            "key_concepts": [
                {"heading": sub, "summary": f"Understand the core principles, assumptions, and practical trade-offs of {sub}."}
                for sub in (required_subtopics or [topic])
            ],
            "worked_example": task.expected_outcome or f"Apply {topic} step-by-step to a real-world scenario, justify your choice, and check edge cases.",
            "common_mistakes": [
                "Memorizing terminology without being able to explain WHY the mechanism works.",
                "Skipping edge cases or conflicting real-world constraints.",
            ],
            "action_checklist": [
                "Watch at least 85% of the audited lecture segments",
                "Summarize each checkpoint above in your own words",
                "Complete the Verification Challenge & Feynman Cross-Exam",
            ],
        }

    async def register_custom_video(
        self,
        db: AsyncSession,
        *,
        user: User,
        task: PlanTask,
        url_or_id: str,
    ) -> LearningResource:
        video_id = parse_youtube_video_id(url_or_id)
        if not video_id:
            raise ValueError("Invalid YouTube URL or video ID.")

        meta = await self.youtube.fetch_single_video_metadata(video_id)
        if not meta:
            raise ValueError("This YouTube video does not exist or its creator has disabled embedding.")

        preferred_lang = (user.preferred_language or "en").lower().strip()
        skill_slug = normalize_topic_cache_key("", task.skill_name or task.title)[:80] or "general"
        topic_key = normalize_topic_cache_key(skill_slug, task.title)
        diff_band = _difficulty_band_for_task(task)

        spec = await self._generate_curriculum_spec(
            db,
            user_id=user.id,
            task=task,
            career_goal="",
            difficulty_band=diff_band,
            preferred_language=preferred_lang,
        )
        transcript = await self.youtube.fetch_transcript_excerpt(video_id, language_code=preferred_lang)
        meta["transcript_excerpt"] = transcript

        audit = await self._audit_candidates(
            db,
            user_id=user.id,
            task=task,
            required_subtopics=spec.get("required_subtopics", []),
            candidates=[meta],
            preferred_language=preferred_lang,
        )
        evaluated = (audit.get("evaluations") or [{}])[0]

        res = LearningResource(
            topic_cache_key=topic_key,
            skill_slug=skill_slug,
            topic_keyword=task.title[:200],
            language_code=preferred_lang,
            difficulty_band=diff_band,
            title=meta["title"][:300],
            channel_name=meta["channel_name"][:180],
            youtube_video_id=video_id,
            external_url=meta["external_url"],
            provider_type="YOUTUBE_EMBED",
            duration_seconds=int(meta.get("duration_seconds") or 0),
            completeness_score=int(evaluated.get("completeness_score", 78)),
            covered_subtopics_json=list(evaluated.get("covered_subtopics") or spec.get("required_subtopics", [])[:3]),
            missing_subtopics_json=list(evaluated.get("missing_subtopics") or []),
            ai_selection_reason=str(
                evaluated.get("reason") or "Student-added embeddable YouTube lecture audited for topic coverage."
            ),
            is_active=True,
        )
        db.add(res)
        await db.flush()
        return res

    async def _generate_curriculum_spec(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        task: PlanTask,
        career_goal: str,
        difficulty_band: str,
        preferred_language: str,
    ) -> Dict[str, Any]:
        sys_prompt = await self.llm.get_system_prompt(db, "resource_search_spec")
        ai_res = await self.llm.generate_json(
            db,
            user_id=user_id,
            feature="resource_search_spec",
            system_prompt=sys_prompt,
            user_payload={
                "skill_name": task.skill_name,
                "task_title": task.title,
                "task_description": task.description,
                "expected_outcome": task.expected_outcome,
                "career_goal": career_goal,
                "difficulty_band": difficulty_band,
                "preferred_language": preferred_language,
                "required_schema": {
                    "required_subtopics": ["4 to 6 concrete subtopics"],
                    "search_queries": ["2 focused full-lecture educational YouTube queries"],
                    "min_duration_seconds": 600,
                    "max_duration_seconds": 7200,
                },
            },
            use_reasoning=False,
        )
        if ai_res and ai_res.get("required_subtopics") and ai_res.get("search_queries"):
            return {
                "required_subtopics": [str(x) for x in ai_res["required_subtopics"]][:6],
                "search_queries": [str(q) for q in ai_res["search_queries"]][:3],
                "min_duration_seconds": max(300, int(ai_res.get("min_duration_seconds", 600))),
                "max_duration_seconds": min(14400, int(ai_res.get("max_duration_seconds", 9000))),
            }

        # Structured local fallback derived strictly from dynamic task fields (zero hardcoded topics)
        core_topic = task.title or task.skill_name or "Core Concept"
        return {
            "required_subtopics": [
                f"{core_topic} foundational intuition & definitions",
                f"Core mechanics / step-by-step framework of {core_topic}",
                f"Worked practical example applying {core_topic}",
                f"Common pitfalls, trade-offs & edge cases in {core_topic}",
            ],
            "search_queries": [
                f"{core_topic} full lecture intuition and examples",
                f"{task.skill_name or core_topic} complete conceptual walkthrough",
            ],
            "min_duration_seconds": 480,
            "max_duration_seconds": 9000,
        }

    async def _discover_and_audit_youtube_lectures(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        task: PlanTask,
        spec: Dict[str, Any],
        topic_key: str,
        skill_slug: str,
        difficulty_band: str,
        preferred_language: str,
    ) -> List[LearningResource]:
        settings = get_settings()
        queries: List[str] = list(spec.get("search_queries", []))
        if preferred_language not in {"en", "hinglish"}:
            # Always include an English fallback search in case regional-language full lectures are sparse
            queries.append(f"{task.title} complete lecture explained")

        seen: Dict[str, Dict[str, Any]] = {}
        for q in queries[:3]:
            hits = await self.youtube.search_embeddable_lectures(
                query=q,
                language_code=preferred_language,
                min_duration_seconds=int(spec.get("min_duration_seconds", 480)),
                max_duration_seconds=int(spec.get("max_duration_seconds", 9000)),
                max_results=6,
            )
            for h in hits:
                vid = h["youtube_video_id"]
                if vid not in seen:
                    seen[vid] = h

        candidates = list(seen.values())[:6]
        if not candidates:
            return []

        transcripts = await asyncio.gather(
            *[
                self.youtube.fetch_transcript_excerpt(c["youtube_video_id"], language_code=preferred_language)
                for c in candidates
            ]
        )
        for cand, tr in zip(candidates, transcripts):
            cand["transcript_excerpt"] = tr

        audit = await self._audit_candidates(
            db,
            user_id=user_id,
            task=task,
            required_subtopics=spec.get("required_subtopics", []),
            candidates=candidates,
            preferred_language=preferred_language,
        )
        eval_by_id = {ev.get("youtube_video_id"): ev for ev in audit.get("evaluations", []) if ev.get("youtube_video_id")}
        by_id = {c["youtube_video_id"]: c for c in candidates}

        chosen_ids: List[str] = [
            vid for vid in (audit.get("selected_video_ids") or []) if vid in by_id
        ]
        # Keep strictly vetted lectures meeting completeness threshold, or top best if only slightly below when no better exists
        saved: List[LearningResource] = []
        for vid in chosen_ids[:2]:
            cand = by_id[vid]
            ev = eval_by_id.get(vid, {})
            score = int(ev.get("completeness_score", 80))
            if score < settings.MIN_VIDEO_COMPLETENESS_SCORE and len(chosen_ids) == 1:
                # Reject superficial clips if single selection fell well below bar (< 55)
                if score < 55:
                    continue
            res = LearningResource(
                topic_cache_key=topic_key,
                skill_slug=skill_slug,
                topic_keyword=task.title[:200],
                language_code=preferred_language,
                difficulty_band=difficulty_band,
                title=cand["title"][:300],
                channel_name=cand["channel_name"][:180],
                youtube_video_id=vid,
                external_url=cand["external_url"],
                provider_type="YOUTUBE_EMBED",
                duration_seconds=int(cand["duration_seconds"]),
                completeness_score=max(0, min(100, score)),
                covered_subtopics_json=list(ev.get("covered_subtopics") or []),
                missing_subtopics_json=list(ev.get("missing_subtopics") or []),
                ai_selection_reason=str(ev.get("reason") or "Audited full-concept YouTube lecture covering required checkpoints."),
                is_active=True,
            )
            db.add(res)
            saved.append(res)

        await db.flush()
        return saved

    async def _audit_candidates(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        task: PlanTask,
        required_subtopics: List[str],
        candidates: List[Dict[str, Any]],
        preferred_language: str,
    ) -> Dict[str, Any]:
        sys_prompt = await self.llm.get_system_prompt(db, "resource_completeness_audit")
        ai_res = await self.llm.generate_json(
            db,
            user_id=user_id,
            feature="resource_completeness_audit",
            system_prompt=sys_prompt,
            user_payload={
                "task_title": task.title,
                "required_subtopics": required_subtopics,
                "preferred_language": preferred_language,
                "candidates": candidates,
                "required_schema": {
                    "selected_video_ids": ["1 or 2 video IDs achieving highest complete coverage >=75%"],
                    "evaluations": [
                        {
                            "youtube_video_id": "string",
                            "completeness_score": 88,
                            "covered_subtopics": ["list"],
                            "missing_subtopics": ["list"],
                            "reason": "1-2 sentence rationale in preferred_language",
                        }
                    ],
                },
            },
            use_reasoning=False,
        )
        if ai_res and ai_res.get("evaluations"):
            return ai_res

        # Deterministic quality heuristic fallback based on duration, chapters, and transcript presence
        evaluations = []
        ranked = sorted(
            candidates,
            key=lambda c: (
                (25 if c.get("transcript_excerpt") else 0)
                + (20 if c.get("chapters") else 0)
                + min(35, int((c.get("duration_seconds", 0) or 0) / 60))
            ),
            reverse=True,
        )
        for idx, c in enumerate(ranked):
            has_tr = bool(c.get("transcript_excerpt"))
            has_ch = bool(c.get("chapters"))
            dur_min = (c.get("duration_seconds") or 0) / 60.0
            score = min(96, int(52 + (18 if has_tr else 0) + (12 if has_ch else 0) + min(14, dur_min * 0.6)))
            evaluations.append(
                {
                    "youtube_video_id": c["youtube_video_id"],
                    "completeness_score": score,
                    "covered_subtopics": required_subtopics if idx == 0 else required_subtopics[:2],
                    "missing_subtopics": [],
                    "reason": (
                        "Long-form lecture with structured chapters/transcript covering core and worked examples."
                        if (has_tr or has_ch or dur_min >= 12)
                        else "Student-added or candidate embeddable lecture."
                    ),
                }
            )
        selected = [ranked[0]["youtube_video_id"]] if ranked else []
        return {"selected_video_ids": selected, "evaluations": evaluations}
