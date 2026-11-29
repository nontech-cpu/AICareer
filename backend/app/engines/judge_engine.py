import random
import uuid
from typing import Any, Dict, List

from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.llm import LLMGateway
from app.db.models import Skill, SupportedLanguage
from app.engines.sandbox import CodeSandbox


class JudgeEngine:
    def __init__(self, llm: LLMGateway, sandbox: CodeSandbox) -> None:
        self.llm = llm
        self.sandbox = sandbox

    async def generate_novel_challenge(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        skill: Any,
        concept_name: str,
        difficulty: str,
        preferred_language: str,
        language_slug: str | None,
    ) -> Dict[str, Any]:
        skill_slug = getattr(skill, "slug", None) or getattr(skill, "skill_slug", "skill")
        skill_name = getattr(skill, "name", None) or getattr(skill, "skill_name", "Skill")
        unique_seed = str(uuid.uuid4())[:8]
        system_prompt = await self.llm.get_system_prompt(db, "novel_challenge")
        llm_problem = await self.llm.generate_json(
            db,
            user_id=user_id,
            feature="novel_challenge",
            system_prompt=system_prompt,
            user_payload={
                "unique_seed": unique_seed,
                "skill_slug": skill_slug,
                "skill_name": skill_name,
                "concept_name": concept_name,
                "assessment_mode": skill.assessment_mode,
                "difficulty": difficulty,
                "coding_language": language_slug,
                "preferred_language": preferred_language,
                "requirements": (
                    "For CODING_CLI (except sql): stdin is a single raw string, stdout is exact string output. "
                    "Provide 2 visible and 3 hidden test cases with exact expected_output. "
                    "For sql: provide setup_sql creating tables & rows and expected_output CSV rows. "
                    "For CASE_RUBRIC: provide a realistic domain scenario and 4 evaluation criteria."
                ),
            },
            use_reasoning=True,
        )
        if llm_problem and llm_problem.get("title"):
            llm_problem["unique_seed"] = unique_seed
            llm_problem["generation_mode"] = "llm"
            return llm_problem

        # Parameterized local fallback generator (unique numeric constraints per attempt_id/seed)
        rng = random.Random(unique_seed)
        if skill.assessment_mode == "CODING_CLI" and skill_slug == "sql":
            threshold = rng.choice([250, 400, 550, 700])
            setup_sql = (
                "CREATE TABLE orders (id INT, customer TEXT, amount INT, status TEXT);\n"
                f"INSERT INTO orders VALUES (1, 'Asha', {threshold + 120}, 'PAID'), "
                f"(2, 'Ravi', {threshold - 50}, 'PAID'), (3, 'Neha', {threshold + 300}, 'CANCELLED'), "
                f"(4, 'Kabir', {threshold + 40}, 'PAID');"
            )
            return {
                "unique_seed": unique_seed,
                "generation_mode": "parameterized_local",
                "title": f"[{difficulty}] {concept_name}: High-Value Paid Orders Audit ({unique_seed})",
                "problem_statement": (
                    f"Table `orders(id, customer, amount, status)` tracks city orders. "
                    f"Write a SQL query returning `customer,amount` ordered by `amount DESC` for PAID orders strictly greater than {threshold}."
                ),
                "input_format": "SQLite table `orders` preloaded per test case.",
                "output_format": "Rows of `customer,amount` ordered descending by amount.",
                "test_cases": [
                    {"input": f"threshold={threshold}", "setup_sql": setup_sql, "expected_output": f"Asha,{threshold + 120}\nKabir,{threshold + 40}", "is_hidden": False},
                    {
                        "input": "hidden edge tie/empty",
                        "setup_sql": f"CREATE TABLE orders (id INT, customer TEXT, amount INT, status TEXT); INSERT INTO orders VALUES (10, 'Zoya', {threshold + 10}, 'PAID');",
                        "expected_output": f"Zoya,{threshold + 10}",
                        "is_hidden": True,
                    },
                ],
                "logic_prompt": "Explain in your preferred language why your WHERE and ORDER BY clauses avoid cancelled/boundary rows.",
            }

        if skill.assessment_mode == "CODING_CLI":
            concept_lower = concept_name.lower()
            if "linked list" in concept_lower:
                shift = rng.randint(1, 3)
                list1 = [rng.randint(1, 20) for _ in range(5)]
                list2 = [rng.randint(10, 40) for _ in range(4)]
                if difficulty == "EASY":
                    return {
                        "unique_seed": unique_seed,
                        "generation_mode": "parameterized_local",
                        "title": f"[EASY] {concept_name}: Reverse Singly Linked List ({unique_seed})",
                        "problem_statement": (
                            "Given space-separated node values of a singly linked list from head to tail on stdin, "
                            "construct a node-based linked list, reverse the links in-place, and print the reversed node values space-separated."
                        ),
                        "input_format": "Space-separated integer node values of the linked list.",
                        "output_format": "Space-separated reversed node values.",
                        "test_cases": [
                            {"input": " ".join(map(str, list1)), "expected_output": " ".join(map(str, reversed(list1))), "is_hidden": False},
                            {"input": "7", "expected_output": "7", "is_hidden": False},
                            {"input": " ".join(map(str, list2)), "expected_output": " ".join(map(str, reversed(list2))), "is_hidden": True},
                        ],
                        "logic_prompt": "Explain how your node pointers (prev, curr, next) reverse the linked list without extra array copying.",
                    }
                return {
                    "unique_seed": unique_seed,
                    "generation_mode": "parameterized_local",
                    "title": f"[{difficulty}] {concept_name}: Rotate Doubly/Singly List by {shift} ({unique_seed})",
                    "problem_statement": (
                        f"Given space-separated node values of a linked list on stdin, rotate the linked list right by {shift} positions "
                        f"(handling cases where list length <= {shift}) and print the resulting node sequence."
                    ),
                    "input_format": "Space-separated integer node values.",
                    "output_format": "Space-separated rotated node values.",
                    "test_cases": [
                        {"input": " ".join(map(str, list1)), "expected_output": " ".join(map(str, list1[-(shift % len(list1)):] + list1[:-(shift % len(list1))])), "is_hidden": False},
                        {"input": "9", "expected_output": "9", "is_hidden": False},
                        {"input": " ".join(map(str, list2)), "expected_output": " ".join(map(str, list2[-(shift % len(list2)):] + list2[:-(shift % len(list2))])), "is_hidden": True},
                    ],
                    "logic_prompt": "Explain how you find list length, connect tail to head, and break the pointer at the new tail.",
                }

            k = rng.randint(2, 5)
            arr1 = [rng.randint(1, 15) for _ in range(5)]
            arr2 = [rng.randint(2, 20) for _ in range(6)]
            arr3 = [rng.randint(5, 25) for _ in range(4)]

            if difficulty == "EASY":
                # Unique threshold-filtered sum problem per seed
                limit = rng.randint(6, 12)
                def _ans(nums: List[int]) -> str:
                    return str(sum(x for x in nums if x >= limit))

                return {
                    "unique_seed": unique_seed,
                    "generation_mode": "parameterized_local",
                    "title": f"[EASY] {concept_name}: Filtered Telemetry Sum ({unique_seed})",
                    "problem_statement": (
                        f"Given space-separated integers on a single line of stdin, compute the sum of all values "
                        f"that are greater than or equal to {limit}. Print 0 if none qualify."
                    ),
                    "input_format": "Single line of space-separated integers.",
                    "output_format": "Single integer sum.",
                    "test_cases": [
                        {"input": " ".join(map(str, arr1)), "expected_output": _ans(arr1), "is_hidden": False},
                        {"input": "1 2 3", "expected_output": "0", "is_hidden": False},
                        {"input": " ".join(map(str, arr2)), "expected_output": _ans(arr2), "is_hidden": True},
                        {"input": " ".join(map(str, arr3)), "expected_output": _ans(arr3), "is_hidden": True},
                    ],
                    "logic_prompt": "Explain how you parsed the input, applied the filter condition, and handled the empty/no-match edge case.",
                }
            else:
                # MEDIUM / EASY_MEDIUM: Maximum contiguous window / distinct bounded score unique to seed
                win = min(k, 3)
                def _win_ans(nums: List[int]) -> str:
                    if len(nums) < win:
                        return str(sum(nums))
                    best = cur = sum(nums[:win])
                    for i in range(win, len(nums)):
                        cur += nums[i] - nums[i - win]
                        if cur > best:
                            best = cur
                    return str(best)

                return {
                    "unique_seed": unique_seed,
                    "generation_mode": "parameterized_local",
                    "title": f"[{difficulty}] {concept_name}: Peak {win}-Window Throughput ({unique_seed})",
                    "problem_statement": (
                        f"A server logs requests per minute as space-separated integers on stdin. "
                        f"Find the maximum total requests across any contiguous {win}-minute window (or total sum if fewer than {win} entries)."
                    ),
                    "input_format": "Single line of space-separated integers.",
                    "output_format": "Single integer representing maximum window sum.",
                    "test_cases": [
                        {"input": " ".join(map(str, arr1)), "expected_output": _win_ans(arr1), "is_hidden": False},
                        {"input": "4 1", "expected_output": "5", "is_hidden": False},
                        {"input": " ".join(map(str, arr2)), "expected_output": _win_ans(arr2), "is_hidden": True},
                        {"input": " ".join(map(str, arr3)), "expected_output": _win_ans(arr3), "is_hidden": True},
                    ],
                    "logic_prompt": "Explain your algorithm (e.g. sliding window vs brute force), time complexity, and short-array edge case.",
                }

        # Non-coding domain task (Marketing, Product, Statistics, Class 12 Maths, Communication)
        budget = rng.choice([25000, 50000, 80000])
        return {
            "unique_seed": unique_seed,
            "generation_mode": "parameterized_local",
            "title": f"[{difficulty}] {skill_name} — {concept_name} Challenge ({unique_seed})",
            "problem_statement": (
                f"Design a concrete, step-by-step solution for '{concept_name}' within {skill_name} "
                f"(scenario scale factor: {budget:,}). Show exact formulas, assumptions, measurable KPIs/outcomes, "
                f"and how you verify edge cases."
            ),
            "rubric_criteria": [
                "Clear conceptual formulation & accuracy",
                "Step-by-step quantitative reasoning",
                "Edge-case / failure-mode handling",
                "Clarity & structured presentation",
            ],
            "logic_prompt": "Explain your step-by-step reasoning and why your approach is sound in your preferred language.",
        }

    async def evaluate_submission(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        skill: Any,
        problem: Dict[str, Any],
        language: SupportedLanguage | None,
        submitted_code: str,
        logic_explanation: str,
        preferred_language: str,
        integrity_telemetry: Dict[str, Any],
        policy: Dict[str, Any],
    ) -> Dict[str, Any]:
        skill_name = getattr(skill, "name", None) or getattr(skill, "skill_name", "Skill")
        if skill.assessment_mode == "CODING_CLI" and language is not None:
            exec_result = self.sandbox.execute_tests(
                language=language,
                code=submitted_code,
                test_cases=problem.get("test_cases", []),
            )
            test_pass_pct = float(exec_result.get("pass_ratio", 0.0)) * 100.0
        else:
            exec_result = {"mode": "CASE_RUBRIC", "passed_count": 0, "total_count": 0, "pass_ratio": 1.0}
            word_count = len(submitted_code.split())
            test_pass_pct = min(100.0, max(20.0, word_count * 1.4))

        system_prompt = await self.llm.get_system_prompt(db, "logic_judge")
        llm_judge = await self.llm.generate_json(
            db,
            user_id=user_id,
            feature="logic_judge",
            system_prompt=system_prompt,
            user_payload={
                "skill": skill_name,
                "assessment_mode": skill.assessment_mode,
                "problem": problem,
                "submitted_solution": submitted_code,
                "student_logic_explanation": logic_explanation,
                "preferred_language": preferred_language,
                "execution_result": exec_result,
                "integrity_telemetry": integrity_telemetry,
                "required_output_schema": {
                    "logic_consistency_score": "0..100",
                    "code_or_work_quality_score": "0..100",
                    "copy_risk_flag": "LOW | MEDIUM | HIGH",
                    "feedback_in_preferred_language": "str",
                    "missing_concepts": ["str"],
                },
            },
            use_reasoning=True,
        )

        if not llm_judge:
            # Deterministic consistency heuristic when LLM key isn't configured in dev
            exp_words = [w.strip(".,:;()").lower() for w in logic_explanation.split() if len(w) > 3]
            code_tokens = set(w.strip(".,:;()[]{}").lower() for w in submitted_code.split() if len(w) > 2)
            overlap = len([w for w in exp_words if w in code_tokens])
            exp_len_score = min(65.0, len(exp_words) * 2.5)
            overlap_bonus = min(35.0, overlap * 7.0)
            consistency_score = round(min(100.0, exp_len_score + overlap_bonus), 1)
            quality_score = round(min(100.0, 40.0 + (test_pass_pct * 0.5) + (10.0 if len(submitted_code.splitlines()) >= 4 else 0.0)), 1)
            paste_attempts = int(integrity_telemetry.get("paste_attempts", 0))
            tab_switches = int(integrity_telemetry.get("tab_switches", 0))
            risk = "HIGH" if paste_attempts >= 2 or (consistency_score < 35 and test_pass_pct > 70) else ("MEDIUM" if tab_switches >= 3 else "LOW")
            llm_judge = {
                "logic_consistency_score": consistency_score,
                "code_or_work_quality_score": quality_score,
                "copy_risk_flag": risk,
                "feedback_in_preferred_language": (
                    f"Tests passed: {exec_result.get('passed_count', 0)}/{exec_result.get('total_count', 0)}. "
                    f"Logic explanation score: {consistency_score}/100 (Copy risk: {risk})."
                ),
                "missing_concepts": [] if test_pass_pct >= 75 else [problem.get("title", skill_name)],
            }

        # Apply DB ScoringPolicy weights & integrity penalties deterministically
        penalties_cfg = policy["integrity_penalties"]
        paste_attempts = int(integrity_telemetry.get("paste_attempts", 0))
        tab_switches = int(integrity_telemetry.get("tab_switches", 0))
        active_seconds = int(integrity_telemetry.get("active_seconds", 0))

        penalty = (
            paste_attempts * float(penalties_cfg["paste_attempt_penalty"])
            + tab_switches * float(penalties_cfg["tab_switch_penalty"])
        )
        if active_seconds < int(penalties_cfg["min_expected_solve_seconds"]) and test_pass_pct > 50:
            penalty += float(penalties_cfg["fast_solve_penalty"])
        penalty = min(penalty, float(penalties_cfg["max_total_penalty"]))

        if skill.assessment_mode == "CODING_CLI":
            w = policy["assessment_weights"]["coding_cli"]
            raw_score = (
                test_pass_pct * float(w["test_pass_weight"])
                + float(llm_judge["logic_consistency_score"]) * float(w["logic_consistency_weight"])
                + float(llm_judge["code_or_work_quality_score"]) * float(w["code_quality_weight"])
            )
        else:
            w = policy["assessment_weights"]["case_rubric"]
            raw_score = (
                test_pass_pct * float(w["rubric_completeness_weight"])
                + float(llm_judge["logic_consistency_score"]) * float(w["logic_consistency_weight"])
            )

        final_score = round(max(0.0, min(100.0, raw_score - penalty)), 1)
        evidence_awarded = (
            "PRACTICAL_VERIFIED"
            if final_score >= 65.0 and llm_judge.get("copy_risk_flag") != "HIGH"
            else ("AI_ASSESSED" if final_score >= 40.0 else "EVIDENCE_PENDING")
        )

        llm_judge["integrity_penalty_applied"] = round(penalty, 1)
        return {
            "execution_result": exec_result,
            "consistency_evaluation": llm_judge,
            "mathematical_score": final_score,
            "evidence_awarded": evidence_awarded,
        }

    async def generate_cross_exam_probes(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        skill: Any,
        concept_name: str,
        problem: Dict[str, Any],
        submitted_solution: str,
        logic_explanation: str,
        preferred_language: str,
    ) -> List[Dict[str, str]]:
        """Generate 2 Feynman 'Why / What-if' defense probes strictly tailored to the student's Stage 1 response."""
        skill_name = getattr(skill, "name", None) or getattr(skill, "skill_name", "Concept")
        sys_prompt = await self.llm.get_system_prompt(db, "cross_exam_probe")
        ai_res = await self.llm.generate_json(
            db,
            user_id=user_id,
            feature="cross_exam_probe",
            system_prompt=sys_prompt,
            user_payload={
                "skill_name": skill_name,
                "concept_name": concept_name,
                "problem": problem,
                "stage1_solution": submitted_solution,
                "stage1_logic_explanation": logic_explanation,
                "preferred_language": preferred_language,
                "required_schema": {
                    "probes": [
                        {"id": "p1", "question": "Targeted why/how probe grounded in their exact Stage 1 answer"},
                        {"id": "p2", "question": "Counterfactual what-if / edge-case failure probe"},
                    ]
                },
            },
            use_reasoning=True,
        )
        if ai_res and isinstance(ai_res.get("probes"), list) and ai_res["probes"]:
            return [
                {"id": str(p.get("id") or f"p{i+1}"), "question": str(p.get("question") or "").strip()}
                for i, p in enumerate(ai_res["probes"][:2])
                if str(p.get("question") or "").strip()
            ]

        focus_title = problem.get("title") or concept_name or skill_name
        return [
            {
                "id": "p1",
                "question": f"In your reasoning for {focus_title}, WHY does your chosen mechanism outperform the naive alternative, and which assumption in your explanation breaks first under real-world edge cases?",
            },
            {
                "id": "p2",
                "question": f"Suppose an adversarial constraint doubles input variance or removes a key precondition in {concept_name}: step-by-step, how would your solution adapt?",
            },
        ]

    async def evaluate_cross_exam_defense(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        skill: Any,
        concept_name: str,
        problem: Dict[str, Any],
        submitted_solution: str,
        logic_explanation: str,
        probes: List[Dict[str, Any]],
        defense_answers: List[Dict[str, str]],
        integrity_telemetry: Dict[str, Any],
        policy: Dict[str, Any],
        preferred_language: str,
    ) -> Dict[str, Any]:
        """Evaluate Stage 1 scenario + Stage 2 Feynman defense answers into ConceptMastery & verified score."""
        skill_name = getattr(skill, "name", None) or getattr(skill, "skill_name", "Concept")
        sys_prompt = await self.llm.get_system_prompt(db, "cross_exam_judge")
        ai_eval = await self.llm.generate_json(
            db,
            user_id=user_id,
            feature="cross_exam_judge",
            system_prompt=sys_prompt,
            user_payload={
                "skill_name": skill_name,
                "concept_name": concept_name,
                "problem": problem,
                "stage1_solution": submitted_solution,
                "stage1_logic_explanation": logic_explanation,
                "probes": probes,
                "defense_answers": defense_answers,
                "preferred_language": preferred_language,
                "integrity_telemetry": integrity_telemetry,
                "required_schema": {
                    "mastery_score": "0..100",
                    "logic_consistency_score": "0..100",
                    "copy_risk_flag": "LOW | MEDIUM | HIGH",
                    "feedback_in_preferred_language": "str",
                    "missing_concepts": ["str"],
                },
            },
            use_reasoning=True,
        )

        if not ai_eval:
            total_def_words = sum(len((a.get("answer") or "").split()) for a in defense_answers)
            stage1_words = len((submitted_solution + " " + logic_explanation).split())
            def_score = min(100.0, 32.0 + total_def_words * 1.6)
            base_score = min(100.0, 28.0 + stage1_words * 0.9)
            mastery = round((base_score * 0.45) + (def_score * 0.55), 1)
            ai_eval = {
                "mastery_score": mastery,
                "logic_consistency_score": round(def_score, 1),
                "copy_risk_flag": "HIGH" if total_def_words < 8 else "LOW",
                "feedback_in_preferred_language": f"Stage 1 + Live Cross-Exam Mastery: {mastery}% across {len(defense_answers)} defense probe(s).",
                "missing_concepts": [] if mastery >= 65 else [concept_name],
            }

        penalties_cfg = policy["integrity_penalties"]
        paste_attempts = int(integrity_telemetry.get("paste_attempts", 0))
        tab_switches = int(integrity_telemetry.get("tab_switches", 0))
        penalty = min(
            float(penalties_cfg["max_total_penalty"]),
            paste_attempts * float(penalties_cfg["paste_attempt_penalty"])
            + tab_switches * float(penalties_cfg["tab_switch_penalty"]),
        )
        final_score = round(max(0.0, min(100.0, float(ai_eval.get("mastery_score", 0.0)) - penalty)), 1)
        ai_eval["integrity_penalty_applied"] = round(penalty, 1)
        evidence_awarded = (
            "PRACTICAL_VERIFIED"
            if final_score >= 65.0 and ai_eval.get("copy_risk_flag") != "HIGH"
            else ("AI_ASSESSED" if final_score >= 40.0 else "EVIDENCE_PENDING")
        )
        return {
            "execution_result": {"mode": "CROSS_EXAM_2STAGE", "probe_count": len(defense_answers), "pass_ratio": round(final_score / 100.0, 2)},
            "consistency_evaluation": ai_eval,
            "mathematical_score": final_score,
            "evidence_awarded": evidence_awarded,
        }
