from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.llm import LLMGateway
from app.db.models import (
    AssessmentAttempt,
    CareerPlan,
    CareerRole,
    ConceptRating,
    DailyMockTest,
    DiscoverySession,
    PlanTask,
    StudentProfile,
    User,
    UserDynamicSkill,
)
from app.engines.calibration_engine import CalibrationEngine


class PlanningEngine:
    def __init__(self, calibration: CalibrationEngine, llm: LLMGateway) -> None:
        self.calibration = calibration
        self.llm = llm

    async def regenerate_plan(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        trigger_reason: str,
        duration_days: Optional[int] = None,
        daily_hours: Optional[float] = None,
        mark_configured: Optional[bool] = None,
    ) -> CareerPlan:
        policy = await self.calibration.get_active_policy(db)
        mock_cfg = policy["daily_mock_policy"]

        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one()
        profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))).scalar_one_or_none()
        if not profile:
            raise ValueError("StudentProfile missing")

        session = (
            await db.execute(
                select(DiscoverySession)
                .where(DiscoverySession.user_id == user_id)
                .order_by(DiscoverySession.created_at.desc())
            )
        ).scalars().first()
        collected_state = session.collected_state_json if session else {}

        role_obj = None
        if profile.target_role_id:
            role_obj = (await db.execute(select(CareerRole).where(CareerRole.id == profile.target_role_id))).scalar_one_or_none()

        goal_label = (
            (role_obj.title if role_obj else "")
            or str(collected_state.get("target_role_title", ""))
            or profile.career_goals
            or "Personalized Career & Study Path"
        )[:200]

        prev_active_plan = (
            await db.execute(
                select(CareerPlan).where(CareerPlan.user_id == user_id, CareerPlan.is_active == True)  # noqa: E712
            )
        ).scalars().first()

        eff_duration = duration_days or (prev_active_plan.duration_days if prev_active_plan else 90)
        eff_hours = daily_hours or (prev_active_plan.daily_hours if prev_active_plan else 2.0)
        eff_day_idx = prev_active_plan.current_day_index if prev_active_plan else 1
        eff_streak = prev_active_plan.streak_days if prev_active_plan else 0
        eff_configured = mark_configured if mark_configured is not None else (prev_active_plan.is_timeline_configured if prev_active_plan else False)

        custom_tasks_to_keep: List[PlanTask] = []
        if prev_active_plan:
            custom_tasks_to_keep = (
                await db.execute(
                    select(PlanTask).where(
                        PlanTask.plan_id == prev_active_plan.id,
                        PlanTask.is_user_customized == True,  # noqa: E712
                    )
                )
            ).scalars().all()

        prev_plans = (await db.execute(select(CareerPlan).where(CareerPlan.user_id == user_id))).scalars().all()
        next_version = max((p.version for p in prev_plans), default=0) + 1
        await db.execute(update(CareerPlan).where(CareerPlan.user_id == user_id).values(is_active=False))

        plan = CareerPlan(
            user_id=user_id,
            target_role_id=role_obj.id if role_obj else None,
            target_goal_label=goal_label,
            duration_days=eff_duration,
            daily_hours=eff_hours,
            current_day_index=eff_day_idx,
            streak_days=eff_streak,
            is_timeline_configured=eff_configured,
            version=next_version,
            trigger_reason=trigger_reason[:255],
            is_active=True,
        )
        db.add(plan)
        await db.flush()

        dyn_skills = await self.calibration.build_dynamic_refinement_for_user(db, user_id, force_regenerate=False)
        dyn_by_slug = {ds.skill_slug: ds for ds in dyn_skills}

        concept_ratings = (
            await db.execute(select(ConceptRating).where(ConceptRating.user_id == user_id))
        ).scalars().all()
        ratings_by_skill: Dict[str, List[ConceptRating]] = {}
        for cr in concept_ratings:
            ratings_by_skill.setdefault(cr.skill_key, []).append(cr)

        attempts = (
            await db.execute(
                select(AssessmentAttempt).where(
                    AssessmentAttempt.user_id == user_id,
                    AssessmentAttempt.status == "EVALUATED",
                )
            )
        ).scalars().all()
        latest_score_by_dyn: Dict[str, float] = {}
        for a in attempts:
            key = a.dynamic_skill_id or a.skill_id or ""
            if key and a.mathematical_score is not None:
                latest_score_by_dyn[key] = float(a.mathematical_score)

        system_prompt = await self.llm.get_system_prompt(db, "dynamic_work_plan")
        llm_plan = await self.llm.generate_json(
            db,
            user_id=user_id,
            feature="dynamic_work_plan",
            system_prompt=system_prompt,
            user_payload={
                "preferred_language": user.preferred_language,
                "goal_label": goal_label,
                "duration_days": eff_duration,
                "daily_hours": eff_hours,
                "student_background": {
                    "college_or_class": profile.college,
                    "degree": profile.degree,
                    "career_goals": profile.career_goals,
                    "discovery_state": collected_state,
                },
                "skills_and_star_ratings": [
                    {
                        "skill_slug": ds.skill_slug,
                        "skill_name": ds.skill_name,
                        "assessment_mode": ds.assessment_mode,
                        "latest_assessed_score": latest_score_by_dyn.get(ds.id),
                        "concept_ratings": [
                            {"concept": cr.concept_name, "stars": cr.star_rating}
                            for cr in ratings_by_skill.get(ds.id, [])
                        ],
                    }
                    for ds in dyn_skills
                ],
                "required_output_schema": {
                    "tasks": [
                        {
                            "skill_slug": "must match one of skills_and_star_ratings.skill_slug",
                            "title": "specific individualized milestone title",
                            "description": "concrete tailored steps",
                            "expected_outcome": "verifiable milestone",
                            "estimated_hours": "float",
                            "day_start": "int (>=1)",
                            "day_end": f"int (<= {eff_duration})",
                            "daily_session_goal": "concise everyday action for this phase",
                            "priority_rank": "int (1..N)",
                            "rationale": "why this milestone fits this user's star ratings & timeline",
                            "dependency_skill_slugs": ["str"],
                        }
                    ]
                },
            },
            use_reasoning=True,
        )

        weak_threshold = float(mock_cfg["weak_score_threshold"])
        created_tasks_meta: List[Dict[str, Any]] = []

        if llm_plan and isinstance(llm_plan.get("tasks"), list) and llm_plan["tasks"]:
            total_n = len(llm_plan["tasks"])
            span = max(1, eff_duration // max(1, total_n))
            for idx, item in enumerate(llm_plan["tasks"], start=1):
                slug = str(item.get("skill_slug", "")).strip()
                ds = dyn_by_slug.get(slug) or (dyn_skills[0] if dyn_skills else None)
                if not ds:
                    continue
                assessed = latest_score_by_dyn.get(ds.id)
                status = "VERIFIED" if (assessed is not None and assessed >= weak_threshold) else "PENDING"
                d_start = int(item.get("day_start", ((idx - 1) * span) + 1))
                d_end = int(item.get("day_end", min(eff_duration, idx * span)))
                if d_end < d_start:
                    d_end = min(eff_duration, d_start + span - 1)
                db.add(
                    PlanTask(
                        plan_id=plan.id,
                        skill_id=ds.linked_catalog_skill_id,
                        dynamic_skill_id=ds.id,
                        skill_name=ds.skill_name,
                        assessment_mode=ds.assessment_mode,
                        title=str(item.get("title", f"Master {ds.skill_name}"))[:200],
                        description=str(item.get("description", ds.rationale or ds.skill_name)),
                        expected_outcome=str(item.get("expected_outcome", "Complete verification & logic check")),
                        estimated_hours=float(item.get("estimated_hours", max(1.0, span * eff_hours))),
                        day_start=d_start,
                        day_end=d_end,
                        daily_session_goal=str(item.get("daily_session_goal", f"Spend {eff_hours}h/day practicing {ds.skill_name} & logging session progress.")),
                        priority_rank=int(item.get("priority_rank", idx)),
                        rationale=str(item.get("rationale", ds.rationale or "Calibrated to your profile.")),
                        dependency_skill_slugs=[str(d) for d in (item.get("dependency_skill_slugs") or [])],
                        status=status,
                        is_user_customized=False,
                    )
                )
                created_tasks_meta.append({"ds": ds, "status": status, "priority": int(item.get("priority_rank", idx))})
        else:
            scored: List[Dict[str, Any]] = []
            for ds in dyn_skills:
                crs = ratings_by_skill.get(ds.id, [])
                avg_star = sum(c.star_rating for c in crs) / len(crs) if crs else 2.5
                weak_concepts = [c.concept_name for c in crs if c.star_rating <= 2]
                high_concepts = [c.concept_name for c in crs if c.star_rating >= 4]
                assessed = latest_score_by_dyn.get(ds.id)

                weakness_boost = 3.0 if (assessed is not None and assessed < weak_threshold) else 0.0
                verified_decay = -4.0 if (assessed is not None and assessed >= weak_threshold) else 0.0
                star_gap = max(0.0, 4.0 - avg_star)
                prio = (float(ds.importance_weight) * 10.0) + star_gap + weakness_boost + verified_decay

                if assessed is not None and assessed < weak_threshold:
                    rationale = f"Prioritized: score {assessed}% is below {weak_threshold}%."
                    focus = f"Rebuild foundations & retake verification for {ds.skill_name}."
                elif weak_concepts:
                    rationale = f"Low star ratings ({', '.join(weak_concepts[:3])}) — start with Easy daily drills."
                    focus = f"Daily practice on {', '.join(weak_concepts[:3])}."
                elif high_concepts:
                    rationale = f"High confidence ({', '.join(high_concepts[:2])}) — prove mastery in Verification Studio."
                    focus = f"Validate {ds.skill_name} via anti-cheat challenge + logic explanation."
                else:
                    rationale = ds.rationale or f"Core milestone for {goal_label}."
                    focus = f"Practice & verify {ds.skill_name}."

                status = "VERIFIED" if (assessed is not None and assessed >= weak_threshold) else "PENDING"
                scored.append({"ds": ds, "prio": prio, "rationale": rationale, "focus": focus, "status": status})

            scored.sort(key=lambda x: x["prio"], reverse=True)
            total_n = max(1, len(scored))
            span = max(1, eff_duration // total_n)

            for rank, item in enumerate(scored, start=1):
                ds = item["ds"]
                d_start = ((rank - 1) * span) + 1
                d_end = eff_duration if rank == total_n else min(eff_duration, rank * span)
                db.add(
                    PlanTask(
                        plan_id=plan.id,
                        skill_id=ds.linked_catalog_skill_id,
                        dynamic_skill_id=ds.id,
                        skill_name=ds.skill_name,
                        assessment_mode=ds.assessment_mode,
                        title=f"Phase {rank}: {ds.skill_name}",
                        description=item["focus"],
                        expected_outcome=f"Verify {ds.skill_name} (65%+) & maintain daily session streak.",
                        estimated_hours=round(max(2.0, (d_end - d_start + 1) * eff_hours * 0.5), 1),
                        day_start=d_start,
                        day_end=d_end,
                        daily_session_goal=f"{eff_hours}h/day: {item['focus']} + 1 daily mock.",
                        priority_rank=rank,
                        rationale=item["rationale"],
                        dependency_skill_slugs=[],
                        status=item["status"],
                        is_user_customized=False,
                    )
                )
                created_tasks_meta.append({"ds": ds, "status": item["status"], "priority": rank})

        base_rank = len(created_tasks_meta) + 1
        for offset, ct in enumerate(custom_tasks_to_keep):
            db.add(
                PlanTask(
                    plan_id=plan.id,
                    skill_id=ct.skill_id,
                    dynamic_skill_id=ct.dynamic_skill_id,
                    skill_name=ct.skill_name,
                    assessment_mode=ct.assessment_mode,
                    title=ct.title,
                    description=ct.description,
                    expected_outcome=ct.expected_outcome,
                    estimated_hours=ct.estimated_hours,
                    day_start=ct.day_start,
                    day_end=ct.day_end,
                    daily_session_goal=ct.daily_session_goal,
                    priority_rank=base_rank + offset,
                    rationale=ct.rationale,
                    dependency_skill_slugs=ct.dependency_skill_slugs,
                    status=ct.status,
                    is_user_customized=True,
                    user_notes=ct.user_notes,
                )
            )

        old_pending_mocks = (
            await db.execute(
                select(DailyMockTest).where(
                    DailyMockTest.user_id == user_id,
                    DailyMockTest.status == "PENDING",
                )
            )
        ).scalars().all()
        for m in old_pending_mocks:
            await db.delete(m)

        active_items = [t for t in created_tasks_meta if t["status"] != "VERIFIED"] or created_tasks_meta
        mocks_per_day = int(mock_cfg["mocks_per_day"])
        days_horizon = int(mock_cfg["days_horizon"])
        today = date.today()
        mock_idx = 0

        if active_items:
            for day_offset in range(days_horizon):
                sched_date = today + timedelta(days=day_offset)
                for _ in range(mocks_per_day):
                    ds: UserDynamicSkill = active_items[mock_idx % len(active_items)]["ds"]
                    skill_crs = ratings_by_skill.get(ds.id, [])
                    if skill_crs:
                        sorted_crs = sorted(skill_crs, key=lambda c: c.star_rating)
                        picked_cr = sorted_crs[0] if mock_idx % 2 == 0 else sorted_crs[-1]
                        concept_name = picked_cr.concept_name
                        diff = self.calibration.calibrate_difficulty(picked_cr.star_rating, policy)
                    else:
                        concept_name = ds.concepts[0] if ds.concepts else ds.skill_name
                        diff = "EASY"

                    db.add(
                        DailyMockTest(
                            user_id=user_id,
                            plan_id=plan.id,
                            skill_id=ds.linked_catalog_skill_id,
                            dynamic_skill_id=ds.id,
                            skill_name=ds.skill_name,
                            assessment_mode=ds.assessment_mode,
                            concept_name=concept_name,
                            difficulty=diff,
                            scheduled_date=sched_date,
                            status="PENDING",
                        )
                    )
                    mock_idx += 1

        await db.flush()
        return plan
