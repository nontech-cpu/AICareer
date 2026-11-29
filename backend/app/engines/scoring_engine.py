from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AssessmentAttempt,
    CareerPlan,
    CareerRole,
    ConceptMastery,
    ConceptRating,
    DailySessionCheckin,
    ProfileItem,
    ResumeDocument,
    ScoreSnapshot,
    StudentProfile,
    StudentSkill,
    User,
    UserDynamicSkill,
)
from app.engines.calibration_engine import CalibrationEngine


class ScoringEngine:
    def __init__(self, calibration: CalibrationEngine) -> None:
        self.calibration = calibration

    async def recompute_and_save(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        trigger_reason: str,
    ) -> ScoreSnapshot:
        policy = await self.calibration.get_active_policy(db)
        ai_policy = policy.get("ai_score_policy", {"verified_skills_weight": 0.80, "consistency_streak_weight": 0.20, "max_streak_days_for_full_credit": 30})

        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one()
        profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))).scalar_one_or_none()
        if not profile:
            raise ValueError("Student profile does not exist")

        role: Optional[CareerRole] = None
        if profile.target_role_id:
            role = (await db.execute(select(CareerRole).where(CareerRole.id == profile.target_role_id))).scalar_one_or_none()

        weights = role.scoring_weights if role else {"resume": 0.15, "skills": 0.45, "projects": 0.25, "communication": 0.15}

        # 1. Resume Score (strictly independent of verified skill score)
        latest_resume = (
            await db.execute(
                select(ResumeDocument).where(ResumeDocument.user_id == user_id).order_by(ResumeDocument.created_at.desc())
            )
        ).scalars().first()
        resume_score: Optional[float] = None
        if latest_resume:
            qa = latest_resume.analysis_json.get("quality_analysis", {})
            c1 = float(qa.get("clarity_score", 40.0))
            c2 = float(qa.get("completeness_score", 40.0))
            c3 = float(qa.get("structure_score", 40.0))
            resume_score = round((c1 + c2 + c3) / 3.0, 1)

        # 2. Dynamic Skills, Self-Reported Score (<Name>Score) vs Real Verified Score (theAIScore)
        dyn_skills = (
            await db.execute(select(UserDynamicSkill).where(UserDynamicSkill.user_id == user_id))
        ).scalars().all()
        if not dyn_skills:
            dyn_skills = await self.calibration.build_dynamic_refinement_for_user(db, user_id, force_regenerate=False)

        concept_ratings = (
            await db.execute(select(ConceptRating).where(ConceptRating.user_id == user_id))
        ).scalars().all()
        ratings_by_key: Dict[str, List[int]] = {}
        for cr in concept_ratings:
            ratings_by_key.setdefault(cr.skill_key, []).append(cr.star_rating)

        attempts = (
            await db.execute(
                select(AssessmentAttempt).where(
                    AssessmentAttempt.user_id == user_id,
                    AssessmentAttempt.status == "EVALUATED",
                )
            )
        ).scalars().all()
        attempts_by_dyn: Dict[str, List[AssessmentAttempt]] = {}
        for a in attempts:
            key = a.dynamic_skill_id or a.skill_id or ""
            if key:
                attempts_by_dyn.setdefault(key, []).append(a)

        student_skills = (
            await db.execute(select(StudentSkill).where(StudentSkill.profile_id == profile.id))
        ).scalars().all()
        ss_by_cat = {s.skill_id: s for s in student_skills}

        skill_breakdown: List[Dict[str, Any]] = []
        self_reported_weighted_sum = 0.0
        verified_weighted_sum = 0.0
        total_req_weight = 0.0

        for ds in dyn_skills:
            ds_attempts = attempts_by_dyn.get(ds.id, [])
            if not ds_attempts and ds.linked_catalog_skill_id:
                ds_attempts = attempts_by_dyn.get(ds.linked_catalog_skill_id, [])

            ds_ratings = ratings_by_key.get(ds.id, [])
            avg_stars = sum(ds_ratings) / len(ds_ratings) if ds_ratings else 0.0
            ss = ss_by_cat.get(ds.linked_catalog_skill_id) if ds.linked_catalog_skill_id else None

            # Self-reported confidence percentage (0..100)
            if avg_stars > 0:
                sr_val = round(avg_stars * 20.0, 1)
            elif ss:
                sr_val = round(float(ss.claimed_level) * 20.0, 1)
            else:
                sr_val = 25.0

            # Real Verified Score starts strictly at 0.0 until practically assessed!
            if ds_attempts:
                latest_a = sorted(ds_attempts, key=lambda x: x.submitted_at or x.started_at)[-1]
                ev_status = latest_a.evidence_awarded
                ver_val = round(float(latest_a.mathematical_score or 0.0), 1)
            elif ss and ss.evidence_status == "PRACTICAL_VERIFIED":
                ev_status = ss.evidence_status
                ver_val = round(float(ss.verified_level) * 20.0, 1)
            else:
                ev_status = "SELF_REPORTED" if avg_stars > 0 or ss else "EVIDENCE_PENDING"
                ver_val = 0.0

            w = float(ds.importance_weight or 0.2)
            self_reported_weighted_sum += sr_val * w
            verified_weighted_sum += ver_val * w
            total_req_weight += w

            skill_breakdown.append(
                {
                    "skill_id": ds.id,
                    "skill_name": ds.skill_name,
                    "domain": ds.domain,
                    "evidence_status": ev_status,
                    "self_reported_score": sr_val,
                    "verified_score": ver_val,
                    "weight": w,
                }
            )

        avg_self_skill = round(self_reported_weighted_sum / total_req_weight, 1) if total_req_weight > 0 else 0.0
        verified_skill_score = round(verified_weighted_sum / total_req_weight, 1) if total_req_weight > 0 else 0.0

        # Projects & Experience Score (contributes to Self-Reported Baseline)
        items = (
            await db.execute(select(ProfileItem).where(ProfileItem.profile_id == profile.id))
        ).scalars().all()
        confirmed_projects = [i for i in items if i.item_type in {"PROJECT", "EXPERIENCE"} and i.confirmation_status != "UNCONFIRMED"]
        unconfirmed_projects = [i for i in items if i.item_type in {"PROJECT", "EXPERIENCE"} and i.confirmation_status == "UNCONFIRMED"]
        projects_score = round(min(100.0, len(confirmed_projects) * 28.0 + len(unconfirmed_projects) * 12.0 + (15.0 if items else 0.0)), 1)

        # Communication Score: 0 until verified via Viva/Logic Check (self-reported comm shows in SelfReportedScore)
        if attempts:
            comm_vals = [float(a.consistency_evaluation_json.get("logic_consistency_score", 0.0)) for a in attempts]
            communication_score = round(sum(comm_vals) / len(comm_vals), 1)
        else:
            communication_score = 0.0

        # 3. <CandidateName>Score (Self-Reported Score from Resume + Discovery + 1-5 Star Self-Ratings)
        sr_parts = [avg_self_skill]
        if resume_score is not None:
            sr_parts.append(resume_score)
        if items:
            sr_parts.append(projects_score)
        self_reported_score = round(sum(sr_parts) / len(sr_parts), 1) if sr_parts else 0.0

        # 4. theAIScore (Starts at 0.0; grows ONLY with Verified Skill Tests + Everyday Timeline Session Consistency)
        checkin_count = (
            await db.execute(select(func.count(DailySessionCheckin.id)).where(DailySessionCheckin.user_id == user_id))
        ).scalar_one()
        active_plan = (
            await db.execute(
                select(CareerPlan).where(CareerPlan.user_id == user_id, CareerPlan.is_active == True)  # noqa: E712
            )
        ).scalars().first()
        streak_days = active_plan.streak_days if active_plan else int(checkin_count)

        max_streak_ref = float(ai_policy.get("max_streak_days_for_full_credit", 30))
        consistency_pct = min(100.0, (float(max(checkin_count, streak_days)) / max_streak_ref) * 100.0) if (checkin_count or streak_days) else 0.0

        if not attempts and checkin_count == 0:
            ai_verified_score = 0.0
        else:
            w_ver = float(ai_policy.get("verified_skills_weight", 0.80))
            w_str = float(ai_policy.get("consistency_streak_weight", 0.20))
            ai_verified_score = round((verified_skill_score * w_ver) + (consistency_pct * w_str), 1)

        first_name = (user.full_name.strip().split()[0] if user.full_name and user.full_name.strip() else "Your")
        candidate_score_label = f"{first_name}Score"
        has_practical = any(a.evidence_awarded == "PRACTICAL_VERIFIED" for a in attempts)

        mastered_concepts = (
            await db.execute(select(ConceptMastery).where(ConceptMastery.user_id == user_id))
        ).scalars().all()
        mastery_summary = {
            "total_assessed": len(mastered_concepts),
            "mastered_count": len([c for c in mastered_concepts if c.status == "MASTERED"]),
            "items": [
                {
                    "skill_name": c.skill_name,
                    "concept_name": c.concept_name,
                    "mastery_score": c.mastery_score,
                    "status": c.status,
                }
                for c in mastered_concepts[:20]
            ],
        }

        improvement_actions: List[str] = []
        if ai_verified_score == 0.0:
            improvement_actions.append("theAIScore starts at 0%. Configure your 3/6-month Timeline Plan and pass your first component verification to raise it.")
        if any(s["verified_score"] == 0.0 for s in skill_breakdown):
            improvement_actions.append("Verify unassessed skills in the Coding CLI / Case Studio and explain your logic cleanly.")
        if checkin_count == 0:
            improvement_actions.append("Complete today's session check-in on your 3D Timeline to start your consistency streak.")

        snapshot = ScoreSnapshot(
            user_id=user_id,
            target_role_id=role.id if role else None,
            is_provisional_baseline=not has_practical,
            self_reported_score=self_reported_score,
            ai_verified_score=ai_verified_score,
            overall_readiness=ai_verified_score,
            resume_score=resume_score,
            skill_score=verified_skill_score,
            projects_score=projects_score,
            communication_score=communication_score,
            trigger_reason=trigger_reason,
            explanation_json={
                "candidate_score_label": candidate_score_label,
                "role_title": role.title if role else (profile.career_goals[:60] or "Personalized Path"),
                "role_weights": weights,
                "consistency_pct": round(consistency_pct, 1),
                "checkin_count": int(checkin_count),
                "skill_breakdown": skill_breakdown,
                "concept_mastery_summary": mastery_summary,
                "improvement_actions": improvement_actions,
            },
        )
        db.add(snapshot)
        await db.flush()
        return snapshot
