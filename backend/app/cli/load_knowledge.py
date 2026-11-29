import asyncio
import json
from pathlib import Path
from typing import Dict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import (
    Base,
    CareerRole,
    PromptTemplate,
    RoleSkillRequirement,
    ScoringPolicy,
    Skill,
    SkillPrerequisite,
    SupportedLanguage,
    SystemPreferenceCatalog,
)
from app.db.session import AsyncSessionLocal, engine


async def load_knowledge_into_db(db: AsyncSession, knowledge_dir: Path) -> Dict[str, int]:
    career_data = json.loads((knowledge_dir / "career_knowledge.json").read_text(encoding="utf-8"))
    langs_data = json.loads((knowledge_dir / "supported_languages.json").read_text(encoding="utf-8"))
    policy_data = json.loads((knowledge_dir / "scoring_policies.json").read_text(encoding="utf-8"))
    prompts_data = json.loads((knowledge_dir / "system_prompts.json").read_text(encoding="utf-8"))
    pref_langs = json.loads((knowledge_dir / "preferred_languages.json").read_text(encoding="utf-8"))

    role_map: Dict[str, CareerRole] = {}
    for r in career_data["roles"]:
        existing = (await db.execute(select(CareerRole).where(CareerRole.slug == r["slug"]))).scalar_one_or_none()
        if existing:
            existing.title = r["title"]
            existing.category = r["category"]
            existing.description = r["description"]
            existing.requires_coding_cli = r["requires_coding_cli"]
            existing.scoring_weights = r["scoring_weights"]
            role_map[r["slug"]] = existing
        else:
            obj = CareerRole(
                slug=r["slug"],
                title=r["title"],
                category=r["category"],
                description=r["description"],
                requires_coding_cli=r["requires_coding_cli"],
                scoring_weights=r["scoring_weights"],
                is_active=True,
            )
            db.add(obj)
            role_map[r["slug"]] = obj
    await db.flush()

    skill_map: Dict[str, Skill] = {}
    for s in career_data["skills"]:
        existing = (await db.execute(select(Skill).where(Skill.slug == s["slug"]))).scalar_one_or_none()
        if existing:
            existing.name = s["name"]
            existing.domain = s["domain"]
            existing.assessment_mode = s["assessment_mode"]
            existing.description = s["description"]
            existing.concepts = s["concepts"]
            skill_map[s["slug"]] = existing
        else:
            obj = Skill(
                slug=s["slug"],
                name=s["name"],
                domain=s["domain"],
                assessment_mode=s["assessment_mode"],
                description=s["description"],
                concepts=s["concepts"],
            )
            db.add(obj)
            skill_map[s["slug"]] = obj
    await db.flush()

    for req in career_data["role_skill_requirements"]:
        role_id = role_map[req["role_slug"]].id
        skill_id = skill_map[req["skill_slug"]].id
        existing = (
            await db.execute(
                select(RoleSkillRequirement).where(
                    RoleSkillRequirement.role_id == role_id,
                    RoleSkillRequirement.skill_id == skill_id,
                )
            )
        ).scalar_one_or_none()
        if existing:
            existing.required_level = req["required_level"]
            existing.importance_weight = req["importance_weight"]
            existing.is_mandatory = req["is_mandatory"]
        else:
            db.add(
                RoleSkillRequirement(
                    role_id=role_id,
                    skill_id=skill_id,
                    required_level=req["required_level"],
                    importance_weight=req["importance_weight"],
                    is_mandatory=req["is_mandatory"],
                )
            )

    for edge in career_data["skill_prerequisites"]:
        skill_id = skill_map[edge["skill_slug"]].id
        prereq_id = skill_map[edge["prerequisite_slug"]].id
        existing = (
            await db.execute(
                select(SkillPrerequisite).where(
                    SkillPrerequisite.skill_id == skill_id,
                    SkillPrerequisite.prerequisite_skill_id == prereq_id,
                )
            )
        ).scalar_one_or_none()
        if not existing:
            db.add(SkillPrerequisite(skill_id=skill_id, prerequisite_skill_id=prereq_id))

    for lang in langs_data["languages"]:
        existing = (
            await db.execute(select(SupportedLanguage).where(SupportedLanguage.slug == lang["slug"]))
        ).scalar_one_or_none()
        if existing:
            existing.display_name = lang["display_name"]
            existing.editor_mode = lang["editor_mode"]
            existing.file_extension = lang["file_extension"]
            existing.runner_command = lang["runner_command"]
            existing.compile_command = lang.get("compile_command")
            existing.starter_template = lang["starter_template"]
            existing.is_enabled = lang["is_enabled"]
        else:
            db.add(SupportedLanguage(**lang))

    policy_key = policy_data["policy_key"]
    existing_policy = (
        await db.execute(select(ScoringPolicy).where(ScoringPolicy.policy_key == policy_key))
    ).scalar_one_or_none()
    if existing_policy:
        existing_policy.config_json = policy_data
        existing_policy.is_active = True
    else:
        db.add(ScoringPolicy(policy_key=policy_key, config_json=policy_data, is_active=True))

    for key, val in prompts_data["prompts"].items():
        existing_p = (
            await db.execute(select(PromptTemplate).where(PromptTemplate.prompt_key == key))
        ).scalar_one_or_none()
        if existing_p:
            existing_p.version = val["version"]
            existing_p.system_prompt = val["system"]
        else:
            db.add(PromptTemplate(prompt_key=key, version=val["version"], system_prompt=val["system"]))

    existing_pref = (
        await db.execute(
            select(SystemPreferenceCatalog).where(SystemPreferenceCatalog.catalog_key == "preferred_languages")
        )
    ).scalar_one_or_none()
    if existing_pref:
        existing_pref.items_json = pref_langs["languages"]
    else:
        db.add(SystemPreferenceCatalog(catalog_key="preferred_languages", items_json=pref_langs["languages"]))

    await db.commit()
    return {"roles": len(role_map), "skills": len(skill_map), "languages": len(langs_data["languages"])}


async def _main() -> None:
    settings = get_settings()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as db:
        counts = await load_knowledge_into_db(db, Path(settings.KNOWLEDGE_DIR))
        print(f"Loaded knowledge pack: {counts}")


if __name__ == "__main__":
    asyncio.run(_main())
