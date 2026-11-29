import io
from typing import Any, Dict, List

from docx import Document as DocxDocument
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.llm import LLMGateway
from app.db.models import Skill


class DocumentEngine:
    def __init__(self, llm: LLMGateway) -> None:
        self.llm = llm

    def extract_text(self, filename: str, content: bytes) -> str:
        lower = filename.lower()
        if lower.endswith(".pdf"):
            reader = PdfReader(io.BytesIO(content))
            pages = [page.extract_text() or "" for page in reader.pages]
            return "\n".join(pages).strip()
        if lower.endswith(".docx"):
            doc = DocxDocument(io.BytesIO(content))
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            return "\n".join(paragraphs).strip()
        raise ValueError("Only PDF and DOCX files are supported")

    async def analyze_and_extract(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        raw_text: str,
        preferred_language: str,
    ) -> Dict[str, Any]:
        skills_rows = (await db.execute(select(Skill))).scalars().all()
        catalog_skills = [{"slug": s.slug, "name": s.name, "concepts": s.concepts} for s in skills_rows]

        system_prompt = await self.llm.get_system_prompt(db, "resume_extract")
        llm_result = await self.llm.generate_json(
            db,
            user_id=user_id,
            feature="resume_extract",
            system_prompt=system_prompt,
            user_payload={
                "resume_text": raw_text[:18000],
                "known_skill_catalog": catalog_skills,
                "preferred_language": preferred_language,
                "required_output_schema": {
                    "education": [{"institution": "str", "degree": "str", "year": "int|null", "confidence": "float"}],
                    "projects": [{"title": "str", "description": "str", "tools": ["str"], "outcome": "str", "confidence": "float"}],
                    "experiences": [{"role": "str", "org": "str", "summary": "str", "confidence": "float"}],
                    "skills": [{"slug_or_name": "str", "claimed_level": "1..5", "confidence": "float"}],
                    "quality_analysis": {
                        "clarity_score": "0..100",
                        "completeness_score": "0..100",
                        "structure_score": "0..100",
                        "summary": "str",
                        "vague_claims": ["str"],
                    },
                    "clarification_questions": [
                        {"topic": "str", "question": "str", "options": ["str"], "target_field": "str"}
                    ],
                },
            },
            use_reasoning=False,
        )
        if llm_result:
            llm_result["extraction_mode"] = "llm"
            return llm_result

        # Structured local fallback using DB Skill catalog (no hardcoded skill lists or regexes)
        lowered = raw_text.lower()
        matched_skills: List[Dict[str, Any]] = []
        for s in skills_rows:
            if s.name.lower() in lowered or s.slug.replace("-", " ") in lowered:
                matched_skills.append({"slug_or_name": s.slug, "claimed_level": 3, "confidence": 0.72})

        words = [w for w in raw_text.split() if w]
        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
        clarity = min(90.0, max(25.0, len(lines) * 3.5))
        completeness = min(85.0, max(20.0, len(words) * 0.25))
        structure = min(85.0, max(30.0, (len(matched_skills) * 12.0) + 30.0))

        clarifications = [
            {
                "topic": s["slug_or_name"],
                "question": f"Your resume references '{s['slug_or_name']}'. Which specific project or practical task did you build with it, and what was your personal contribution?",
                "options": ["Built a personal project", "Used in coursework only", "Used in an internship", "Just learning basics"],
                "target_field": f"skill:{s['slug_or_name']}",
            }
            for s in matched_skills[:3]
        ]
        if not clarifications:
            clarifications.append(
                {
                    "topic": "projects",
                    "question": "Which project, coursework, or practical achievement best reflects what you can currently do?",
                    "options": ["College capstone project", "Self-taught mini project", "Course assignments", "No projects yet"],
                    "target_field": "project:primary",
                }
            )

        return {
            "extraction_mode": "structured_local_fallback",
            "education": [],
            "projects": [],
            "experiences": [],
            "skills": matched_skills,
            "quality_analysis": {
                "clarity_score": round(clarity, 1),
                "completeness_score": round(completeness, 1),
                "structure_score": round(structure, 1),
                "summary": f"Parsed {len(words)} words across {len(lines)} lines. Detected {len(matched_skills)} catalog skills; requires student confirmation.",
                "vague_claims": [c["topic"] for c in clarifications],
            },
            "clarification_questions": clarifications,
        }
