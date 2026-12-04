from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.llm import LLMGateway
from app.db.models import CareerRole, Skill

MIN_DEEP_INTAKE_TURNS = 5
MAX_INTAKE_STUDENT_TURNS = 8

PILLAR_TO_STATE_KEY = {
    "education_or_class": "education_or_class",
    "target_goal": "target_role_title",
    "current_foundation_and_subtopics": "skills_or_subjects",
    "projects_or_practical_exposure": "activities_or_projects",
    "timeline_constraints_and_weak_areas": "career_goals",
}


def _count_missing_pillars(state: Dict[str, Any]) -> List[str]:
    """Identify which of the 5 ground-level discovery pillars are still uncaptured."""
    missing: List[str] = []
    if not (state.get("education_or_class") or state.get("college_and_degree")):
        missing.append("education_or_class")
    if not (state.get("target_role_title") or state.get("target_goal")):
        missing.append("target_goal")
    if not (state.get("skills_or_subjects") or state.get("current_foundation") or state.get("interests")):
        missing.append("current_foundation_and_subtopics")
    if not (state.get("activities_or_projects") or state.get("practical_exposure")):
        missing.append("projects_or_practical_exposure")
    if not (state.get("career_goals") or state.get("timeline_and_constraints") or state.get("daily_hours")):
        missing.append("timeline_constraints_and_weak_areas")
    return missing


def _merge_preserved_state(prior: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
    """Preserve all previously confirmed non-empty facts so an LLM turn never wipes earlier answers."""
    merged: Dict[str, Any] = {
        k: v for k, v in (prior or {}).items() if v not in (None, "", []) and k != "_step_index"
    }
    for k, v in (incoming or {}).items():
        if k == "_step_index":
            continue
        if v not in (None, "", []):
            merged[k] = v
    return merged


def _detect_multi_path_input(answer: str, role_options: List[str]) -> List[str]:
    """Detect dynamically if the student picked 2+ paths (via multi-select comma/dash join) or expressed confusion."""
    if not answer:
        return []
    lower = answer.lower()
    matched = [r for r in role_options if r.lower() in lower]
    if len(matched) >= 2:
        return matched
    if any(cue in lower for cue in ["not sure", "confused", "both", "explore", "don't know", "dont know", "scarred", "scared"]):
        return matched if matched else [answer.strip()]
    return []


class DiscoveryEngine:
    def __init__(self, llm: LLMGateway) -> None:
        self.llm = llm

    async def next_question(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        mode: str,
        preferred_language: str,
        collected_state: Dict[str, Any],
        pending_questions: List[Dict[str, Any]],
        history: List[Dict[str, str]],
        latest_answer: str | None,
    ) -> Dict[str, Any]:
        student_turns = sum(1 for h in history if h.get("speaker") == "STUDENT")

        # Upper safety cap so chat doesn't loop forever once deep exploration finishes
        if student_turns >= MAX_INTAKE_STUDENT_TURNS and latest_answer:
            state = _merge_preserved_state(collected_state, {})
            if latest_answer and latest_answer != "[Skipped]":
                state["additional_context"] = latest_answer
            return {
                "updated_state": state,
                "is_completed": True,
                "next_question": (
                    "Thank you! I now have a deep, complete picture of your background, path preference, "
                    "and sub-topics. I have built your personalized 1–5★ Skill & Concept Refinement section—please rate yourself there."
                ),
                "quick_options": [],
                "allow_multiple": False,
                "needs_confirmation": True,
                "confirmation_summary": f"Deep intake complete after {student_turns} answers.",
            }

        roles = (await db.execute(select(CareerRole).where(CareerRole.is_active == True))).scalars().all()  # noqa: E712
        skills = (await db.execute(select(Skill))).scalars().all()
        role_options = [r.title for r in roles]

        clean_prior = _merge_preserved_state(collected_state, {})
        missing_pillars = _count_missing_pillars(clean_prior)
        min_turns_required = 2 if mode == "RESUME_CLARIFICATION" else MIN_DEEP_INTAKE_TURNS

        system_prompt = await self.llm.get_system_prompt(db, "chat_discovery")
        user_has_background = bool(clean_prior.get("education_or_class") or clean_prior.get("college_and_degree"))
        user_payload = {
            "mode": mode,
            "preferred_language": preferred_language,
            "student_turns_completed": student_turns,
            "min_turns_required_before_completion": min_turns_required,
            "max_intake_turns": MAX_INTAKE_STUDENT_TURNS,
            "missing_pillars_still_needed": missing_pillars,
            "optional_catalog_examples": (
                [{"title": r.title, "category": r.category} for r in roles]
                if user_has_background
                else []
            ),
            "guidance": (
                "NEVER re-ask facts already saved in collected_state or recent_history. "
                "NEVER bias undecided users toward coding/data analytics. "
                "collected_state._resume_facts (if present) is the student's parsed resume: treat it as ground truth, "
                "never claim you cannot see their resume, and never ask for facts it already states. "
                "Only if latest_student_answer itself asks a worry/scope question, answer it realistically in 2-3 sentences first; "
                "never invent concerns the student did not raise. Then ask ONE sharp contextual question covering the next missing pillar."
            ),
            "collected_state": clean_prior,
            "pending_questions": pending_questions,
            "recent_history": history[-12:],
            "latest_student_answer": latest_answer,
            "required_output_schema": {
                "updated_state": "object (preserve prior keys + update education_or_class, explored_paths, target_role_title, skills_or_subjects, weak_areas, activities_or_projects, career_goals, daily_hours)",
                "needs_path_clarification": "bool (true if student selected 2+ fields or is undecided and still deciding)",
                "missing_pillars": ["list of any of the 5 deep pillars still missing"],
                "is_completed": "bool (MUST remain false if student_turns < min_turns_required OR missing_pillars is non-empty OR needs_path_clarification is true)",
                "next_question": "str (address any student worry/question first concisely, then ONE focused deep question unless is_completed=true)",
                "quick_options": ["str"],
                "allow_multiple": "bool",
                "needs_confirmation": "bool",
                "confirmation_summary": "str|null",
            },
        }

        llm_resp = await self.llm.generate_json(
            db,
            user_id=user_id,
            feature="chat_discovery",
            system_prompt=system_prompt,
            user_payload=user_payload,
            use_reasoning=False,
        )

        if llm_resp:
            updated_state = _merge_preserved_state(clean_prior, llm_resp.get("updated_state") or {})
            llm_resp["updated_state"] = updated_state
            remaining_after = _count_missing_pillars(updated_state)
            llm_missing = [str(x) for x in (llm_resp.get("missing_pillars") or []) if str(x).strip()]
            needs_clarification = bool(llm_resp.get("needs_path_clarification", False))
            premature = (
                bool(llm_resp.get("is_completed", False))
                and (
                    student_turns < min_turns_required
                    or len(remaining_after) > 0
                    or len(llm_missing) > 0
                    or needs_clarification
                )
            )
            if premature and latest_answer is not None:
                drill_payload = dict(user_payload)
                drill_payload["collected_state"] = updated_state
                drill_payload["missing_pillars_still_needed"] = remaining_after or llm_missing or ["deeper_subtopics_and_timeline"]
                drill_payload["enforcement_instruction"] = (
                    "CRITICAL: Do NOT complete yet! Only partial surface info was gathered. "
                    f"Only {student_turns}/{min_turns_required} turns completed; missing pillars: "
                    f"{drill_payload['missing_pillars_still_needed']}. Set is_completed=false and ask ONE deep follow-up question now."
                )
                retry_resp = await self.llm.generate_json(
                    db,
                    user_id=user_id,
                    feature="chat_discovery_deepen",
                    system_prompt=system_prompt,
                    user_payload=drill_payload,
                    use_reasoning=False,
                )
                if retry_resp:
                    retry_resp["updated_state"] = _merge_preserved_state(
                        updated_state, retry_resp.get("updated_state") or {}
                    )
                    retry_resp.setdefault("allow_multiple", True)
                    if student_turns < min_turns_required or _count_missing_pillars(retry_resp["updated_state"]):
                        retry_resp["is_completed"] = False
                    return retry_resp

            llm_resp.setdefault("allow_multiple", True)
            if llm_resp.get("is_completed") and (student_turns < min_turns_required or needs_clarification):
                llm_resp["is_completed"] = False
            return llm_resp

        # Stateless Pillar-Driven Fallback (zero _step_index, NEVER repeats answered pillars)
        state = dict(clean_prior)

        if mode == "RESUME_CLARIFICATION":
            if latest_answer and pending_questions:
                answered_q = pending_questions.pop(0)
                clarifications = list(state.get("clarifications", []))
                clarifications.append({"topic": answered_q.get("topic"), "answer": latest_answer})
                state["clarifications"] = clarifications
            if not state.get("target_role_title") and latest_answer:
                state["target_role_title"] = latest_answer

            if not state.get("target_role_title"):
                return {
                    "updated_state": state,
                    "is_completed": False,
                    "next_question": "Which target role(s) or career directions are you aiming for right now? (You can tick multiple if undecided)",
                    "quick_options": role_options + ["Not sure yet — help me compare paths"],
                    "allow_multiple": True,
                    "needs_confirmation": False,
                    "confirmation_summary": None,
                }
            if pending_questions:
                nxt = pending_questions[0]
                return {
                    "updated_state": state,
                    "is_completed": False,
                    "next_question": nxt["question"],
                    "quick_options": nxt.get("options", []),
                    "allow_multiple": True,
                    "needs_confirmation": False,
                    "confirmation_summary": None,
                }
            if not state.get("career_goals"):
                state["career_goals"] = state.get("target_role_title", "Verified mastery")
                return {
                    "updated_state": state,
                    "is_completed": False,
                    "next_question": "What are your daily available study hours and weakest sub-topics you want prioritized first?",
                    "quick_options": ["1–2 hrs/day", "3+ hrs/day", "Need fundamentals first", "Mock interviews / Speed"],
                    "allow_multiple": True,
                    "needs_confirmation": False,
                    "confirmation_summary": None,
                }
            return {
                "updated_state": state,
                "is_completed": True,
                "next_question": (
                    "Got everything I need! I have created your personalized 1–5★ Skill & Concept Refinement "
                    "section—please rate yourself there."
                ),
                "quick_options": [],
                "allow_multiple": False,
                "needs_confirmation": True,
                "confirmation_summary": f"Target: {state.get('target_role_title')}",
            }

        # NO_RESUME_CHAT stateless pillar progression
        if latest_answer:
            awaiting = state.pop("_awaiting_slot", None)
            if awaiting == "path_clarification":
                state["target_role_title"] = latest_answer
                state["path_clarity_resolved"] = True
            else:
                target_slot = awaiting
                if not target_slot:
                    pre_missing = _count_missing_pillars(state)
                    target_slot = PILLAR_TO_STATE_KEY.get(pre_missing[0], "additional_context") if pre_missing else "additional_context"
                state[target_slot] = latest_answer

                if target_slot == "target_role_title":
                    multi_picked = _detect_multi_path_input(latest_answer, role_options)
                    if multi_picked and not state.get("path_clarity_resolved"):
                        state["explored_paths"] = multi_picked
                        state["_awaiting_slot"] = "path_clarification"
                        options_preview = ", ".join(multi_picked)
                        if len(multi_picked) >= 2:
                            opts = [*multi_picked[:3], f"Hybrid across {multi_picked[0]} & {multi_picked[1]}"]
                            q_msg = (
                                f"You selected multiple directions ({options_preview}). Each path involves different day-to-day work "
                                "— which focus feels closer to what you enjoy, or would you like a hybrid blend?"
                            )
                        else:
                            opts = [
                                "Science, Math & Technology",
                                "Business, Finance & Commerce",
                                "Medicine, Biology & Healthcare",
                                "Design, Media & Storytelling",
                                "Law, Public Policy & Management",
                            ]
                            q_msg = (
                                "No problem at all! Tell me what naturally excites you day-to-day across any field—or tick the areas that pull your curiosity:"
                            )
                        return {
                            "updated_state": state,
                            "is_completed": False,
                            "next_question": q_msg,
                            "quick_options": opts,
                            "allow_multiple": True,
                            "needs_confirmation": False,
                            "confirmation_summary": None,
                        }

        remaining_pillars = _count_missing_pillars(state)
        if remaining_pillars:
            nxt_pillar = remaining_pillars[0]
            state["_awaiting_slot"] = PILLAR_TO_STATE_KEY[nxt_pillar]

            ctx_intro = ""
            if state.get("education_or_class") and nxt_pillar != "education_or_class":
                ctx_intro = f"Got it ({state['education_or_class']}). "

            pillar_prompts = {
                "education_or_class": (
                    "What are you currently studying or doing (e.g., 12th Class, B.Tech/B.Com/MBA, degree & year, or beginner)?",
                    [],
                    False,
                ),
                "target_goal": (
                    f"{ctx_intro}Which career role(s), domains, or exam goals are you exploring right now? (Tick 1, tick multiple if torn between options, or pick 'Not sure yet')",
                    role_options + ["Not sure yet — help me compare & choose"],
                    True,
                ),
                "current_foundation_and_subtopics": (
                    f"{ctx_intro}At a ground level, which specific subjects, tools, or sub-topics do you already know vs find challenging?",
                    [s.name for s in skills[:6]] + ["Starting completely from scratch"],
                    True,
                ),
                "projects_or_practical_exposure": (
                    "Have you built any hands-on projects, coursework, assignments, or practical work so far?",
                    ["Coursework / School prep", "Mini personal project", "Internship / Freelance", "Zero hands-on practice yet"],
                    True,
                ),
                "timeline_constraints_and_weak_areas": (
                    "What is your target timeline, daily study hours, and biggest challenge holding you back right now?",
                    ["1–2 hrs/day (3–6 months)", "3+ hrs/day (Fast track)", "Core fundamentals & clarity", "Communication & confidence"],
                    True,
                ),
            }
            q_text, opts, allow_multi = pillar_prompts[nxt_pillar]
            return {
                "updated_state": state,
                "is_completed": False,
                "next_question": q_text,
                "quick_options": opts,
                "allow_multiple": allow_multi,
                "needs_confirmation": False,
                "confirmation_summary": None,
            }

        return {
            "updated_state": state,
            "is_completed": True,
            "next_question": (
                "Thank you! I now have a deep ground-level understanding of your background, goals, and sub-topics. "
                "I have created your personalized 1–5★ Skill & Concept Refinement section—please rate yourself there."
            ),
            "quick_options": [],
            "allow_multiple": False,
            "needs_confirmation": True,
            "confirmation_summary": f"Background: {state.get('education_or_class', '')} | Goal: {state.get('target_role_title', '')}",
        }
