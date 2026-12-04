from typing import Annotated, Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import EngineContainer, get_current_user, get_engines
from app.core.config import get_settings
from app.db.models import (
    CareerRole,
    DiscoverySession,
    DiscoveryTurn,
    ProfileItem,
    ResumeDocument,
    Skill,
    StudentProfile,
    StudentSkill,
    User,
)
from app.db.session import get_db

router = APIRouter(prefix="/onboarding", tags=["onboarding"])


class ChoosePathPayload(BaseModel):
    path: str  # RESUME | NO_RESUME


class ChatTurnPayload(BaseModel):
    answer: Optional[str] = None
    selected_options: List[str] = []
    skip: bool = False


class EditChatTurnPayload(BaseModel):
    answer: str
    selected_options: List[str] = []


@router.get("/state")
async def get_onboarding_state(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one_or_none()
    if not profile:
        profile = StudentProfile(user_id=user.id)
        db.add(profile)
        await db.commit()

    session = (
        await db.execute(
            select(DiscoverySession)
            .where(DiscoverySession.user_id == user.id)
            .order_by(DiscoverySession.created_at.desc())
        )
    ).scalars().first()

    turns: List[Dict[str, Any]] = []
    if session:
        turn_rows = (
            await db.execute(
                select(DiscoveryTurn)
                .where(DiscoveryTurn.session_id == session.id)
                .order_by(DiscoveryTurn.created_at.asc())
            )
        ).scalars().all()
        turns = [
            {
                "id": t.id,
                "speaker": t.speaker,
                "message_text": t.message_text,
                "quick_options": t.quick_options,
                "allow_multiple": t.allow_multiple,
                "needs_confirmation": t.needs_confirmation,
            }
            for t in turn_rows
        ]

    latest_resume = (
        await db.execute(
            select(ResumeDocument).where(ResumeDocument.user_id == user.id).order_by(ResumeDocument.created_at.desc())
        )
    ).scalars().first()

    return {
        "onboarding_path": profile.onboarding_path,
        "onboarding_stage": profile.onboarding_stage,
        "is_profile_confirmed": profile.is_profile_confirmed,
        "session": {
            "id": session.id,
            "mode": session.mode,
            "status": session.status,
            "collected_state": session.collected_state_json,
        }
        if session
        else None,
        "turns": turns,
        "latest_resume": {
            "id": latest_resume.id,
            "file_name": latest_resume.file_name,
            "analysis": latest_resume.analysis_json,
        }
        if latest_resume
        else None,
    }


@router.post("/choose-path")
async def choose_path(
    body: ChoosePathPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    path_val = body.path.upper().strip()
    if path_val not in {"RESUME", "NO_RESUME"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="path must be RESUME or NO_RESUME")

    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one()
    profile.onboarding_path = path_val
    profile.onboarding_stage = "PATH_CHOSEN"

    if path_val == "NO_RESUME":
        session = DiscoverySession(
            user_id=user.id,
            mode="NO_RESUME_CHAT",
            status="IN_PROGRESS",
            collected_state_json={},
            pending_questions_json=[],
        )
        db.add(session)
        await db.flush()

        ai_out = await engines.discovery.next_question(
            db,
            user_id=user.id,
            mode="NO_RESUME_CHAT",
            preferred_language=user.preferred_language,
            collected_state={},
            pending_questions=[],
            history=[],
            latest_answer=None,
        )
        session.collected_state_json = ai_out["updated_state"]
        db.add(
            DiscoveryTurn(
                session_id=session.id,
                speaker="AI",
                message_text=ai_out["next_question"],
                quick_options=ai_out.get("quick_options", []),
                allow_multiple=bool(ai_out.get("allow_multiple", True)),
                needs_confirmation=bool(ai_out.get("needs_confirmation", False)),
            )
        )
        profile.onboarding_stage = "DISCOVERY_IN_PROGRESS"

    await db.commit()
    return {"onboarding_path": profile.onboarding_path, "onboarding_stage": profile.onboarding_stage}


@router.post("/resume")
async def upload_resume(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
    file: UploadFile = File(...),
):
    settings = get_settings()
    filename = file.filename or "resume.pdf"
    if not (filename.lower().endswith(".pdf") or filename.lower().endswith(".docx")):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only PDF and DOCX files are supported.")

    content = await file.read()
    max_bytes = settings.MAX_RESUME_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Resume exceeds {settings.MAX_RESUME_SIZE_MB}MB limit.")

    try:
        raw_text = engines.document.extract_text(filename, content)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Could not read document: {exc}")

    if not raw_text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No readable text found in resume.")

    file_key = engines.storage.save_bytes(f"resumes/{user.id}", filename, content, file.content_type or "application/octet-stream")
    analysis = await engines.document.analyze_and_extract(
        db,
        user_id=user.id,
        raw_text=raw_text,
        preferred_language=user.preferred_language,
    )

    resume_doc = ResumeDocument(
        user_id=user.id,
        file_key=file_key,
        file_name=filename,
        mime_type=file.content_type or "application/octet-stream",
        raw_text=raw_text,
        analysis_json=analysis,
    )
    db.add(resume_doc)

    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one()
    profile.onboarding_path = "RESUME"
    profile.onboarding_stage = "DISCOVERY_IN_PROGRESS"

    # Insert extracted items strictly as UNCONFIRMED with RESUME_PARSE provenance
    for proj in analysis.get("projects", []):
        db.add(
            ProfileItem(
                profile_id=profile.id,
                item_type="PROJECT",
                title=str(proj.get("title", "Project"))[:200],
                data_json=proj,
                source="RESUME_PARSE",
                confidence=float(proj.get("confidence", 0.7)),
                confirmation_status="UNCONFIRMED",
            )
        )
    for exp in analysis.get("experiences", []):
        db.add(
            ProfileItem(
                profile_id=profile.id,
                item_type="EXPERIENCE",
                title=f"{exp.get('role', 'Role')} @ {exp.get('org', '')}"[:200],
                data_json=exp,
                source="RESUME_PARSE",
                confidence=float(exp.get("confidence", 0.7)),
                confirmation_status="UNCONFIRMED",
            )
        )

    # Link detected skills as SELF_REPORTED
    all_skills = (await db.execute(select(Skill))).scalars().all()
    skill_lookup = {s.slug.lower(): s for s in all_skills}
    skill_lookup.update({s.name.lower(): s for s in all_skills})

    for sk_item in analysis.get("skills", []):
        key = str(sk_item.get("slug_or_name", "")).lower().strip()
        matched_skill = skill_lookup.get(key)
        if matched_skill:
            existing_ss = (
                await db.execute(
                    select(StudentSkill).where(
                        StudentSkill.profile_id == profile.id,
                        StudentSkill.skill_id == matched_skill.id,
                    )
                )
            ).scalar_one_or_none()
            if not existing_ss:
                db.add(
                    StudentSkill(
                        profile_id=profile.id,
                        skill_id=matched_skill.id,
                        claimed_level=int(sk_item.get("claimed_level", 3)),
                        evidence_status="SELF_REPORTED",
                        confidence_score=float(sk_item.get("confidence", 0.7)),
                        source="RESUME_PARSE",
                    )
                )

    pending_qs = analysis.get("clarification_questions", [])
    # Seed chat state with parsed resume so discovery sees it; _merge_preserved_state keeps it across turns.
    # "_" prefix hides it from the ledger UI (ChatDiscoveryPage) and dashboard; the LLM still receives it.
    resume_state = {
        "_resume_facts": {k: analysis.get(k) for k in ("education", "experiences", "projects", "skills")},
        "education_or_class": [e.get("degree") for e in analysis.get("education", []) if e.get("degree")],
        "skills_or_subjects": [s.get("slug_or_name") for s in analysis.get("skills", []) if s.get("slug_or_name")],
        "activities_or_projects": [p.get("title") for p in analysis.get("projects", []) if p.get("title")],
        "experience": [
            " @ ".join(x for x in (e.get("role"), e.get("org")) if x)
            for e in analysis.get("experiences", [])
            if e.get("role") or e.get("org")
        ],
    }
    session = DiscoverySession(
        user_id=user.id,
        mode="RESUME_CLARIFICATION",
        status="IN_PROGRESS",
        collected_state_json=resume_state,
        pending_questions_json=pending_qs,
    )
    db.add(session)
    await db.flush()

    ai_out = await engines.discovery.next_question(
        db,
        user_id=user.id,
        mode="RESUME_CLARIFICATION",
        preferred_language=user.preferred_language,
        collected_state=resume_state,
        pending_questions=list(pending_qs),
        history=[],
        latest_answer=None,
    )
    session.collected_state_json = ai_out["updated_state"]
    db.add(
        DiscoveryTurn(
            session_id=session.id,
            speaker="AI",
            message_text=ai_out["next_question"],
            quick_options=ai_out.get("quick_options", []),
            needs_confirmation=bool(ai_out.get("needs_confirmation", False)),
        )
    )

    # Compute Provisional Mathematical Baseline right away on resume analysis
    snapshot = await engines.scoring.recompute_and_save(
        db, user_id=user.id, trigger_reason="Initial Resume Conceptual Baseline (Provisional)"
    )
    await db.commit()

    return {
        "resume_id": resume_doc.id,
        "analysis": analysis,
        "provisional_baseline_score": {
            "overall_readiness": snapshot.overall_readiness,
            "resume_score": snapshot.resume_score,
            "skill_score": snapshot.skill_score,
            "is_provisional_baseline": snapshot.is_provisional_baseline,
        },
        "discovery_session_id": session.id,
    }


def _combine_student_answer(answer: Optional[str], selected_options: List[str], skip: bool = False) -> str:
    if skip:
        return "[Skipped]"
    parts: List[str] = []
    if selected_options:
        parts.append(", ".join(opt.strip() for opt in selected_options if opt.strip()))
    if answer and answer.strip():
        parts.append(answer.strip())
    return " — ".join(parts) if len(parts) > 1 else (parts[0] if parts else "")


async def _apply_discovery_turn_outcome(
    db: AsyncSession,
    *,
    user: User,
    session: DiscoverySession,
    engines: EngineContainer,
    pending_copy: List[Dict[str, Any]],
    history: List[Dict[str, str]],
    answer_text: str,
    selected_options: List[str],
    skip: bool,
) -> Dict[str, Any]:
    ai_out = await engines.discovery.next_question(
        db,
        user_id=user.id,
        mode=session.mode,
        preferred_language=user.preferred_language,
        collected_state=dict(session.collected_state_json or {}),
        pending_questions=pending_copy,
        history=history,
        latest_answer=answer_text,
    )

    session.collected_state_json = ai_out["updated_state"]
    session.pending_questions_json = pending_copy
    session.current_step = sum(1 for h in history if h.get("speaker") == "STUDENT")

    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))).scalar_one()
    state = session.collected_state_json
    target_title = state.get("target_role_title")
    if target_title:
        role_row = (
            await db.execute(select(CareerRole).where(CareerRole.title == target_title))
        ).scalar_one_or_none()
        profile.target_role_id = role_row.id if role_row else None
    if state.get("college_and_degree") or state.get("education_or_class"):
        profile.college = str(state.get("college_and_degree") or state.get("education_or_class"))[:200]
    if state.get("career_goals") or state.get("target_goal") or target_title:
        profile.career_goals = str(state.get("career_goals") or state.get("target_goal") or target_title)
    if state.get("interests") or state.get("skills_or_subjects"):
        val = state.get("interests") or state.get("skills_or_subjects")
        profile.interests = val if isinstance(val, list) else [v.strip() for v in str(val).split(",") if v.strip()]

    if selected_options:
        all_skills = (await db.execute(select(Skill))).scalars().all()
        skill_name_map = {s.name.lower(): s for s in all_skills}
        for opt in selected_options:
            matched_sk = skill_name_map.get(opt.strip().lower())
            if matched_sk:
                existing_ss = (
                    await db.execute(
                        select(StudentSkill).where(
                            StudentSkill.profile_id == profile.id,
                            StudentSkill.skill_id == matched_sk.id,
                        )
                    )
                ).scalar_one_or_none()
                if not existing_ss:
                    db.add(
                        StudentSkill(
                            profile_id=profile.id,
                            skill_id=matched_sk.id,
                            claimed_level=3,
                            evidence_status="SELF_REPORTED",
                            confidence_score=0.7,
                            source="CHAT_DISCOVERY",
                        )
                    )

    if state.get("activities_or_projects") and not skip:
        existing_act = (
            await db.execute(
                select(ProfileItem).where(
                    ProfileItem.profile_id == profile.id,
                    ProfileItem.source == "CHAT_DISCOVERY",
                )
            )
        ).scalars().first()
        if existing_act:
            existing_act.data_json = {"summary": str(state["activities_or_projects"])}
        else:
            db.add(
                ProfileItem(
                    profile_id=profile.id,
                    item_type="ACTIVITY",
                    title="Discovery Project / Activity",
                    data_json={"summary": str(state["activities_or_projects"])},
                    source="CHAT_DISCOVERY",
                    confidence=0.9,
                    confirmation_status="UNCONFIRMED",
                )
            )

    if ai_out.get("is_completed"):
        session.status = "COMPLETED"
        profile.onboarding_stage = "READY_FOR_REVIEW"
        profile.completeness_pct = 85.0
        await db.flush()
        await engines.calibration.build_dynamic_refinement_for_user(db, user.id, force_regenerate=True)
        await engines.scoring.recompute_and_save(db, user_id=user.id, trigger_reason="Discovery intake completed")
        await engines.planning.regenerate_plan(db, user_id=user.id, trigger_reason="Initial individualized work plan generated")
    else:
        session.status = "IN_PROGRESS"
        profile.onboarding_stage = "DISCOVERY_IN_PROGRESS"

    db.add(
        DiscoveryTurn(
            session_id=session.id,
            speaker="AI",
            message_text=ai_out["next_question"],
            quick_options=ai_out.get("quick_options", []),
            allow_multiple=bool(ai_out.get("allow_multiple", True)),
            needs_confirmation=bool(ai_out.get("needs_confirmation", False)),
        )
    )
    await db.commit()

    return {
        "session_status": session.status,
        "ai_message": ai_out["next_question"],
        "quick_options": ai_out.get("quick_options", []),
        "allow_multiple": bool(ai_out.get("allow_multiple", True)),
        "needs_confirmation": bool(ai_out.get("needs_confirmation", False)),
        "collected_state": session.collected_state_json,
    }


@router.post("/discovery/turn")
async def submit_discovery_turn(
    body: ChatTurnPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    session = (
        await db.execute(
            select(DiscoverySession)
            .where(DiscoverySession.user_id == user.id)
            .order_by(DiscoverySession.created_at.desc())
        )
    ).scalars().first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active discovery session found.")

    answer_text = _combine_student_answer(body.answer, body.selected_options, body.skip)
    if not answer_text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Answer or at least one selected option is required unless skipping.")

    state_before = dict(session.collected_state_json or {})
    pending_before = list(session.pending_questions_json or [])

    db.add(
        DiscoveryTurn(
            session_id=session.id,
            speaker="STUDENT",
            message_text=answer_text,
            state_snapshot_before=state_before,
            pending_snapshot_before=pending_before,
        )
    )
    await db.flush()

    turn_rows = (
        await db.execute(
            select(DiscoveryTurn).where(DiscoveryTurn.session_id == session.id).order_by(DiscoveryTurn.created_at.asc())
        )
    ).scalars().all()
    history = [{"speaker": t.speaker, "text": t.message_text} for t in turn_rows]

    return await _apply_discovery_turn_outcome(
        db,
        user=user,
        session=session,
        engines=engines,
        pending_copy=list(pending_before),
        history=history,
        answer_text=answer_text,
        selected_options=body.selected_options,
        skip=body.skip,
    )


@router.patch("/discovery/turn/{turn_id}")
async def edit_discovery_turn(
    turn_id: str,
    body: EditChatTurnPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    """Edit a previously sent STUDENT message, rewind downstream turns & state, and branch AI cleanly from that edit."""
    session = (
        await db.execute(
            select(DiscoverySession)
            .where(DiscoverySession.user_id == user.id)
            .order_by(DiscoverySession.created_at.desc())
        )
    ).scalars().first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active discovery session found.")

    turn_rows = (
        await db.execute(
            select(DiscoveryTurn).where(DiscoveryTurn.session_id == session.id).order_by(DiscoveryTurn.created_at.asc())
        )
    ).scalars().all()

    target_idx = next((i for i, t in enumerate(turn_rows) if t.id == turn_id and t.speaker == "STUDENT"), None)
    if target_idx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Editable student turn not found.")

    new_answer_text = _combine_student_answer(body.answer, body.selected_options, skip=False)
    if not new_answer_text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Edited message cannot be empty.")

    target_turn = turn_rows[target_idx]
    later_ids = [t.id for t in turn_rows[target_idx + 1 :]]
    if later_ids:
        await db.execute(delete(DiscoveryTurn).where(DiscoveryTurn.id.in_(later_ids)))

    target_turn.message_text = new_answer_text
    # Restore exact state snapshot from right before this turn so AI branches cleanly with zero stale leakage
    session.collected_state_json = dict(target_turn.state_snapshot_before or {})
    session.pending_questions_json = list(target_turn.pending_snapshot_before or [])
    await db.flush()

    kept_rows = turn_rows[: target_idx + 1]
    history = [{"speaker": t.speaker, "text": t.message_text} for t in kept_rows]
    pending_copy = list(session.pending_questions_json or [])

    return await _apply_discovery_turn_outcome(
        db,
        user=user,
        session=session,
        engines=engines,
        pending_copy=pending_copy,
        history=history,
        answer_text=new_answer_text,
        selected_options=body.selected_options,
        skip=False,
    )
