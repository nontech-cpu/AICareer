from datetime import timedelta
from typing import Annotated, Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import EngineContainer, get_current_user, get_engines
from app.core.config import get_settings
from app.core.security import utc_now
from app.db.models import (
    AssessmentAttempt,
    ConceptMastery,
    ConceptRating,
    DailyMockTest,
    Skill,
    StudentProfile,
    StudentSkill,
    SupportedLanguage,
    User,
    UserDynamicSkill,
)
from app.db.session import get_db

router = APIRouter(prefix="/assessments", tags=["assessments"])


class StartAssessmentPayload(BaseModel):
    skill_id: str
    concept_name: Optional[str] = None
    language_slug: Optional[str] = None
    mock_test_id: Optional[str] = None


class RunSamplePayload(BaseModel):
    language_slug: str
    code: str


class SubmitAssessmentPayload(BaseModel):
    language_slug: Optional[str] = None
    submitted_code: str = Field(min_length=1)
    logic_explanation: str = Field(min_length=10)
    integrity_telemetry: Dict[str, Any] = {}
    mock_test_id: Optional[str] = None


class StartCrossExamPayload(BaseModel):
    submitted_code: Optional[str] = None
    logic_explanation: Optional[str] = None
    integrity_telemetry: Dict[str, Any] = {}


class CrossExamAnswerItem(BaseModel):
    probe_id: str
    question: str
    answer: str = Field(min_length=5)


class SubmitCrossExamPayload(BaseModel):
    answers: List[CrossExamAnswerItem] = Field(min_length=1)
    integrity_telemetry: Dict[str, Any] = {}
    mock_test_id: Optional[str] = None


@router.get("/languages")
async def list_supported_languages(db: Annotated[AsyncSession, Depends(get_db)]):
    rows = (
        await db.execute(select(SupportedLanguage).where(SupportedLanguage.is_enabled == True))  # noqa: E712
    ).scalars().all()
    return {
        "languages": [
            {
                "slug": r.slug,
                "display_name": r.display_name,
                "editor_mode": r.editor_mode,
                "starter_template": r.starter_template,
            }
            for r in rows
        ]
    }


@router.post("/start")
async def start_assessment(
    body: StartAssessmentPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    settings = get_settings()
    thirty_days_ago = utc_now() - timedelta(days=30)
    monthly_count = (
        await db.execute(
            select(func.count(AssessmentAttempt.id)).where(
                AssessmentAttempt.user_id == user.id,
                AssessmentAttempt.started_at >= thirty_days_ago,
            )
        )
    ).scalar_one()
    if monthly_count >= settings.FREE_MONTHLY_ASSESSMENT_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Monthly free assessment limit reached.",
        )

    dyn_skill = (
        await db.execute(
            select(UserDynamicSkill).where(UserDynamicSkill.id == body.skill_id, UserDynamicSkill.user_id == user.id)
        )
    ).scalar_one_or_none()
    cat_skill = (await db.execute(select(Skill).where(Skill.id == body.skill_id))).scalar_one_or_none()
    target_skill: Any = dyn_skill or cat_skill
    if not target_skill:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found")

    skill_slug = getattr(target_skill, "slug", None) or getattr(target_skill, "skill_slug", "skill")
    skill_name = getattr(target_skill, "name", None) or getattr(target_skill, "skill_name", "Skill")
    concepts = list(target_skill.concepts or [])
    concept_name = body.concept_name or (concepts[0] if concepts else skill_name)

    policy = await engines.calibration.get_active_policy(db)
    cr = (
        await db.execute(
            select(ConceptRating).where(
                ConceptRating.user_id == user.id,
                ConceptRating.skill_key == target_skill.id,
                ConceptRating.concept_name == concept_name,
            )
        )
    ).scalar_one_or_none()
    star_rating = cr.star_rating if cr else 1
    difficulty = engines.calibration.calibrate_difficulty(star_rating, policy)

    lang_slug = body.language_slug
    if target_skill.assessment_mode == "CODING_CLI" and not lang_slug:
        lang_slug = "sql" if skill_slug == "sql" else "python"

    problem = await engines.judge.generate_novel_challenge(
        db,
        user_id=user.id,
        skill=target_skill,
        concept_name=concept_name,
        difficulty=difficulty,
        preferred_language=user.preferred_language,
        language_slug=lang_slug,
    )

    attempt = AssessmentAttempt(
        user_id=user.id,
        skill_id=dyn_skill.linked_catalog_skill_id if dyn_skill else (cat_skill.id if cat_skill else None),
        dynamic_skill_id=dyn_skill.id if dyn_skill else None,
        skill_name=skill_name,
        concept_name=concept_name,
        assessment_mode=target_skill.assessment_mode,
        difficulty=difficulty,
        language_slug=lang_slug,
        generated_problem_json=problem,
    )
    db.add(attempt)
    await db.flush()

    if body.mock_test_id:
        mock_row = (
            await db.execute(
                select(DailyMockTest).where(DailyMockTest.id == body.mock_test_id, DailyMockTest.user_id == user.id)
            )
        ).scalar_one_or_none()
        if mock_row:
            mock_row.attempt_id = attempt.id

    await db.commit()

    visible_cases = [tc for tc in problem.get("test_cases", []) if not tc.get("is_hidden")]
    public_problem = {k: v for k, v in problem.items() if k != "test_cases"}
    public_problem["visible_test_cases"] = visible_cases
    public_problem["hidden_test_count"] = len(problem.get("test_cases", [])) - len(visible_cases)

    return {
        "attempt_id": attempt.id,
        "skill": {"id": target_skill.id, "slug": skill_slug, "name": skill_name, "assessment_mode": target_skill.assessment_mode},
        "concept_name": concept_name,
        "star_rating": star_rating,
        "calibrated_difficulty": difficulty,
        "language_slug": lang_slug,
        "preferred_language": user.preferred_language,
        "problem": public_problem,
    }


@router.post("/{attempt_id}/run")
async def run_visible_tests(
    attempt_id: str,
    body: RunSamplePayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    attempt = (
        await db.execute(
            select(AssessmentAttempt).where(AssessmentAttempt.id == attempt_id, AssessmentAttempt.user_id == user.id)
        )
    ).scalar_one_or_none()
    if not attempt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment attempt not found")

    lang = (
        await db.execute(
            select(SupportedLanguage).where(SupportedLanguage.slug == body.language_slug, SupportedLanguage.is_enabled == True)  # noqa: E712
        )
    ).scalar_one_or_none()
    if not lang:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported language")

    visible_cases = [tc for tc in attempt.generated_problem_json.get("test_cases", []) if not tc.get("is_hidden")]
    return engines.sandbox.execute_tests(language=lang, code=body.code, test_cases=visible_cases)


async def _resolve_attempt_skill(db: AsyncSession, attempt: AssessmentAttempt) -> Any:
    dyn_skill = (
        await db.execute(select(UserDynamicSkill).where(UserDynamicSkill.id == attempt.dynamic_skill_id))
    ).scalar_one_or_none() if attempt.dynamic_skill_id else None
    cat_skill = (
        await db.execute(select(Skill).where(Skill.id == attempt.skill_id))
    ).scalar_one_or_none() if attempt.skill_id else None
    return dyn_skill or cat_skill


async def _finalize_verified_attempt(
    db: AsyncSession,
    *,
    user: User,
    attempt: AssessmentAttempt,
    eval_out: Dict[str, Any],
    engines: EngineContainer,
    mock_test_id: Optional[str] = None,
) -> Dict[str, Any]:
    attempt.execution_result_json = eval_out["execution_result"]
    attempt.consistency_evaluation_json = eval_out["consistency_evaluation"]
    attempt.mathematical_score = eval_out["mathematical_score"]
    attempt.evidence_awarded = eval_out["evidence_awarded"]
    attempt.verification_stage = "EVALUATED"
    attempt.status = "EVALUATED"
    attempt.submitted_at = utc_now()

    if attempt.skill_id:
        profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one()
        ss = (
            await db.execute(
                select(StudentSkill).where(StudentSkill.profile_id == profile.id, StudentSkill.skill_id == attempt.skill_id)
            )
        ).scalar_one_or_none()
        verified_lvl = round(min(5.0, max(1.0, eval_out["mathematical_score"] / 20.0)), 2)
        if ss:
            ss.verified_level = verified_lvl
            ss.evidence_status = eval_out["evidence_awarded"]
            ss.confidence_score = round(eval_out["mathematical_score"] / 100.0, 2)
            ss.last_verified_at = utc_now()
        else:
            db.add(
                StudentSkill(
                    profile_id=profile.id,
                    skill_id=attempt.skill_id,
                    claimed_level=int(round(verified_lvl)),
                    verified_level=verified_lvl,
                    evidence_status=eval_out["evidence_awarded"],
                    confidence_score=round(eval_out["mathematical_score"] / 100.0, 2),
                    source="USER_MANUAL",
                    last_verified_at=utc_now(),
                )
            )

    # Upsert ConceptMastery record for dynamic concept tracking
    cm = (
        await db.execute(
            select(ConceptMastery).where(
                ConceptMastery.user_id == user.id,
                ConceptMastery.dynamic_skill_id == attempt.dynamic_skill_id,
                ConceptMastery.concept_name == attempt.concept_name,
            )
        )
    ).scalar_one_or_none()
    mastery_status = "MASTERED" if eval_out["mathematical_score"] >= 65.0 and eval_out["evidence_awarded"] == "PRACTICAL_VERIFIED" else "ASSESSED"
    if cm:
        cm.mastery_score = eval_out["mathematical_score"]
        cm.status = mastery_status
        cm.last_attempt_id = attempt.id
    else:
        db.add(
            ConceptMastery(
                user_id=user.id,
                dynamic_skill_id=attempt.dynamic_skill_id,
                skill_name=attempt.skill_name,
                concept_name=attempt.concept_name,
                mastery_score=eval_out["mathematical_score"],
                status=mastery_status,
                last_attempt_id=attempt.id,
            )
        )

    mock_query = select(DailyMockTest).where(DailyMockTest.user_id == user.id, DailyMockTest.attempt_id == attempt.id)
    if mock_test_id:
        mock_query = select(DailyMockTest).where(DailyMockTest.id == mock_test_id, DailyMockTest.user_id == user.id)
    mock_row = (await db.execute(mock_query)).scalars().first()
    if mock_row:
        mock_row.status = "COMPLETED"
        mock_row.score = eval_out["mathematical_score"]
        mock_row.attempt_id = attempt.id

    await db.flush()

    snap = await engines.scoring.recompute_and_save(
        db,
        user_id=user.id,
        trigger_reason=f"Evaluated {attempt.skill_name} ({attempt.concept_name}): {eval_out['mathematical_score']}%",
    )
    plan = await engines.planning.regenerate_plan(
        db,
        user_id=user.id,
        trigger_reason=f"Adapted after {attempt.skill_name} ({attempt.concept_name}) score {eval_out['mathematical_score']}%",
    )
    await db.commit()

    return {
        "attempt_id": attempt.id,
        "verification_stage": attempt.verification_stage,
        "concept_mastery_status": mastery_status,
        "mathematical_score": eval_out["mathematical_score"],
        "evidence_awarded": eval_out["evidence_awarded"],
        "execution_result": eval_out["execution_result"],
        "consistency_evaluation": eval_out["consistency_evaluation"],
        "updated_dashboard_score": {
            "overall_readiness": snap.overall_readiness,
            "ai_verified_score": snap.ai_verified_score,
            "self_reported_score": snap.self_reported_score,
            "skill_score": snap.skill_score,
            "communication_score": snap.communication_score,
            "is_provisional_baseline": snap.is_provisional_baseline,
        },
        "updated_plan_version": plan.version,
    }


@router.post("/{attempt_id}/submit")
async def submit_assessment(
    attempt_id: str,
    body: SubmitAssessmentPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    attempt = (
        await db.execute(
            select(AssessmentAttempt).where(AssessmentAttempt.id == attempt_id, AssessmentAttempt.user_id == user.id)
        )
    ).scalar_one_or_none()
    if not attempt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment attempt not found")

    target_skill = await _resolve_attempt_skill(db, attempt)
    lang_obj: Optional[SupportedLanguage] = None
    chosen_lang = body.language_slug or attempt.language_slug
    if attempt.assessment_mode == "CODING_CLI" and chosen_lang:
        lang_obj = (
            await db.execute(
                select(SupportedLanguage).where(SupportedLanguage.slug == chosen_lang, SupportedLanguage.is_enabled == True)  # noqa: E712
            )
        ).scalar_one_or_none()
        if not lang_obj:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported language")

    policy = await engines.calibration.get_active_policy(db)
    eval_out = await engines.judge.evaluate_submission(
        db,
        user_id=user.id,
        skill=target_skill,
        problem=attempt.generated_problem_json,
        language=lang_obj,
        submitted_code=body.submitted_code,
        logic_explanation=body.logic_explanation,
        preferred_language=user.preferred_language,
        integrity_telemetry=body.integrity_telemetry,
        policy=policy,
    )

    attempt.language_slug = chosen_lang
    attempt.submitted_code = body.submitted_code
    attempt.logic_explanation = body.logic_explanation
    attempt.integrity_telemetry_json = body.integrity_telemetry

    return await _finalize_verified_attempt(
        db,
        user=user,
        attempt=attempt,
        eval_out=eval_out,
        engines=engines,
        mock_test_id=body.mock_test_id,
    )


@router.post("/{attempt_id}/cross-exam/start")
async def start_cross_exam(
    attempt_id: str,
    body: StartCrossExamPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    attempt = (
        await db.execute(
            select(AssessmentAttempt).where(AssessmentAttempt.id == attempt_id, AssessmentAttempt.user_id == user.id)
        )
    ).scalar_one_or_none()
    if not attempt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment attempt not found")

    if body.submitted_code is not None:
        attempt.submitted_code = body.submitted_code
    if body.logic_explanation is not None:
        attempt.logic_explanation = body.logic_explanation
    if body.integrity_telemetry:
        attempt.integrity_telemetry_json = body.integrity_telemetry

    if not attempt.submitted_code.strip() or len(attempt.logic_explanation.strip()) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide your Stage 1 applied response and logic explanation before starting the live cross-exam.",
        )

    target_skill = await _resolve_attempt_skill(db, attempt)
    probes = await engines.judge.generate_cross_exam_probes(
        db,
        user_id=user.id,
        skill=target_skill,
        concept_name=attempt.concept_name,
        problem=attempt.generated_problem_json,
        submitted_solution=attempt.submitted_code,
        logic_explanation=attempt.logic_explanation,
        preferred_language=user.preferred_language,
    )
    attempt.cross_exam_turns_json = [{"id": p["id"], "question": p["question"], "answer": ""} for p in probes]
    attempt.verification_stage = "CROSS_EXAM_ACTIVE"
    await db.commit()
    return {
        "attempt_id": attempt.id,
        "verification_stage": attempt.verification_stage,
        "probes": probes,
    }


@router.post("/{attempt_id}/cross-exam/submit")
async def submit_cross_exam(
    attempt_id: str,
    body: SubmitCrossExamPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    attempt = (
        await db.execute(
            select(AssessmentAttempt).where(AssessmentAttempt.id == attempt_id, AssessmentAttempt.user_id == user.id)
        )
    ).scalar_one_or_none()
    if not attempt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment attempt not found")

    target_skill = await _resolve_attempt_skill(db, attempt)
    policy = await engines.calibration.get_active_policy(db)
    merged_telemetry = dict(attempt.integrity_telemetry_json or {})
    for k, v in (body.integrity_telemetry or {}).items():
        if isinstance(v, (int, float)) and isinstance(merged_telemetry.get(k), (int, float)):
            merged_telemetry[k] = max(int(merged_telemetry[k]), int(v))
        else:
            merged_telemetry[k] = v

    defense_items = [{"id": a.probe_id, "question": a.question, "answer": a.answer} for a in body.answers]
    attempt.cross_exam_turns_json = defense_items
    attempt.integrity_telemetry_json = merged_telemetry

    eval_out = await engines.judge.evaluate_cross_exam_defense(
        db,
        user_id=user.id,
        skill=target_skill,
        concept_name=attempt.concept_name,
        problem=attempt.generated_problem_json,
        submitted_solution=attempt.submitted_code,
        logic_explanation=attempt.logic_explanation,
        probes=list(attempt.cross_exam_turns_json or []),
        defense_answers=defense_items,
        integrity_telemetry=merged_telemetry,
        policy=policy,
        preferred_language=user.preferred_language,
    )
    return await _finalize_verified_attempt(
        db,
        user=user,
        attempt=attempt,
        eval_out=eval_out,
        engines=engines,
        mock_test_id=body.mock_test_id,
    )


@router.get("/history")
async def get_assessment_history(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    rows = (
        await db.execute(
            select(AssessmentAttempt)
            .where(AssessmentAttempt.user_id == user.id)
            .order_by(AssessmentAttempt.started_at.desc())
        )
    ).scalars().all()
    return {
        "attempts": [
            {
                "id": a.id,
                "skill_name": a.skill_name,
                "concept_name": a.concept_name,
                "difficulty": a.difficulty,
                "language_slug": a.language_slug,
                "mathematical_score": a.mathematical_score,
                "evidence_awarded": a.evidence_awarded,
                "status": a.status,
                "started_at": a.started_at.isoformat(),
            }
            for a in rows
        ]
    }
