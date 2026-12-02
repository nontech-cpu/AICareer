from collections import defaultdict
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.llm import LLMGateway
from app.db.models import (
    AssessmentAttempt,
    CampusDriveInvite,
    CareerRole,
    CompanyRequirement,
    CompanyWorkspace,
    ConceptMastery,
    Institution,
    ScoreSnapshot,
    Skill,
    StudentProfile,
    User,
    UserDynamicSkill,
)


def _normalize_work_mode(raw: Optional[str]) -> str:
    val = (raw or "ANY").strip().upper()
    if val in {"WFH", "REMOTE", "WORK FROM HOME"}:
        return "WFH"
    if val in {"WFO", "ONSITE", "ON-SITE", "OFFICE", "WORK FROM OFFICE"}:
        return "WFO"
    if val in {"HYBRID"}:
        return "HYBRID"
    return "ANY"


class RecruiterEngine:
    def __init__(self, llm: LLMGateway) -> None:
        self.llm = llm

    async def extract_jd_requirements(
        self,
        db: AsyncSession,
        *,
        company: CompanyWorkspace,
        user_id: str,
        raw_text: str,
        source_file_name: str = "pasted_jd.txt",
    ) -> CompanyRequirement:
        skills_rows = (await db.execute(select(Skill))).scalars().all()
        roles_rows = (await db.execute(select(CareerRole).where(CareerRole.is_active == True))).scalars().all()  # noqa: E712

        catalog_skills = [{"name": s.name, "domain": s.domain, "concepts": s.concepts} for s in skills_rows]
        catalog_roles = [r.title for r in roles_rows]

        sys_prompt = await self.llm.get_system_prompt(db, "company_jd_extractor")
        llm_out = await self.llm.generate_json(
            db,
            user_id=user_id,
            feature="company_jd_extractor",
            system_prompt=sys_prompt,
            user_payload={
                "jd_text": raw_text[:18000],
                "known_roles": catalog_roles,
                "known_skills": catalog_skills,
            },
            use_reasoning=False,
        )

        if llm_out:
            extracted = {
                "role_title": str(llm_out.get("role_title") or "").strip() or "Role Match",
                "location": str(llm_out.get("location") or "Any").strip(),
                "work_mode": _normalize_work_mode(str(llm_out.get("work_mode") or "ANY")),
                "min_experience_years": float(llm_out.get("min_experience_years") or 0.0),
                "max_experience_years": float(llm_out.get("max_experience_years") or 5.0),
                "min_ai_score": float(llm_out.get("min_ai_score") or 50.0),
                "required_skills": [str(s).strip() for s in (llm_out.get("required_skills") or []) if str(s).strip()],
                "summary": str(llm_out.get("summary") or "").strip(),
                "extraction_mode": "llm",
            }
        else:
            # Structured DB-driven fallback when LLM_API_KEY is unset in dev/test
            lowered = raw_text.lower()
            matched_role = next((r.title for r in roles_rows if r.title.lower() in lowered), "Generalist")
            matched_skills: List[str] = []
            for s in skills_rows:
                if s.name.lower() in lowered or s.slug.replace("-", " ") in lowered:
                    matched_skills.append(s.name)
                for c in (s.concepts or []):
                    if c.lower() in lowered and c not in matched_skills:
                        matched_skills.append(c)
            work_mode = "ANY"
            if "remote" in lowered or "wfh" in lowered or "work from home" in lowered:
                work_mode = "WFH"
            elif "onsite" in lowered or "wfo" in lowered or "office" in lowered:
                work_mode = "WFO"
            elif "hybrid" in lowered:
                work_mode = "HYBRID"

            extracted = {
                "role_title": matched_role,
                "location": "Any",
                "work_mode": work_mode,
                "min_experience_years": 0.0,
                "max_experience_years": 5.0,
                "min_ai_score": 50.0,
                "required_skills": matched_skills[:8],
                "summary": raw_text[:200].strip(),
                "extraction_mode": "catalog_fallback",
            }

        req_row = CompanyRequirement(
            company_id=company.id,
            created_by_user_id=user_id,
            raw_jd_text=raw_text,
            source_file_name=source_file_name,
            extracted_json=extracted,
            verified_criteria_json=dict(extracted),
            is_verified_by_company=False,
        )
        db.add(req_row)
        await db.commit()
        return req_row

    async def recommend_candidates(
        self,
        db: AsyncSession,
        *,
        company: CompanyWorkspace,
        requirement: CompanyRequirement,
        override_work_mode: Optional[str] = None,
        override_location: Optional[str] = None,
        override_min_ai_score: Optional[float] = None,
    ) -> Dict[str, Any]:
        criteria = dict(requirement.verified_criteria_json or requirement.extracted_json or {})
        req_role = str(criteria.get("role_title") or "").strip().lower()
        req_location = (override_location if override_location is not None else str(criteria.get("location") or "")).strip()
        req_work_mode = _normalize_work_mode(
            override_work_mode if override_work_mode is not None else str(criteria.get("work_mode") or "ANY")
        )
        min_exp = float(criteria.get("min_experience_years") or 0.0)
        max_exp = float(criteria.get("max_experience_years") or 20.0)
        min_ai_score = float(
            override_min_ai_score if override_min_ai_score is not None else criteria.get("min_ai_score") or 0.0
        )
        req_skills: List[str] = [str(x).strip() for x in (criteria.get("required_skills") or []) if str(x).strip()]

        # STRICT MINOR PRIVACY FIREWALL: Never include SCHOOL_STUDENT rows in company queries.
        candidates = (
            await db.execute(
                select(User).where(
                    User.role == "STUDENT",
                    User.is_active == True,  # noqa: E712
                    User.learner_segment != "SCHOOL_STUDENT",
                )
            )
        ).scalars().all()
        user_ids = [u.id for u in candidates]

        profiles_map: Dict[str, StudentProfile] = {}
        latest_snap_map: Dict[str, ScoreSnapshot] = {}
        mastery_by_user: Dict[str, List[ConceptMastery]] = defaultdict(list)
        dyn_skills_by_user: Dict[str, List[UserDynamicSkill]] = defaultdict(list)
        attempts_by_user: Dict[str, List[AssessmentAttempt]] = defaultdict(list)
        inst_map: Dict[str, Institution] = {
            inst.id: inst for inst in (await db.execute(select(Institution))).scalars().all()
        }
        roles_map: Dict[str, str] = {
            r.id: r.title for r in (await db.execute(select(CareerRole))).scalars().all()
        }
        existing_invites = (
            await db.execute(
                select(CampusDriveInvite).where(
                    CampusDriveInvite.company_id == company.id,
                    CampusDriveInvite.requirement_id == requirement.id,
                )
            )
        ).scalars().all()
        invited_inst_ids = {inv.institution_id: inv.status for inv in existing_invites}

        if user_ids:
            for p in (await db.execute(select(StudentProfile).where(StudentProfile.user_id.in_(user_ids)))).scalars().all():
                profiles_map[p.user_id] = p

            snaps = (
                await db.execute(
                    select(ScoreSnapshot)
                    .where(ScoreSnapshot.user_id.in_(user_ids))
                    .order_by(ScoreSnapshot.created_at.desc())
                )
            ).scalars().all()
            for sn in snaps:
                if sn.user_id not in latest_snap_map:
                    latest_snap_map[sn.user_id] = sn

            for cm in (await db.execute(select(ConceptMastery).where(ConceptMastery.user_id.in_(user_ids)))).scalars().all():
                mastery_by_user[cm.user_id].append(cm)

            for ds in (await db.execute(select(UserDynamicSkill).where(UserDynamicSkill.user_id.in_(user_ids)))).scalars().all():
                dyn_skills_by_user[ds.user_id].append(ds)

            for att in (await db.execute(select(AssessmentAttempt).where(AssessmentAttempt.user_id.in_(user_ids)))).scalars().all():
                attempts_by_user[att.user_id].append(att)

        direct_candidates: List[Dict[str, Any]] = []
        campus_buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

        req_loc_lower = req_location.lower()
        ignore_loc = not req_loc_lower or req_loc_lower in {"any", "all", "india", "anywhere"}

        for u in candidates:
            prof = profiles_map.get(u.id)
            if not prof:
                continue

            snap = latest_snap_map.get(u.id)
            ai_score = round(float(snap.ai_verified_score), 1) if snap else 0.0
            claimed_score = round(float(snap.self_reported_score), 1) if snap else 0.0
            if ai_score < min_ai_score:
                continue

            city = (prof.city or "").strip()
            relocate_list = [str(c).strip().lower() for c in (prof.willing_to_relocate or [])]
            loc_match = 1.0
            if not ignore_loc:
                if req_loc_lower in city.lower():
                    loc_match = 1.0
                elif any(req_loc_lower in rel or "anywhere" in rel for rel in relocate_list):
                    loc_match = 0.85
                elif prof.work_mode_preference == "WFH" and req_work_mode in {"WFH", "ANY"}:
                    loc_match = 0.9
                else:
                    loc_match = 0.25

            # Work-mode filter
            cand_mode = (prof.work_mode_preference or "ANY").upper()
            if req_work_mode != "ANY" and cand_mode != "ANY" and cand_mode != req_work_mode:
                continue

            exp = float(prof.experience_years or 0.0)
            # Campus students are typically 0-1 yr freshers unless experienced
            exp_in_range = (min_exp - 0.5) <= exp <= (max_exp + 1.5)
            exp_match = 1.0 if exp_in_range else 0.35

            # Skill & subtopic verified mastery map
            mastery_rows = mastery_by_user.get(u.id, [])
            skill_scores: Dict[str, float] = {}
            for req_sk in req_skills:
                r_low = req_sk.lower()
                matched_vals = [
                    float(cm.mastery_score)
                    for cm in mastery_rows
                    if r_low in (cm.skill_name or "").lower() or r_low in (cm.concept_name or "").lower()
                ]
                if matched_vals:
                    skill_scores[req_sk] = round(sum(matched_vals) / len(matched_vals), 1)
                else:
                    # Check if dynamic skill is at least claimed
                    has_dyn = any(
                        r_low in (ds.skill_name or "").lower() or any(r_low in c.lower() for c in (ds.concepts or []))
                        for ds in dyn_skills_by_user.get(u.id, [])
                    )
                    skill_scores[req_sk] = 15.0 if has_dyn else 0.0

            avg_skill_match = (
                sum(skill_scores.values()) / len(skill_scores) if skill_scores else ai_score
            )
            target_title = roles_map.get(prof.target_role_id or "", "") or (prof.career_goals or "")
            role_bonus = 10.0 if req_role and req_role in target_title.lower() else 0.0

            # Deterministic Transparent Fit Formula:
            # 45% Verified theAIScore + 30% Subtopic Mastery + 15% Location + 10% Exp (+ role fit bonus capped at 100)
            match_score = round(
                min(
                    100.0,
                    (0.45 * ai_score)
                    + (0.30 * avg_skill_match)
                    + (15.0 * loc_match)
                    + (10.0 * exp_match)
                    + (0.5 * role_bonus),
                ),
                1,
            )

            eval_attempts = [a for a in attempts_by_user.get(u.id, []) if a.status == "EVALUATED"]
            copy_risk = (
                (eval_attempts[-1].consistency_evaluation_json or {}).get("copy_risk_flag", "LOW")
                if eval_attempts
                else "LOW"
            )
            strong_topics = [
                f"{cm.concept_name} ({round(cm.mastery_score)}%)"
                for cm in sorted(mastery_rows, key=lambda c: c.mastery_score, reverse=True)
                if cm.mastery_score >= 65.0
            ][:3]

            # Pool routing: Personal B2C & Alumni (opt-in) go to Direct Candidates;
            # Active College students go to TPO-Routed Campus Pool (never bypassed behind TPO!)
            is_direct_pool = u.learner_segment in {"PERSONAL", "COLLEGE_ALUMNI"}
            if is_direct_pool:
                if not prof.open_to_hire:
                    continue
                direct_candidates.append(
                    {
                        "user_id": u.id,
                        "full_name": u.full_name or u.email.split("@")[0],
                        "email": u.email,
                        "learner_segment": u.learner_segment,
                        "target_goal": target_title or "Verified Candidate",
                        "city": city or "Remote / Flexible",
                        "work_mode_preference": cand_mode,
                        "experience_years": exp,
                        "the_ai_score": ai_score,
                        "claimed_score": claimed_score,
                        "match_score": match_score,
                        "skill_scores": skill_scores,
                        "copy_risk": copy_risk,
                        "strong_topics": strong_topics,
                    }
                )
            elif u.learner_segment == "COLLEGE_STUDENT" and u.institution_id:
                inst = inst_map.get(u.institution_id)
                if not inst or inst.institution_type != "COLLEGE" or inst.campus_hiring_mode != "TPO_ROUTED_HIRING":
                    continue
                if not ignore_loc and req_loc_lower not in (inst.city or "").lower() and loc_match < 0.7:
                    continue
                campus_buckets[inst.id].append(
                    {
                        "ai_score": ai_score,
                        "claimed_score": claimed_score,
                        "match_score": match_score,
                        "skill_scores": skill_scores,
                    }
                )

        direct_candidates.sort(key=lambda r: (r["match_score"], r["the_ai_score"]), reverse=True)
        for idx, row in enumerate(direct_candidates, start=1):
            row["rank"] = idx

        campus_pools: List[Dict[str, Any]] = []
        for inst_id, items in campus_buckets.items():
            inst = inst_map[inst_id]
            skill_avgs: Dict[str, float] = {}
            for req_sk in req_skills:
                vals = [it["skill_scores"].get(req_sk, 0.0) for it in items]
                skill_avgs[req_sk] = round(sum(vals) / max(1, len(vals)), 1)
            campus_pools.append(
                {
                    "institution_id": inst.id,
                    "institution_name": inst.name,
                    "city": inst.city or "India",
                    "eligible_count": len(items),
                    "avg_ai_score": round(sum(it["ai_score"] for it in items) / len(items), 1),
                    "avg_claimed_score": round(sum(it["claimed_score"] for it in items) / len(items), 1),
                    "avg_match_score": round(sum(it["match_score"] for it in items) / len(items), 1),
                    "skill_averages": skill_avgs,
                    "invite_status": invited_inst_ids.get(inst.id),
                }
            )
        campus_pools.sort(key=lambda p: (p["avg_match_score"], p["eligible_count"]), reverse=True)

        return {
            "requirement_id": requirement.id,
            "is_verified_by_company": requirement.is_verified_by_company,
            "criteria": {
                **criteria,
                "location": req_location or "Any",
                "work_mode": req_work_mode,
                "min_ai_score": min_ai_score,
            },
            "direct_candidates": direct_candidates,
            "campus_pools": campus_pools,
            "privacy_notice": "School (Class 10–12) cohorts are isolated and never returned in company recommendations. Active college batches appear anonymized for TPO-routed campus drives.",
        }
