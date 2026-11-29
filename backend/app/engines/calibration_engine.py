import json
from typing import Any, Dict, List

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.llm import LLMGateway
from app.db.models import (
    CareerRole,
    ConceptRating,
    DiscoverySession,
    DiscoveryTurn,
    ResumeDocument,
    RoleSkillRequirement,
    ScoringPolicy,
    Skill,
    StudentProfile,
    StudentSkill,
    User,
    UserDynamicSkill,
)


def _slugify(name: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "-" for ch in name.strip())
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-")[:75] or "skill"


class CalibrationEngine:
    def __init__(self, llm: LLMGateway) -> None:
        self.llm = llm

    async def get_active_policy(self, db: AsyncSession) -> Dict[str, Any]:
        res = await db.execute(select(ScoringPolicy).where(ScoringPolicy.is_active == True))  # noqa: E712
        policy = res.scalars().first()
        if not policy:
            raise RuntimeError("No active ScoringPolicy found in database. Run load_knowledge.")
        return policy.config_json

    async def build_dynamic_refinement_for_user(
        self,
        db: AsyncSession,
        user_id: str,
        *,
        force_regenerate: bool = False,
    ) -> List[UserDynamicSkill]:
        existing = (
            await db.execute(select(UserDynamicSkill).where(UserDynamicSkill.user_id == user_id))
        ).scalars().all()
        if existing and not force_regenerate:
            return existing

        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one()
        profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))).scalar_one_or_none()
        session = (
            await db.execute(
                select(DiscoverySession)
                .where(DiscoverySession.user_id == user_id)
                .order_by(DiscoverySession.created_at.desc())
            )
        ).scalars().first()
        resume = (
            await db.execute(
                select(ResumeDocument).where(ResumeDocument.user_id == user_id).order_by(ResumeDocument.created_at.desc())
            )
        ).scalars().first()

        turns_text: List[Dict[str, str]] = []
        if session:
            turns = (
                await db.execute(
                    select(DiscoveryTurn)
                    .where(DiscoveryTurn.session_id == session.id)
                    .order_by(DiscoveryTurn.created_at.asc())
                )
            ).scalars().all()
            turns_text = [{"speaker": t.speaker, "text": t.message_text} for t in turns[-12:]]

        role_title = ""
        if profile and profile.target_role_id:
            role_obj = (await db.execute(select(CareerRole).where(CareerRole.id == profile.target_role_id))).scalar_one_or_none()
            if role_obj:
                role_title = role_obj.title

        collected_state = session.collected_state_json if session else {}
        catalog_skills = (await db.execute(select(Skill))).scalars().all()
        catalog_by_slug = {s.slug.lower(): s for s in catalog_skills}
        catalog_by_name = {s.name.lower(): s for s in catalog_skills}

        system_prompt = await self.llm.get_system_prompt(db, "dynamic_refinement_builder")
        llm_out = await self.llm.generate_json(
            db,
            user_id=user_id,
            feature="dynamic_refinement_builder",
            system_prompt=system_prompt,
            user_payload={
                "preferred_language": user.preferred_language,
                "target_role_hint": role_title,
                "profile": {
                    "college_or_class": profile.college if profile else "",
                    "degree": profile.degree if profile else "",
                    "career_goals": profile.career_goals if profile else "",
                    "interests": profile.interests if profile else [],
                },
                "discovery_collected_state": collected_state,
                "discovery_transcript": turns_text,
                "resume_summary": resume.analysis_json if resume else None,
                "available_coding_catalog_skills": [{"slug": s.slug, "name": s.name, "concepts": s.concepts} for s in catalog_skills],
                "required_output_schema": {
                    "skills": [
                        {
                            "skill_slug": "str",
                            "skill_name": "str",
                            "domain": "str",
                            "assessment_mode": "CODING_CLI | CASE_RUBRIC",
                            "importance_weight": "float (sum ~ 1.0)",
                            "rationale": "str",
                            "concepts": ["4 to 7 granular sub-concepts to rate 1-5 stars"],
                        }
                    ]
                },
            },
            use_reasoning=True,
        )

        generated_specs: List[Dict[str, Any]] = []
        if llm_out and isinstance(llm_out.get("skills"), list) and llm_out["skills"]:
            generated_specs = llm_out["skills"]
        else:
            generated_specs = await self._fallback_specs(db, profile, collected_state, catalog_skills)

        # Ensure Communication Skills is included wherever relevant (almost every field)
        has_comm = any("communicat" in str(s.get("skill_name", "")).lower() or "articulat" in str(s.get("skill_name", "")).lower() for s in generated_specs)
        if not has_comm:
            comm_catalog = catalog_by_slug.get("structured-communication")
            generated_specs.append(
                {
                    "skill_slug": "communication-skills",
                    "skill_name": comm_catalog.name if comm_catalog else "Communication & Articulation",
                    "domain": "Communication",
                    "assessment_mode": "CASE_RUBRIC",
                    "importance_weight": 0.15,
                    "rationale": "Clear structured explanation and communication is essential in this field.",
                    "concepts": (
                        list(comm_catalog.concepts)
                        if comm_catalog and comm_catalog.concepts
                        else ["Structured Explanation", "Domain Clarity", "Confidence & Storytelling", "Active Listening"]
                    ),
                }
            )

        if force_regenerate:
            await db.execute(delete(UserDynamicSkill).where(UserDynamicSkill.user_id == user_id))
            await db.flush()

        # Normalize weights
        total_w = sum(max(0.05, float(s.get("importance_weight", 0.2))) for s in generated_specs) or 1.0
        created_rows: List[UserDynamicSkill] = []
        seen_slugs = set()

        for spec in generated_specs:
            name = str(spec.get("skill_name", "Skill")).strip()[:150]
            slug = _slugify(str(spec.get("skill_slug") or name))
            if slug in seen_slugs:
                continue
            seen_slugs.add(slug)

            linked = catalog_by_slug.get(slug) or catalog_by_name.get(name.lower())
            mode = str(spec.get("assessment_mode", "CASE_RUBRIC")).upper()
            if mode not in {"CODING_CLI", "CASE_RUBRIC"}:
                mode = linked.assessment_mode if linked else "CASE_RUBRIC"

            concepts = [str(c).strip() for c in (spec.get("concepts") or []) if str(c).strip()]
            if not concepts:
                concepts = list(linked.concepts) if linked and linked.concepts else [name]

            row = UserDynamicSkill(
                user_id=user_id,
                skill_slug=slug,
                skill_name=name,
                domain=str(spec.get("domain", "General"))[:80],
                assessment_mode=mode,
                importance_weight=round(max(0.05, float(spec.get("importance_weight", 0.2))) / total_w, 3),
                rationale=str(spec.get("rationale", "")),
                concepts=concepts,
                linked_catalog_skill_id=linked.id if linked else None,
                source="AI_DYNAMIC",
            )
            db.add(row)
            created_rows.append(row)

        await db.flush()
        return created_rows

    async def _fallback_specs(
        self,
        db: AsyncSession,
        profile: StudentProfile | None,
        collected_state: Dict[str, Any],
        catalog_skills: List[Skill],
    ) -> List[Dict[str, Any]]:
        context_blob = json.dumps(collected_state).lower()
        if profile:
            context_blob += f" {profile.college} {profile.degree} {profile.career_goals}".lower()

        # Check if user context indicates school/academic non-catalog subject (e.g., 12th maths)
        if any(k in context_blob for k in ["12th", "class 12", "board", "jee", "calculus", "integration"]):
            return [
                {
                    "skill_slug": "class-12-calculus",
                    "skill_name": "Calculus (Class 12)",
                    "domain": "Mathematics",
                    "assessment_mode": "CASE_RUBRIC",
                    "importance_weight": 0.35,
                    "rationale": "Core Class 12 calculus mastery identified from your academic goal.",
                    "concepts": ["Indefinite Integration", "Definite Integration", "Differentiation & Maxima/Minima", "Differential Equations"],
                },
                {
                    "skill_slug": "algebra-and-matrices",
                    "skill_name": "Matrices, Determinants & Algebra",
                    "domain": "Mathematics",
                    "assessment_mode": "CASE_RUBRIC",
                    "importance_weight": 0.25,
                    "rationale": "High-weightage algebra foundation for Class 12 exams.",
                    "concepts": ["Matrices Operations", "Determinants & System of Equations", "Relations & Functions"],
                },
                {
                    "skill_slug": "probability-and-vectors",
                    "skill_name": "Probability & 3D Vectors",
                    "domain": "Mathematics",
                    "assessment_mode": "CASE_RUBRIC",
                    "importance_weight": 0.25,
                    "rationale": "Essential problem-solving concepts for 12th Maths.",
                    "concepts": ["Conditional Probability & Bayes", "Vector Algebra", "3D Geometry"],
                },
            ]

        # Otherwise build dynamically from target role requirements (or claimed skills if no target role)
        skill_ids = set()
        if profile and profile.target_role_id:
            reqs = (
                await db.execute(
                    select(RoleSkillRequirement).where(RoleSkillRequirement.role_id == profile.target_role_id)
                )
            ).scalars().all()
            skill_ids.update(r.skill_id for r in reqs)
        elif profile:
            claimed = (
                await db.execute(select(StudentSkill).where(StudentSkill.profile_id == profile.id))
            ).scalars().all()
            skill_ids.update(c.skill_id for c in claimed)

        selected = [s for s in catalog_skills if s.id in skill_ids] if skill_ids else catalog_skills[:4]
        return [
            {
                "skill_slug": s.slug,
                "skill_name": s.name,
                "domain": s.domain,
                "assessment_mode": s.assessment_mode,
                "importance_weight": 1.0 / max(1, len(selected)),
                "rationale": f"Selected for your profile & target path.",
                "concepts": list(s.concepts or [s.name]),
            }
            for s in selected
        ]

    async def get_refinement_menu(self, db: AsyncSession, user_id: str) -> List[Dict[str, Any]]:
        profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))).scalar_one_or_none()
        if not profile:
            return []

        dyn_skills = await self.build_dynamic_refinement_for_user(db, user_id, force_regenerate=False)
        existing_ratings = (
            await db.execute(select(ConceptRating).where(ConceptRating.user_id == user_id))
        ).scalars().all()
        rating_map = {(r.skill_key, r.concept_name): r.star_rating for r in existing_ratings}

        menu: List[Dict[str, Any]] = []
        for ds in dyn_skills:
            concepts = [
                {
                    "concept_name": c,
                    "star_rating": rating_map.get((ds.id, c), 0),
                }
                for c in (ds.concepts or [])
            ]
            menu.append(
                {
                    "skill_id": ds.id,
                    "dynamic_skill_id": ds.id,
                    "catalog_skill_id": ds.linked_catalog_skill_id,
                    "skill_slug": ds.skill_slug,
                    "skill_name": ds.skill_name,
                    "domain": ds.domain,
                    "rationale": ds.rationale,
                    "assessment_mode": ds.assessment_mode,
                    "concepts": concepts,
                }
            )
        return menu

    def calibrate_difficulty(self, star_rating: int, policy: Dict[str, Any]) -> str:
        cal = policy["star_calibration"]
        if star_rating <= int(cal["easy_max_stars"]):
            return str(cal["default_easy_level"])
        if star_rating >= int(cal["medium_min_stars"]):
            return str(cal["default_medium_level"])
        return str(cal["default_bridge_level"])
